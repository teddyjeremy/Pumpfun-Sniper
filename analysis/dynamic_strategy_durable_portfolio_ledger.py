"""SQLite-backed offline portfolio ledger with atomic reservations and first-fill commitment.

This remains a research-only persistence layer, not a trading adapter. Provider
approval is required for lifecycle evidence. Position closure requires a separately accepted, fresh zero-balance proof.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from analysis.dynamic_strategy_position_event_evidence import (
    validate_position_accounting_event,
)
from analysis.dynamic_strategy_position_event_reconciliation import (
    reconcile_position_event_stream,
)
from analysis.dynamic_strategy_position_manifest_evidence import (
    validate_position_manifest,
)
from analysis.dynamic_strategy_balance_proof_evidence import (
    validate_balance_proof,
)


SCHEMA_VERSION = 3
U64_MAX = (1 << 64) - 1



import hashlib
import json


class LedgerReservationError(RuntimeError):
    """A reservation request was rejected without changing durable state."""


def _canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _valid_text(value, *, maximum=256):
    return isinstance(value, str) and 0 < len(value) <= maximum and value.strip() == value


class LedgerSchemaError(RuntimeError):
    """Raised when an existing database cannot be safely opened."""


def _exact_int(value, *, minimum=0, maximum=U64_MAX):
    return isinstance(value, int) and not isinstance(value, bool) and minimum <= value <= maximum


def _u64_text(value):
    if not _exact_int(value):
        raise ValueError("u64_value_invalid")
    return f"{value:020d}"


_SCHEMA = (
    """CREATE TABLE ledger_meta (
        singleton INTEGER PRIMARY KEY CHECK(singleton = 1),
        schema_version INTEGER NOT NULL CHECK(schema_version > 0)
    )""",
    """CREATE TABLE portfolio_state (
        portfolio_id TEXT PRIMARY KEY,
        portfolio_version INTEGER NOT NULL CHECK(portfolio_version >= 0),
        max_open_positions INTEGER NOT NULL CHECK(max_open_positions > 0),
        max_total_stake_lamports TEXT NOT NULL,
        max_position_stake_lamports TEXT NOT NULL,
        created_at_ms INTEGER NOT NULL
    )""",
    """CREATE TABLE reservations (
        reservation_id TEXT PRIMARY KEY,
        portfolio_id TEXT NOT NULL REFERENCES portfolio_state(portfolio_id),
        request_id TEXT NOT NULL,
        mint TEXT NOT NULL,
        quote_mint TEXT NOT NULL,
        route_program_ids_json TEXT NOT NULL,
        stake_lamports TEXT NOT NULL,
        created_at_ms INTEGER NOT NULL,
        expires_at_ms INTEGER NOT NULL,
        created_version INTEGER NOT NULL,
        status TEXT NOT NULL CHECK(status IN ('reserved','committed','released','expired')),
        request_payload_json TEXT NOT NULL,
        request_payload_sha256 TEXT NOT NULL,
        UNIQUE(portfolio_id, request_id)
    )""",
    """CREATE TABLE positions (
        position_id TEXT PRIMARY KEY,
        portfolio_id TEXT NOT NULL REFERENCES portfolio_state(portfolio_id),
        reservation_id TEXT NOT NULL UNIQUE REFERENCES reservations(reservation_id),
        mint TEXT NOT NULL,
        quote_mint TEXT NOT NULL,
        route_program_ids_json TEXT NOT NULL,
        stake_lamports TEXT NOT NULL,
        opened_at_ms INTEGER NOT NULL,
        status TEXT NOT NULL CHECK(status IN ('open','closed','quarantined')),
        remaining_token_amount_raw TEXT,
        last_manifest_sha256 TEXT,
        last_reconciliation_id TEXT,
        token_owner TEXT,
        token_program_id TEXT,
        closed_at_ms INTEGER,
        closure_manifest_id TEXT,
        closure_reconciliation_id TEXT,
        UNIQUE(portfolio_id, mint)
    )""",
    """CREATE TABLE position_events (
        provider_id TEXT NOT NULL,
        provider_version TEXT NOT NULL,
        event_id TEXT NOT NULL,
        position_id TEXT NOT NULL REFERENCES positions(position_id),
        mint TEXT NOT NULL,
        quote_mint TEXT NOT NULL,
        route_program_ids_json TEXT NOT NULL,
        slot TEXT NOT NULL,
        transaction_index TEXT NOT NULL,
        instruction_index TEXT NOT NULL,
        inner_instruction_index TEXT NOT NULL,
        event_index TEXT NOT NULL,
        payload_json TEXT NOT NULL,
        payload_sha256 TEXT NOT NULL,
        accepted_at_ms INTEGER NOT NULL,
        PRIMARY KEY(provider_id, provider_version, event_id),
        UNIQUE(position_id, slot, transaction_index, instruction_index,
               inner_instruction_index, event_index)
    )""",
    """CREATE TABLE event_claims (
        provider_id TEXT NOT NULL,
        provider_version TEXT NOT NULL,
        event_id TEXT NOT NULL,
        position_id TEXT NOT NULL REFERENCES positions(position_id),
        event_sha256 TEXT NOT NULL,
        PRIMARY KEY(provider_id, provider_version, event_id)
    )""",
    """CREATE TABLE position_manifests (
        manifest_id TEXT PRIMARY KEY,
        position_id TEXT NOT NULL REFERENCES positions(position_id),
        provider_id TEXT NOT NULL,
        provider_version TEXT NOT NULL,
        manifest_json TEXT NOT NULL,
        manifest_sha256 TEXT NOT NULL,
        watermark_slot TEXT NOT NULL,
        validation_report_sha256 TEXT NOT NULL,
        accepted_at_ms INTEGER NOT NULL
    )""",
    """CREATE TABLE reconciliations (
        reconciliation_id TEXT PRIMARY KEY,
        position_id TEXT NOT NULL REFERENCES positions(position_id),
        manifest_id TEXT NOT NULL REFERENCES position_manifests(manifest_id),
        balance_proof_json TEXT NOT NULL,
        balance_proof_sha256 TEXT NOT NULL,
        remaining_token_amount_raw TEXT NOT NULL,
        observation_slot TEXT NOT NULL,
        accepted_at_ms INTEGER NOT NULL
    )""",
)


class DurablePortfolioLedger:
    """Single-node SQLite schema owner with conservative, read-only recovery."""

    def __init__(self, database_path, *, portfolio_id, max_open_positions,
                 max_total_stake_lamports, max_position_stake_lamports,
                 created_at_ms=0, busy_timeout_ms=5000):
        if not isinstance(portfolio_id, str) or not portfolio_id.strip():
            raise ValueError("portfolio_id_invalid")
        if not _exact_int(max_open_positions, minimum=1):
            raise ValueError("max_open_positions_invalid")
        if not _exact_int(max_total_stake_lamports, minimum=1):
            raise ValueError("max_total_stake_lamports_invalid")
        if not _exact_int(max_position_stake_lamports, minimum=1):
            raise ValueError("max_position_stake_lamports_invalid")
        if max_position_stake_lamports > max_total_stake_lamports:
            raise ValueError("position_limit_exceeds_portfolio_limit")
        if not _exact_int(created_at_ms):
            raise ValueError("created_at_ms_invalid")
        if not _exact_int(busy_timeout_ms, minimum=1, maximum=60000):
            raise ValueError("busy_timeout_ms_invalid")

        self.database_path = str(database_path)
        self.portfolio_id = portfolio_id
        self._connection = sqlite3.connect(
            self.database_path, timeout=busy_timeout_ms / 1000,
            isolation_level=None, check_same_thread=False,
        )
        self._connection.row_factory = sqlite3.Row
        self._connection.execute(f"PRAGMA busy_timeout={busy_timeout_ms}")
        self._connection.execute("PRAGMA foreign_keys=ON")
        if self.database_path != ":memory:":
            self._connection.execute("PRAGMA journal_mode=WAL")
            self._connection.execute("PRAGMA synchronous=FULL")
        self._bootstrap(
            max_open_positions=max_open_positions,
            max_total_stake_lamports=max_total_stake_lamports,
            max_position_stake_lamports=max_position_stake_lamports,
            created_at_ms=created_at_ms,
        )

    def close(self):
        self._connection.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

    def _bootstrap(self, *, max_open_positions, max_total_stake_lamports,
                   max_position_stake_lamports, created_at_ms):
        conn = self._connection
        conn.execute("BEGIN IMMEDIATE")
        try:
            tables = {
                row["name"] for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            if not tables:
                for statement in _SCHEMA:
                    conn.execute(statement)
                conn.execute(
                    "INSERT INTO ledger_meta(singleton,schema_version) VALUES(1,?)",
                    (SCHEMA_VERSION,),
                )
            elif "ledger_meta" not in tables:
                raise LedgerSchemaError("existing_database_missing_ledger_meta")
            meta = conn.execute(
                "SELECT schema_version FROM ledger_meta WHERE singleton=1"
            ).fetchone()
            if meta is None or meta["schema_version"] not in (1, 2, SCHEMA_VERSION):
                raise LedgerSchemaError("unsupported_or_corrupt_schema_version")
            required = {
                "portfolio_state", "reservations", "positions", "position_events",
                "event_claims", "position_manifests", "reconciliations",
            }
            actual_tables = {
                row["name"] for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            if not required.issubset(actual_tables):
                raise LedgerSchemaError("ledger_schema_incomplete")
            if meta["schema_version"] == 1:
                position_columns = {
                    row["name"] for row in conn.execute(
                        "PRAGMA table_info(positions)"
                    ).fetchall()
                }
                has_owner = "token_owner" in position_columns
                has_program = "token_program_id" in position_columns
                if has_owner != has_program:
                    raise LedgerSchemaError("ledger_schema_partial_token_context_migration")
                if not has_owner:
                    conn.execute("ALTER TABLE positions ADD COLUMN token_owner TEXT")
                    conn.execute("ALTER TABLE positions ADD COLUMN token_program_id TEXT")
                conn.execute(
                    "UPDATE ledger_meta SET schema_version=2 WHERE singleton=1"
                )
                meta = {"schema_version": 2}
            if meta["schema_version"] == 2:
                position_columns = {
                    row["name"] for row in conn.execute(
                        "PRAGMA table_info(positions)"
                    ).fetchall()
                }
                closure_columns = {"closed_at_ms", "closure_manifest_id",
                                   "closure_reconciliation_id"}
                present = closure_columns.intersection(position_columns)
                if present and present != closure_columns:
                    raise LedgerSchemaError("ledger_schema_partial_closure_migration")
                if not present:
                    conn.execute("ALTER TABLE positions ADD COLUMN closed_at_ms INTEGER")
                    conn.execute("ALTER TABLE positions ADD COLUMN closure_manifest_id TEXT")
                    conn.execute("ALTER TABLE positions ADD COLUMN closure_reconciliation_id TEXT")
                conn.execute(
                    "UPDATE ledger_meta SET schema_version=? WHERE singleton=1",
                    (SCHEMA_VERSION,),
                )
            existing = conn.execute(
                "SELECT * FROM portfolio_state WHERE portfolio_id=?",
                (self.portfolio_id,),
            ).fetchone()
            if existing is None:
                conn.execute(
                    """INSERT INTO portfolio_state
                       (portfolio_id,portfolio_version,max_open_positions,
                        max_total_stake_lamports,max_position_stake_lamports,created_at_ms)
                       VALUES(?,0,?,?,?,?)""",
                    (self.portfolio_id, max_open_positions,
                     str(max_total_stake_lamports), str(max_position_stake_lamports),
                     created_at_ms),
                )
            else:
                expected = (
                    max_open_positions, str(max_total_stake_lamports),
                    str(max_position_stake_lamports),
                )
                actual = (
                    existing["max_open_positions"], existing["max_total_stake_lamports"],
                    existing["max_position_stake_lamports"],
                )
                if actual != expected:
                    raise LedgerSchemaError("portfolio_configuration_mismatch")
            conn.commit()
        except Exception:
            conn.rollback()
            raise


    def reserve(self, *, request_id, mint, quote_mint, route_program_ids,
                stake_lamports, now_ms, expires_at_ms, expected_version,
                _fault_injector=None):
        """Atomically reserve capacity; never creates a position or accepts provider evidence.

        _fault_injector is private test-only crash injection. It must not be used by
        application callers. Any injected exception rolls back the entire transaction.
        """
        if not _valid_text(request_id):
            raise LedgerReservationError("request_id_invalid")
        if not _valid_text(mint):
            raise LedgerReservationError("mint_invalid")
        if not _valid_text(quote_mint):
            raise LedgerReservationError("quote_mint_invalid")
        if (not isinstance(route_program_ids, (list, tuple))
                or not route_program_ids
                or any(not _valid_text(item) for item in route_program_ids)
                or len(set(route_program_ids)) != len(route_program_ids)):
            raise LedgerReservationError("route_program_ids_invalid")
        if not _exact_int(stake_lamports, minimum=1):
            raise LedgerReservationError("stake_lamports_invalid")
        if not _exact_int(now_ms) or not _exact_int(expires_at_ms):
            raise LedgerReservationError("reservation_timestamp_invalid")
        if expires_at_ms <= now_ms:
            raise LedgerReservationError("reservation_expiry_not_future")
        if not _exact_int(expected_version):
            raise LedgerReservationError("expected_version_invalid")

        payload = {
            "portfolio_id": self.portfolio_id,
            "request_id": request_id,
            "mint": mint,
            "quote_mint": quote_mint,
            "route_program_ids": list(route_program_ids),
            "stake_lamports": str(stake_lamports),
            "created_at_ms": now_ms,
            "expires_at_ms": expires_at_ms,
        }
        payload_json = _canonical_json(payload)
        payload_sha256 = hashlib.sha256(payload_json.encode("utf-8")).hexdigest()
        reservation_id = hashlib.sha256(
            (self.portfolio_id + "\\0" + request_id).encode("utf-8")
        ).hexdigest()
        # A forged or incomplete closed row must not silently free capacity.
        recovery = self.recover()
        hard_recovery_failure = recovery.get("reason") in {
            "ledger_integrity_failure", "ledger_integrity_check_failed",
            "ledger_recovery_read_failed", "portfolio_state_missing",
            "persisted_risk_amount_invalid", "persisted_capacity_invariant_violation",
            "persisted_evidence_revalidation_failed",
        }
        missing_position_context = any(
            item.get("reason") == "token_owner_or_program_context_missing"
            for item in recovery.get("position_abstentions", [])
        )
        if any(item.get("evidence") == "position_closure"
               for item in recovery.get("evidence_abstentions", [])):
            raise LedgerReservationError("closed_position_recovery_abstain")
        if (hard_recovery_failure or recovery.get("evidence_abstentions")
                or missing_position_context):
            raise LedgerReservationError("ledger_recovery_abstain")
        conn = self._connection
        try:
            conn.execute("BEGIN IMMEDIATE")
            state = conn.execute(
                "SELECT * FROM portfolio_state WHERE portfolio_id=?",
                (self.portfolio_id,),
            ).fetchone()
            if state is None:
                raise LedgerReservationError("portfolio_state_missing")

            prior = conn.execute(
                """SELECT * FROM reservations
                   WHERE portfolio_id=? AND request_id=?""",
                (self.portfolio_id, request_id),
            ).fetchone()
            if prior is not None:
                if prior["request_payload_sha256"] != payload_sha256:
                    raise LedgerReservationError("idempotency_payload_conflict")
                conn.commit()
                return {
                    "status": "pass", "reason": "reservation_idempotent_retry",
                    "reservation_id": prior["reservation_id"],
                    "portfolio_version": state["portfolio_version"],
                    "created_version": prior["created_version"],
                    "idempotent": True,
                }

            if state["portfolio_version"] != expected_version:
                raise LedgerReservationError("portfolio_version_conflict")

            # Expiry is applied only to unused reservations, under this write lock.
            conn.execute(
                """UPDATE reservations SET status='expired'
                   WHERE portfolio_id=? AND status='reserved' AND expires_at_ms<=?""",
                (self.portfolio_id, now_ms),
            )
            if _fault_injector:
                _fault_injector("after_expiry")

            active = conn.execute(
                """SELECT stake_lamports FROM reservations
                   WHERE portfolio_id=? AND status='reserved'""",
                (self.portfolio_id,),
            ).fetchall()
            positions = conn.execute(
                """SELECT mint, stake_lamports FROM positions
                   WHERE portfolio_id=? AND status IN ('open','quarantined')""",
                (self.portfolio_id,),
            ).fetchall()
            active_mints = {
                row["mint"] for row in conn.execute(
                    """SELECT mint FROM reservations
                       WHERE portfolio_id=? AND status='reserved'""",
                    (self.portfolio_id,),
                ).fetchall()
            }
            active_mints.update(row["mint"] for row in positions)
            if mint in active_mints:
                raise LedgerReservationError("mint_already_allocated")

            active_count = len(active) + len(positions)
            allocated = sum(int(row["stake_lamports"]) for row in active)
            allocated += sum(int(row["stake_lamports"]) for row in positions)
            if stake_lamports > int(state["max_position_stake_lamports"]):
                raise LedgerReservationError("position_stake_limit_exceeded")
            if active_count + 1 > state["max_open_positions"]:
                raise LedgerReservationError("open_position_limit_exceeded")
            if allocated + stake_lamports > int(state["max_total_stake_lamports"]):
                raise LedgerReservationError("portfolio_stake_limit_exceeded")

            next_version = state["portfolio_version"] + 1
            conn.execute(
                """INSERT INTO reservations
                   (reservation_id,portfolio_id,request_id,mint,quote_mint,
                    route_program_ids_json,stake_lamports,created_at_ms,expires_at_ms,
                    created_version,status,request_payload_json,request_payload_sha256)
                   VALUES(?,?,?,?,?,?,?,?,?,?, 'reserved',?,?)""",
                (reservation_id, self.portfolio_id, request_id, mint, quote_mint,
                 _canonical_json(list(route_program_ids)), str(stake_lamports),
                 now_ms, expires_at_ms, next_version, payload_json, payload_sha256),
            )
            if _fault_injector:
                _fault_injector("after_reservation_insert")
            updated = conn.execute(
                """UPDATE portfolio_state SET portfolio_version=?
                   WHERE portfolio_id=? AND portfolio_version=?""",
                (next_version, self.portfolio_id, expected_version),
            )
            if updated.rowcount != 1:
                raise LedgerReservationError("portfolio_version_update_failed")
            if _fault_injector:
                _fault_injector("after_version_update")
            conn.commit()
            return {
                "status": "pass", "reason": "reservation_created",
                "reservation_id": reservation_id,
                "portfolio_version": next_version,
                "created_version": next_version,
                "idempotent": False,
            }
        except Exception as exc:
            if conn.in_transaction:
                conn.rollback()
            if isinstance(exc, LedgerReservationError):
                raise
            if isinstance(exc, sqlite3.IntegrityError):
                raise LedgerReservationError("reservation_integrity_conflict") from exc
            raise


    def commit_first_fill(self, *, reservation_id, evidence, now_ms,
                          expected_version, _fault_injector=None):
        """Atomically convert one reservation into a position with a finalized fill.

        Provider validation is mandatory and the production approval registry is
        intentionally empty. This method cannot create a position from unapproved
        evidence. Fault injection is private to rollback tests.
        """
        if not _valid_text(reservation_id):
            raise LedgerReservationError("reservation_id_invalid")
        if not _exact_int(now_ms) or not _exact_int(expected_version):
            raise LedgerReservationError("commit_numeric_input_invalid")
        conn = self._connection
        try:
            conn.execute("BEGIN IMMEDIATE")
            state = conn.execute(
                "SELECT * FROM portfolio_state WHERE portfolio_id=?",
                (self.portfolio_id,),
            ).fetchone()
            reservation = conn.execute(
                """SELECT * FROM reservations
                   WHERE portfolio_id=? AND reservation_id=?""",
                (self.portfolio_id, reservation_id),
            ).fetchone()
            if state is None or reservation is None:
                raise LedgerReservationError("reservation_not_found")
            position_id = hashlib.sha256(
                (self.portfolio_id + "\\0position\\0" + reservation_id).encode("utf-8")
            ).hexdigest()
            expected = {
                "position_id": position_id,
                "mint": reservation["mint"],
                "quote_mint": reservation["quote_mint"],
                "route_program_ids": json.loads(reservation["route_program_ids_json"]),
                "token_owner": evidence.get("token_owner") if isinstance(evidence, dict) else None,
                "token_program_id": evidence.get("token_program_id") if isinstance(evidence, dict) else None,
            }
            validation = validate_position_accounting_event(
                evidence, expected, now_ms=now_ms,
            )
            if validation.get("status") != "pass":
                raise LedgerReservationError(
                    "fill_evidence_" + validation.get("reason", "invalid")
                )
            payload_json = _canonical_json(evidence)
            payload_sha256 = hashlib.sha256(payload_json.encode("utf-8")).hexdigest()
            identity = (validation["provider_id"], validation["provider_version"],
                        validation["event_id"])

            # Exact retries are recognized from durable event evidence.
            existing = conn.execute(
                """SELECT position_id,payload_sha256 FROM position_events
                   WHERE provider_id=? AND provider_version=? AND event_id=?""",
                identity,
            ).fetchone()
            if existing is not None:
                if (existing["position_id"] != position_id
                        or existing["payload_sha256"] != payload_sha256
                        or reservation["status"] != "committed"):
                    raise LedgerReservationError("fill_event_identity_conflict")
                conn.commit()
                return {
                    "status": "pass", "reason": "first_fill_commit_idempotent_retry",
                    "position_id": position_id,
                    "portfolio_version": state["portfolio_version"],
                    "idempotent": True,
                }

            if state["portfolio_version"] != expected_version:
                raise LedgerReservationError("portfolio_version_conflict")
            if reservation["status"] != "reserved":
                raise LedgerReservationError("reservation_not_active")
            if reservation["expires_at_ms"] < now_ms:
                raise LedgerReservationError("reservation_expired")
            if (not _exact_int(evidence.get("stake_lamports"), minimum=1)
                    or evidence["stake_lamports"] != int(reservation["stake_lamports"])):
                raise LedgerReservationError("fill_stake_binding_mismatch")

            route_json = reservation["route_program_ids_json"]
            conn.execute(
                """INSERT INTO positions
                   (position_id,portfolio_id,reservation_id,mint,quote_mint,
                    route_program_ids_json,stake_lamports,opened_at_ms,status,
                    remaining_token_amount_raw,last_manifest_sha256,last_reconciliation_id,
                    token_owner,token_program_id)
                   VALUES(?,?,?,?,?,?,?,?, 'open', ?,NULL,NULL,?,?)""",
                (position_id, self.portfolio_id, reservation_id,
                 reservation["mint"], reservation["quote_mint"], route_json,
                 reservation["stake_lamports"], now_ms,
                 str(validation["token_amount_raw"]), evidence["token_owner"],
                 evidence["token_program_id"]),
            )
            if _fault_injector:
                _fault_injector("after_position_insert")
            order = tuple(_u64_text(validation[key]) for key in (
                "slot", "transaction_index", "instruction_index",
                "inner_instruction_index", "event_index",
            ))
            conn.execute(
                """INSERT INTO position_events
                   (provider_id,provider_version,event_id,position_id,mint,quote_mint,
                    route_program_ids_json,slot,transaction_index,instruction_index,
                    inner_instruction_index,event_index,payload_json,payload_sha256,accepted_at_ms)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (*identity, position_id, reservation["mint"], reservation["quote_mint"],
                 route_json, *order, payload_json, payload_sha256, now_ms),
            )
            conn.execute(
                """INSERT INTO event_claims
                   (provider_id,provider_version,event_id,position_id,event_sha256)
                   VALUES(?,?,?,?,?)""",
                (*identity, position_id, payload_sha256),
            )
            if _fault_injector:
                _fault_injector("after_event_claim")
            conn.execute(
                """UPDATE reservations SET status='committed'
                   WHERE reservation_id=? AND status='reserved'""",
                (reservation_id,),
            )
            next_version = state["portfolio_version"] + 1
            updated = conn.execute(
                """UPDATE portfolio_state SET portfolio_version=?
                   WHERE portfolio_id=? AND portfolio_version=?""",
                (next_version, self.portfolio_id, expected_version),
            )
            if updated.rowcount != 1:
                raise LedgerReservationError("portfolio_version_update_failed")
            if _fault_injector:
                _fault_injector("after_commit_state")
            conn.commit()
            return {
                "status": "pass", "reason": "first_fill_committed",
                "position_id": position_id, "portfolio_version": next_version,
                "idempotent": False,
            }
        except Exception as exc:
            if conn.in_transaction:
                conn.rollback()
            if isinstance(exc, LedgerReservationError):
                raise
            if isinstance(exc, sqlite3.IntegrityError):
                raise LedgerReservationError("first_fill_integrity_conflict") from exc
            raise


    def append_position_event(self, *, position_id, evidence, now_ms,
                              expected_version, _fault_injector=None):
        """Atomically append one finalized partial fill or close event.

        Exposure is reconstructed from the entire validated execution-ordered
        stream. A zero balance does not close the position or release capacity:
        independent complete-manifest and finalized-balance proof are still
        required. Provider approval remains empty in production.
        """
        if not _valid_text(position_id):
            raise LedgerReservationError("position_id_invalid")
        if not _exact_int(now_ms) or not _exact_int(expected_version):
            raise LedgerReservationError("position_event_numeric_input_invalid")
        conn = self._connection
        try:
            conn.execute("BEGIN IMMEDIATE")
            state = conn.execute(
                "SELECT * FROM portfolio_state WHERE portfolio_id=?",
                (self.portfolio_id,),
            ).fetchone()
            position = conn.execute(
                """SELECT * FROM positions
                   WHERE portfolio_id=? AND position_id=?""",
                (self.portfolio_id, position_id),
            ).fetchone()
            if state is None or position is None:
                raise LedgerReservationError("position_not_found")
            expected = {
                "position_id": position_id,
                "mint": position["mint"],
                "quote_mint": position["quote_mint"],
                "route_program_ids": json.loads(position["route_program_ids_json"]),
                "token_owner": position["token_owner"],
                "token_program_id": position["token_program_id"],
            }
            validation = validate_position_accounting_event(
                evidence, expected, now_ms=now_ms,
            )
            if validation.get("status") != "pass":
                raise LedgerReservationError(
                    "position_event_" + validation.get("reason", "invalid")
                )
            payload_json = _canonical_json(evidence)
            payload_sha256 = hashlib.sha256(payload_json.encode("utf-8")).hexdigest()
            identity = (validation["provider_id"], validation["provider_version"],
                        validation["event_id"])
            existing = conn.execute(
                """SELECT position_id,payload_sha256 FROM position_events
                   WHERE provider_id=? AND provider_version=? AND event_id=?""",
                identity,
            ).fetchone()
            if existing is not None:
                if (existing["position_id"] != position_id
                        or existing["payload_sha256"] != payload_sha256):
                    raise LedgerReservationError("position_event_identity_conflict")
                conn.commit()
                return {
                    "status": "pass", "reason": "position_event_idempotent_retry",
                    "position_id": position_id,
                    "portfolio_version": state["portfolio_version"],
                    "idempotent": True,
                    "remaining_token_amount_raw": int(position["remaining_token_amount_raw"]),
                }
            if state["portfolio_version"] != expected_version:
                raise LedgerReservationError("portfolio_version_conflict")
            if position["status"] != "open":
                raise LedgerReservationError("position_not_open")
            if not _exact_int(evidence.get("stake_lamports"), minimum=1):
                raise LedgerReservationError("position_event_stake_invalid")
            reservation = conn.execute(
                "SELECT stake_lamports FROM reservations WHERE reservation_id=?",
                (position["reservation_id"],),
            ).fetchone()
            if reservation is None or evidence["stake_lamports"] != int(reservation["stake_lamports"]):
                raise LedgerReservationError("position_event_stake_binding_mismatch")

            rows = conn.execute(
                """SELECT payload_json,accepted_at_ms FROM position_events
                   WHERE position_id=?
                   ORDER BY slot,transaction_index,instruction_index,
                            inner_instruction_index,event_index""",
                (position_id,),
            ).fetchall()
            normalized = []
            for row in rows:
                prior_evidence = json.loads(row["payload_json"])
                prior_validation = validate_position_accounting_event(
                    prior_evidence, expected, now_ms=row["accepted_at_ms"],
                )
                if prior_validation.get("status") != "pass":
                    raise LedgerReservationError("stored_position_event_revalidation_failed")
                normalized.append(prior_validation)
            normalized.append(validation)
            accounting = reconcile_position_event_stream(
                normalized, position_id=position_id,
            )
            if accounting.get("status") != "pass":
                raise LedgerReservationError(
                    "position_event_accounting_" + accounting.get("reason", "invalid")
                )
            if _fault_injector:
                _fault_injector("after_accounting_reconstruction")

            order = tuple(_u64_text(validation[key]) for key in (
                "slot", "transaction_index", "instruction_index",
                "inner_instruction_index", "event_index",
            ))
            conn.execute(
                """INSERT INTO position_events
                   (provider_id,provider_version,event_id,position_id,mint,quote_mint,
                    route_program_ids_json,slot,transaction_index,instruction_index,
                    inner_instruction_index,event_index,payload_json,payload_sha256,accepted_at_ms)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (*identity, position_id, position["mint"], position["quote_mint"],
                 position["route_program_ids_json"], *order, payload_json,
                 payload_sha256, now_ms),
            )
            if _fault_injector:
                _fault_injector("after_event_insert")
            conn.execute(
                """INSERT INTO event_claims
                   (provider_id,provider_version,event_id,position_id,event_sha256)
                   VALUES(?,?,?,?,?)""",
                (*identity, position_id, payload_sha256),
            )
            if _fault_injector:
                _fault_injector("after_event_claim")
            # Keep the position open even at zero reconstructed exposure. Only
            # a separate independently verified reconciliation may close it.
            conn.execute(
                """UPDATE positions SET remaining_token_amount_raw=?
                   WHERE position_id=? AND status='open'""",
                (str(accounting["remaining_token_amount_raw"]), position_id),
            )
            next_version = state["portfolio_version"] + 1
            updated = conn.execute(
                """UPDATE portfolio_state SET portfolio_version=?
                   WHERE portfolio_id=? AND portfolio_version=?""",
                (next_version, self.portfolio_id, expected_version),
            )
            if updated.rowcount != 1:
                raise LedgerReservationError("portfolio_version_update_failed")
            if _fault_injector:
                _fault_injector("after_portfolio_version")
            conn.commit()
            return {
                "status": "pass", "reason": "position_event_appended",
                "position_id": position_id,
                "portfolio_version": next_version,
                "idempotent": False,
                "event_count": accounting["event_count"],
                "remaining_token_amount_raw": accounting["remaining_token_amount_raw"],
                "position_status": "open",
                "capacity_released": False,
            }
        except Exception as exc:
            if conn.in_transaction:
                conn.rollback()
            if isinstance(exc, LedgerReservationError):
                raise
            if isinstance(exc, sqlite3.IntegrityError):
                raise LedgerReservationError("position_event_integrity_conflict") from exc
            raise


    def accept_position_manifest(self, *, position_id, evidence, now_ms,
                                 expected_version, _fault_injector=None):
        """Atomically accept a provider-approved complete finalized event manifest.

        Exact identity-set equality is checked against the persisted event stream.
        This is not an independent balance proof and cannot close a position.
        """
        if not _valid_text(position_id):
            raise LedgerReservationError("position_id_invalid")
        if not _exact_int(now_ms) or not _exact_int(expected_version):
            raise LedgerReservationError("manifest_numeric_input_invalid")
        conn = self._connection
        try:
            conn.execute("BEGIN IMMEDIATE")
            state = conn.execute(
                "SELECT * FROM portfolio_state WHERE portfolio_id=?",
                (self.portfolio_id,),
            ).fetchone()
            position = conn.execute(
                "SELECT * FROM positions WHERE portfolio_id=? AND position_id=?",
                (self.portfolio_id, position_id),
            ).fetchone()
            if state is None or position is None:
                raise LedgerReservationError("position_not_found")
            expected = {
                "position_id": position_id, "mint": position["mint"],
                "quote_mint": position["quote_mint"],
                "route_program_ids": json.loads(position["route_program_ids_json"]),
            }
            validation = validate_position_manifest(evidence, expected, now_ms=now_ms)
            if validation.get("status") != "pass":
                raise LedgerReservationError("position_manifest_" + validation.get("reason", "invalid"))
            payload_json = _canonical_json(evidence)
            payload_sha256 = hashlib.sha256(payload_json.encode("utf-8")).hexdigest()
            prior = conn.execute(
                "SELECT manifest_json,manifest_sha256 FROM position_manifests WHERE manifest_id=?",
                (validation["manifest_id"],),
            ).fetchone()
            if prior is not None:
                if prior["manifest_sha256"] != payload_sha256 or prior["manifest_json"] != payload_json:
                    raise LedgerReservationError("position_manifest_identity_conflict")
                conn.commit()
                return {"status": "pass", "reason": "position_manifest_idempotent_retry",
                        "position_id": position_id, "manifest_id": validation["manifest_id"],
                        "portfolio_version": state["portfolio_version"], "idempotent": True}
            if state["portfolio_version"] != expected_version:
                raise LedgerReservationError("portfolio_version_conflict")
            if position["status"] != "open":
                raise LedgerReservationError("position_not_open")
            stored = conn.execute(
                """SELECT provider_id,provider_version,event_id,slot,transaction_index,
                          instruction_index,inner_instruction_index,event_index
                   FROM position_events WHERE position_id=?""",
                (position_id,),
            ).fetchall()
            actual_ids = {(row["provider_id"], row["provider_version"], row["event_id"])
                          for row in stored}
            supplied_ids = set(validation["event_identities"])
            if not actual_ids or supplied_ids != actual_ids:
                raise LedgerReservationError("position_manifest_event_identity_set_mismatch")
            watermark = validation["watermark"]
            if any(tuple(int(row[key]) for key in (
                    "slot", "transaction_index", "instruction_index",
                    "inner_instruction_index", "event_index")) > watermark
                   for row in stored):
                raise LedgerReservationError("position_manifest_watermark_before_stored_event")
            if _fault_injector:
                _fault_injector("after_manifest_validation")
            conn.execute(
                """INSERT INTO position_manifests
                   (manifest_id,position_id,provider_id,provider_version,manifest_json,
                    manifest_sha256,watermark_slot,validation_report_sha256,accepted_at_ms)
                   VALUES(?,?,?,?,?,?,?,?,?)""",
                (validation["manifest_id"], position_id, validation["provider_id"],
                 validation["provider_version"], payload_json, payload_sha256,
                 _u64_text(watermark[0]), evidence["validation_report_sha256"], now_ms),
            )
            if _fault_injector:
                _fault_injector("after_manifest_insert")
            next_version = state["portfolio_version"] + 1
            updated = conn.execute(
                "UPDATE portfolio_state SET portfolio_version=? WHERE portfolio_id=? AND portfolio_version=?",
                (next_version, self.portfolio_id, expected_version),
            )
            if updated.rowcount != 1:
                raise LedgerReservationError("portfolio_version_update_failed")
            conn.commit()
            return {"status": "pass", "reason": "position_manifest_accepted",
                    "position_id": position_id, "manifest_id": validation["manifest_id"],
                    "portfolio_version": next_version, "idempotent": False,
                    "event_count": len(actual_ids), "capacity_released": False}
        except Exception as exc:
            if conn.in_transaction:
                conn.rollback()
            if isinstance(exc, LedgerReservationError):
                raise
            if isinstance(exc, sqlite3.IntegrityError):
                raise LedgerReservationError("position_manifest_integrity_conflict") from exc
            raise

    def accept_balance_proof(self, *, position_id, evidence, now_ms,
                             expected_version, _fault_injector=None):
        """Atomically accept a finalized balance proof against an accepted manifest.

        This records reconciliation evidence only. It never closes the position
        or releases capacity. Provider approval registries remain separate and
        empty by default.
        """
        if not _valid_text(position_id):
            raise LedgerReservationError("position_id_invalid")
        if (not isinstance(evidence, dict) or not _valid_text(evidence.get("manifest_id"))
                or not _exact_int(now_ms) or not _exact_int(expected_version)):
            raise LedgerReservationError("balance_proof_numeric_or_manifest_input_invalid")

        conn = self._connection
        try:
            conn.execute("BEGIN IMMEDIATE")
            state = conn.execute(
                "SELECT * FROM portfolio_state WHERE portfolio_id=?",
                (self.portfolio_id,),
            ).fetchone()
            position = conn.execute(
                "SELECT * FROM positions WHERE portfolio_id=? AND position_id=?",
                (self.portfolio_id, position_id),
            ).fetchone()
            if state is None or position is None:
                raise LedgerReservationError("position_not_found")
            if position["status"] != "open":
                raise LedgerReservationError("position_not_open")
            if not position["token_owner"] or not position["token_program_id"]:
                raise LedgerReservationError("position_token_context_missing")

            manifest_row = conn.execute(
                """SELECT * FROM position_manifests
                   WHERE manifest_id=? AND position_id=?""",
                (evidence["manifest_id"], position_id),
            ).fetchone()
            if manifest_row is None:
                raise LedgerReservationError("balance_proof_manifest_not_accepted")
            manifest_payload = json.loads(manifest_row["manifest_json"])
            manifest_json = _canonical_json(manifest_payload)
            manifest_digest = hashlib.sha256(manifest_json.encode("utf-8")).hexdigest()
            if (manifest_json != manifest_row["manifest_json"]
                    or manifest_digest != manifest_row["manifest_sha256"]):
                raise LedgerReservationError("stored_manifest_payload_hash_mismatch")
            manifest_expected = {
                "position_id": position_id, "mint": position["mint"],
                "quote_mint": position["quote_mint"],
                "route_program_ids": json.loads(position["route_program_ids_json"]),
            }
            manifest_validation = validate_position_manifest(
                manifest_payload, manifest_expected, now_ms=now_ms,
            )
            if manifest_validation.get("status") != "pass":
                raise LedgerReservationError(
                    "balance_proof_manifest_revalidation_"
                    + manifest_validation.get("reason", "failed")
                )
            if (manifest_row["manifest_id"] != manifest_validation["manifest_id"]
                    or manifest_row["provider_id"] != manifest_validation["provider_id"]
                    or manifest_row["provider_version"] != manifest_validation["provider_version"]
                    or manifest_row["validation_report_sha256"] != manifest_payload["validation_report_sha256"]
                    or manifest_row["watermark_slot"] != _u64_text(manifest_validation["watermark"][0])):
                raise LedgerReservationError("stored_manifest_row_binding_mismatch")

            event_rows = conn.execute(
                """SELECT * FROM position_events WHERE position_id=?
                   ORDER BY slot,transaction_index,instruction_index,
                            inner_instruction_index,event_index""",
                (position_id,),
            ).fetchall()
            normalized_events = []
            actual_identities = set()
            event_orders = []
            for row in event_rows:
                payload = json.loads(row["payload_json"])
                canonical = _canonical_json(payload)
                digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
                if canonical != row["payload_json"] or digest != row["payload_sha256"]:
                    raise LedgerReservationError("stored_position_event_payload_hash_mismatch")
                expected_event = {
                    "position_id": position_id, "mint": position["mint"],
                    "quote_mint": position["quote_mint"],
                    "route_program_ids": json.loads(position["route_program_ids_json"]),
                    "token_owner": position["token_owner"],
                    "token_program_id": position["token_program_id"],
                }
                event_validation = validate_position_accounting_event(
                    payload, expected_event, now_ms=row["accepted_at_ms"],
                )
                if event_validation.get("status") != "pass":
                    raise LedgerReservationError(
                        "stored_position_event_revalidation_"
                        + event_validation.get("reason", "failed")
                    )
                identity = (
                    event_validation["provider_id"],
                    event_validation["provider_version"],
                    event_validation["event_id"],
                )
                if (identity != (row["provider_id"], row["provider_version"], row["event_id"])
                        or row["mint"] != position["mint"]
                        or row["quote_mint"] != position["quote_mint"]
                        or row["route_program_ids_json"] != position["route_program_ids_json"]):
                    raise LedgerReservationError("stored_position_event_row_binding_mismatch")
                order = tuple(int(row[key]) for key in (
                    "slot", "transaction_index", "instruction_index",
                    "inner_instruction_index", "event_index",
                ))
                if order != tuple(event_validation[key] for key in (
                    "slot", "transaction_index", "instruction_index",
                    "inner_instruction_index", "event_index",
                )):
                    raise LedgerReservationError("stored_position_event_coordinate_mismatch")
                claim = conn.execute(
                    """SELECT position_id,event_sha256 FROM event_claims
                       WHERE provider_id=? AND provider_version=? AND event_id=?""",
                    identity,
                ).fetchone()
                if (claim is None or claim["position_id"] != position_id
                        or claim["event_sha256"] != digest):
                    raise LedgerReservationError("stored_position_event_claim_missing_or_mismatched")
                actual_identities.add(identity)
                event_orders.append(order)
                normalized_events.append(event_validation)

            claim_count = conn.execute(
                "SELECT COUNT(*) FROM event_claims WHERE position_id=?",
                (position_id,),
            ).fetchone()[0]
            if claim_count != len(event_rows):
                raise LedgerReservationError("stored_position_event_claim_count_mismatch")
            if not actual_identities or set(manifest_validation["event_identities"]) != actual_identities:
                raise LedgerReservationError("balance_proof_manifest_event_identity_set_mismatch")
            if any(order > manifest_validation["watermark"] for order in event_orders):
                raise LedgerReservationError("balance_proof_manifest_watermark_stale")
            accounting = reconcile_position_event_stream(
                normalized_events, position_id=position_id,
            )
            if accounting.get("status") != "pass":
                raise LedgerReservationError(
                    "balance_proof_event_accounting_"
                    + accounting.get("reason", "invalid")
                )

            expected_proof = {
                "manifest_id": evidence["manifest_id"],
                "position_id": position_id, "mint": position["mint"],
                "token_owner": position["token_owner"],
                "token_program_id": position["token_program_id"],
            }
            proof_validation = validate_balance_proof(
                evidence, expected_proof, now_ms=now_ms,
            )
            if proof_validation.get("status") != "pass":
                raise LedgerReservationError(
                    "balance_proof_" + proof_validation.get("reason", "invalid")
                )
            if proof_validation["aggregate_amount_raw"] != accounting["remaining_token_amount_raw"]:
                raise LedgerReservationError("balance_proof_event_exposure_mismatch")

            payload_json = _canonical_json(evidence)
            payload_sha256 = hashlib.sha256(payload_json.encode("utf-8")).hexdigest()
            prior = conn.execute(
                """SELECT position_id,manifest_id,balance_proof_json,balance_proof_sha256
                   FROM reconciliations WHERE reconciliation_id=?""",
                (proof_validation["proof_id"],),
            ).fetchone()
            if prior is not None:
                if (prior["position_id"] != position_id
                        or prior["manifest_id"] != evidence["manifest_id"]
                        or prior["balance_proof_json"] != payload_json
                        or prior["balance_proof_sha256"] != payload_sha256):
                    raise LedgerReservationError("balance_proof_identity_conflict")
                conn.commit()
                return {
                    "status": "pass", "reason": "balance_proof_idempotent_retry",
                    "position_id": position_id, "proof_id": proof_validation["proof_id"],
                    "portfolio_version": state["portfolio_version"],
                    "idempotent": True, "position_status": "open",
                    "capacity_released": False,
                }
            if state["portfolio_version"] != expected_version:
                raise LedgerReservationError("portfolio_version_conflict")
            if _fault_injector:
                _fault_injector("after_balance_proof_validation")
            conn.execute(
                """INSERT INTO reconciliations
                   (reconciliation_id,position_id,manifest_id,balance_proof_json,
                    balance_proof_sha256,remaining_token_amount_raw,observation_slot,
                    accepted_at_ms)
                   VALUES(?,?,?,?,?,?,?,?)""",
                (proof_validation["proof_id"], position_id, evidence["manifest_id"],
                 payload_json, payload_sha256,
                 str(proof_validation["aggregate_amount_raw"]),
                 _u64_text(proof_validation["observation_slot"]), now_ms),
            )
            if _fault_injector:
                _fault_injector("after_balance_proof_insert")
            next_version = state["portfolio_version"] + 1
            updated = conn.execute(
                """UPDATE portfolio_state SET portfolio_version=?
                   WHERE portfolio_id=? AND portfolio_version=?""",
                (next_version, self.portfolio_id, expected_version),
            )
            if updated.rowcount != 1:
                raise LedgerReservationError("portfolio_version_update_failed")
            if _fault_injector:
                _fault_injector("after_portfolio_version")
            conn.commit()
            return {
                "status": "pass", "reason": "balance_proof_accepted",
                "position_id": position_id, "proof_id": proof_validation["proof_id"],
                "portfolio_version": next_version, "idempotent": False,
                "event_count": accounting["event_count"],
                "remaining_token_amount_raw": proof_validation["aggregate_amount_raw"],
                "position_status": "open", "capacity_released": False,
            }
        except Exception as exc:
            if conn.in_transaction:
                conn.rollback()
            if isinstance(exc, LedgerReservationError):
                raise
            if isinstance(exc, sqlite3.IntegrityError):
                raise LedgerReservationError("balance_proof_integrity_conflict") from exc
            raise

    def integrity_check(self):
        try:
            rows = self._connection.execute("PRAGMA integrity_check").fetchall()
            values = [row[0] for row in rows]
            if values == ["ok"]:
                return {"status": "pass", "reason": "ledger_integrity_ok"}
            return {"status": "abstain", "reason": "ledger_integrity_failure",
                    "details": values}
        except sqlite3.Error:
            return {"status": "abstain", "reason": "ledger_integrity_check_failed"}

    def close_position_with_balance_proof(self, *, position_id, manifest_id,
                                          reconciliation_id, now_ms,
                                          expected_version, _fault_injector=None):
        """Close only against a fresh, accepted finalized zero-balance proof.

        All evidence is revalidated under the same write transaction as the
        status/version update. This is a local ledger transition, not an RPC
        verifier or execution adapter.
        """
        if (not _valid_text(position_id) or not _valid_text(manifest_id)
                or not _valid_text(reconciliation_id)
                or not _exact_int(now_ms) or not _exact_int(expected_version)):
            raise LedgerReservationError("position_closure_input_invalid")
        conn = self._connection
        # Idempotency must not turn a previously closed row into a permanent
        # success token after its persisted provider evidence is revoked/tampered.
        preflight = conn.execute(
            "SELECT status FROM positions WHERE portfolio_id=? AND position_id=?",
            (self.portfolio_id, position_id),
        ).fetchone()
        if preflight is not None and preflight["status"] == "closed":
            recovery = self.recover()
            closure_invalid = any(
                item.get("position_id") == position_id
                and item.get("evidence") == "position_closure"
                for item in recovery.get("evidence_abstentions", [])
            )
            if (closure_invalid or recovery.get("reason") in (
                    "ledger_integrity_failure", "ledger_integrity_check_failed",
                    "ledger_recovery_read_failed", "persisted_risk_amount_invalid")):
                raise LedgerReservationError("position_closure_recovery_revalidation_failed")
        try:
            conn.execute("BEGIN IMMEDIATE")
            state = conn.execute(
                "SELECT * FROM portfolio_state WHERE portfolio_id=?",
                (self.portfolio_id,),
            ).fetchone()
            position = conn.execute(
                "SELECT * FROM positions WHERE portfolio_id=? AND position_id=?",
                (self.portfolio_id, position_id),
            ).fetchone()
            if state is None or position is None:
                raise LedgerReservationError("position_not_found")
            if position["status"] == "closed":
                if (position["closure_manifest_id"] != manifest_id
                        or position["closure_reconciliation_id"] != reconciliation_id):
                    raise LedgerReservationError("position_closure_identity_conflict")
                conn.commit()
                return {"status": "pass", "reason": "position_closure_idempotent_retry",
                        "position_id": position_id, "portfolio_version": state["portfolio_version"],
                        "idempotent": True, "position_status": "closed",
                        "capacity_released": True}
            if position["status"] != "open":
                raise LedgerReservationError("position_not_open")
            if state["portfolio_version"] != expected_version:
                raise LedgerReservationError("portfolio_version_conflict")
            if not position["token_owner"] or not position["token_program_id"]:
                raise LedgerReservationError("position_token_context_missing")

            manifest_row = conn.execute(
                "SELECT * FROM position_manifests WHERE manifest_id=? AND position_id=?",
                (manifest_id, position_id),
            ).fetchone()
            proof_row = conn.execute(
                "SELECT * FROM reconciliations WHERE reconciliation_id=? AND position_id=? AND manifest_id=?",
                (reconciliation_id, position_id, manifest_id),
            ).fetchone()
            if manifest_row is None:
                raise LedgerReservationError("position_closure_manifest_missing")
            if proof_row is None:
                raise LedgerReservationError("position_closure_balance_proof_missing")
            manifest_payload = json.loads(manifest_row["manifest_json"])
            manifest_json = _canonical_json(manifest_payload)
            if (manifest_json != manifest_row["manifest_json"]
                    or hashlib.sha256(manifest_json.encode()).hexdigest() != manifest_row["manifest_sha256"]):
                raise LedgerReservationError("stored_manifest_payload_hash_mismatch")
            manifest_expected = {"position_id": position_id, "mint": position["mint"],
                "quote_mint": position["quote_mint"],
                "route_program_ids": json.loads(position["route_program_ids_json"])}
            mv = validate_position_manifest(manifest_payload, manifest_expected, now_ms=now_ms)
            if mv.get("status") != "pass":
                raise LedgerReservationError("position_closure_manifest_" + mv.get("reason", "invalid"))
            if (manifest_row["provider_id"] != mv["provider_id"]
                    or manifest_row["provider_version"] != mv["provider_version"]
                    or manifest_row["manifest_id"] != mv["manifest_id"]
                    or manifest_row["watermark_slot"] != _u64_text(mv["watermark"][0])):
                raise LedgerReservationError("stored_manifest_row_binding_mismatch")

            proof_payload = json.loads(proof_row["balance_proof_json"])
            proof_json = _canonical_json(proof_payload)
            if (proof_json != proof_row["balance_proof_json"]
                    or hashlib.sha256(proof_json.encode()).hexdigest() != proof_row["balance_proof_sha256"]):
                raise LedgerReservationError("balance_proof_payload_hash_mismatch")
            proof_expected = {"manifest_id": manifest_id, "position_id": position_id,
                "mint": position["mint"], "token_owner": position["token_owner"],
                "token_program_id": position["token_program_id"]}
            pv = validate_balance_proof(proof_payload, proof_expected, now_ms=now_ms)
            if pv.get("status") != "pass":
                raise LedgerReservationError("position_closure_balance_proof_" + pv.get("reason", "invalid"))
            if (manifest_row["accepted_at_ms"] > now_ms
                    or proof_row["accepted_at_ms"] > now_ms
                    or proof_row["accepted_at_ms"] < manifest_row["accepted_at_ms"]):
                raise LedgerReservationError("position_closure_evidence_acceptance_time_order_invalid")
            if (pv["proof_id"] != reconciliation_id
                    or pv["aggregate_amount_raw"] != 0
                    or proof_row["remaining_token_amount_raw"] != "0"
                    or proof_row["observation_slot"] != _u64_text(pv["observation_slot"])):
                raise LedgerReservationError("position_closure_requires_exact_zero_balance")

            event_rows = conn.execute(
                """SELECT * FROM position_events WHERE position_id=?
                   ORDER BY slot,transaction_index,instruction_index,inner_instruction_index,event_index""",
                (position_id,),
            ).fetchall()
            normalized, identities, orders = [], set(), []
            for row in event_rows:
                payload = json.loads(row["payload_json"])
                canonical = _canonical_json(payload)
                digest = hashlib.sha256(canonical.encode()).hexdigest()
                if canonical != row["payload_json"] or digest != row["payload_sha256"]:
                    raise LedgerReservationError("stored_position_event_payload_hash_mismatch")
                expected_event = {"position_id": position_id, "mint": position["mint"],
                    "quote_mint": position["quote_mint"],
                    "route_program_ids": json.loads(position["route_program_ids_json"]),
                    "token_owner": position["token_owner"],
                    "token_program_id": position["token_program_id"]}
                ev = validate_position_accounting_event(payload, expected_event,
                                                        now_ms=row["accepted_at_ms"])
                if ev.get("status") != "pass":
                    raise LedgerReservationError("stored_position_event_revalidation_" + ev.get("reason", "failed"))
                identity = (ev["provider_id"], ev["provider_version"], ev["event_id"])
                if identity != (row["provider_id"], row["provider_version"], row["event_id"]):
                    raise LedgerReservationError("stored_position_event_row_binding_mismatch")
                claim = conn.execute(
                    """SELECT position_id,event_sha256 FROM event_claims
                       WHERE provider_id=? AND provider_version=? AND event_id=?""", identity).fetchone()
                if claim is None or claim["position_id"] != position_id or claim["event_sha256"] != digest:
                    raise LedgerReservationError("stored_position_event_claim_missing_or_mismatched")
                order = tuple(int(row[k]) for k in ("slot","transaction_index","instruction_index",
                                                    "inner_instruction_index","event_index"))
                if order != tuple(ev[k] for k in ("slot","transaction_index","instruction_index",
                                                  "inner_instruction_index","event_index")):
                    raise LedgerReservationError("stored_position_event_coordinate_mismatch")
                identities.add(identity); orders.append(order); normalized.append(ev)
            claim_count = conn.execute(
                "SELECT COUNT(*) FROM event_claims WHERE position_id=?", (position_id,)).fetchone()[0]
            if not normalized or claim_count != len(event_rows):
                raise LedgerReservationError("stored_position_event_claim_count_mismatch")
            if identities != set(mv["event_identities"]):
                raise LedgerReservationError("position_closure_manifest_event_identity_set_mismatch")
            if any(order > mv["watermark"] for order in orders):
                raise LedgerReservationError("position_closure_manifest_watermark_stale")
            accounting = reconcile_position_event_stream(normalized, position_id=position_id)
            if accounting.get("status") != "pass":
                raise LedgerReservationError("position_closure_event_accounting_" + accounting.get("reason", "invalid"))
            if accounting["remaining_token_amount_raw"] != 0:
                raise LedgerReservationError("position_closure_event_exposure_nonzero")
            if _fault_injector:
                _fault_injector("after_closure_validation")
            next_version = state["portfolio_version"] + 1
            updated = conn.execute(
                """UPDATE positions SET status='closed',remaining_token_amount_raw='0',
                   closed_at_ms=?,closure_manifest_id=?,closure_reconciliation_id=?
                   WHERE position_id=? AND portfolio_id=? AND status='open'""",
                (now_ms, manifest_id, reconciliation_id, position_id, self.portfolio_id))
            if updated.rowcount != 1:
                raise LedgerReservationError("position_closure_status_update_failed")
            if _fault_injector:
                _fault_injector("after_position_status_update")
            version_update = conn.execute(
                """UPDATE portfolio_state SET portfolio_version=?
                   WHERE portfolio_id=? AND portfolio_version=?""",
                (next_version, self.portfolio_id, expected_version))
            if version_update.rowcount != 1:
                raise LedgerReservationError("portfolio_version_update_failed")
            if _fault_injector:
                _fault_injector("after_version_update")
            conn.commit()
            return {"status": "pass", "reason": "position_closed_zero_balance_proven",
                    "position_id": position_id, "manifest_id": manifest_id,
                    "reconciliation_id": reconciliation_id,
                    "portfolio_version": next_version, "idempotent": False,
                    "position_status": "closed", "capacity_released": True}
        except Exception as exc:
            if conn.in_transaction:
                conn.rollback()
            if isinstance(exc, LedgerReservationError):
                raise
            if isinstance(exc, sqlite3.IntegrityError):
                raise LedgerReservationError("position_closure_integrity_conflict") from exc
            raise

    def recover(self):
        """Revalidate durable evidence and recompute capacity without mutation."""
        integrity = self.integrity_check()
        if integrity["status"] != "pass":
            return integrity
        conn = self._connection
        try:
            conn.execute("BEGIN")
            state = conn.execute(
                "SELECT * FROM portfolio_state WHERE portfolio_id=?",
                (self.portfolio_id,),
            ).fetchone()
            if state is None:
                conn.rollback()
                return {"status": "abstain", "reason": "portfolio_state_missing"}
            reservations = conn.execute(
                """SELECT * FROM reservations
                   WHERE portfolio_id=? AND status='reserved'""",
                (self.portfolio_id,),
            ).fetchall()
            all_positions = conn.execute(
                "SELECT * FROM positions WHERE portfolio_id=?",
                (self.portfolio_id,),
            ).fetchall()
            positions = [row for row in all_positions
                         if row["status"] in ("open", "quarantined")]
            events = conn.execute(
                """SELECT e.* FROM position_events e
                   JOIN positions p ON p.position_id=e.position_id
                   WHERE p.portfolio_id=?""",
                (self.portfolio_id,),
            ).fetchall()
            claims = conn.execute(
                """SELECT c.* FROM event_claims c
                   JOIN positions p ON p.position_id=c.position_id
                   WHERE p.portfolio_id=?""",
                (self.portfolio_id,),
            ).fetchall()
            manifests = conn.execute(
                """SELECT m.* FROM position_manifests m
                   JOIN positions p ON p.position_id=m.position_id
                   WHERE p.portfolio_id=?""",
                (self.portfolio_id,),
            ).fetchall()
            reconciliations = conn.execute(
                """SELECT r.* FROM reconciliations r
                   JOIN positions p ON p.position_id=r.position_id
                   WHERE p.portfolio_id=?""",
                (self.portfolio_id,),
            ).fetchall()
            conn.commit()
        except sqlite3.Error:
            if conn.in_transaction:
                conn.rollback()
            return {"status": "abstain", "reason": "ledger_recovery_read_failed"}

        def parse_canonical_amount(raw):
            if (not isinstance(raw, str) or not raw.isascii()
                    or not raw.isdigit() or (len(raw) > 1 and raw.startswith("0"))):
                raise ValueError("persisted_lamport_amount_invalid")
            value = int(raw)
            if value > U64_MAX:
                raise ValueError("persisted_lamport_amount_overflow")
            return value

        try:
            reserved_stake = sum(parse_canonical_amount(row["stake_lamports"])
                                 for row in reservations)
            position_stake = sum(parse_canonical_amount(row["stake_lamports"])
                                 for row in positions)
        except (TypeError, ValueError, OverflowError):
            return {"status": "abstain", "reason": "persisted_risk_amount_invalid"}

        position_by_id = {row["position_id"]: row for row in all_positions}
        claim_by_identity = {
            (row["provider_id"], row["provider_version"], row["event_id"]): row
            for row in claims
        }
        evidence_abstentions = []
        event_ids_by_position = {}
        event_orders_by_position = {}
        event_validations_by_position = {}
        valid_manifest_ids = set()
        valid_manifest_rows = {}
        invalid_manifest_reasons = {}
        for row in events:
            identity = (row["provider_id"], row["provider_version"], row["event_id"])
            position = position_by_id.get(row["position_id"])
            try:
                payload = json.loads(row["payload_json"])
                canonical = _canonical_json(payload)
                digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
                if canonical != row["payload_json"] or digest != row["payload_sha256"]:
                    raise ValueError("event_payload_hash_mismatch")
                if position is None:
                    raise ValueError("event_position_missing")
                expected = {
                    "position_id": position["position_id"],
                    "mint": position["mint"],
                    "quote_mint": position["quote_mint"],
                    "route_program_ids": json.loads(position["route_program_ids_json"]),
                    "token_owner": position["token_owner"],
                    "token_program_id": position["token_program_id"],
                }
                validation = validate_position_accounting_event(
                    payload, expected, now_ms=row["accepted_at_ms"],
                )
                if validation.get("status") != "pass":
                    raise ValueError("event_revalidation_" + validation.get("reason", "failed"))
                if (identity != (validation["provider_id"], validation["provider_version"],
                                 validation["event_id"])
                        or row["mint"] != position["mint"]
                        or row["quote_mint"] != position["quote_mint"]
                        or row["route_program_ids_json"] != position["route_program_ids_json"]):
                    raise ValueError("event_row_binding_mismatch")
                order = tuple(_u64_text(validation[key]) for key in (
                    "slot", "transaction_index", "instruction_index",
                    "inner_instruction_index", "event_index",
                ))
                if order != tuple(row[key] for key in (
                    "slot", "transaction_index", "instruction_index",
                    "inner_instruction_index", "event_index",
                )):
                    raise ValueError("event_execution_coordinate_mismatch")
                claim = claim_by_identity.get(identity)
                if (claim is None or claim["position_id"] != row["position_id"]
                        or claim["event_sha256"] != digest):
                    raise ValueError("event_claim_missing_or_mismatched")
                event_ids_by_position.setdefault(row["position_id"], set()).add(identity)
                event_orders_by_position.setdefault(row["position_id"], []).append(
                    tuple(int(value) for value in order)
                )
                event_validations_by_position.setdefault(row["position_id"], []).append(
                    validation
                )
            except (TypeError, ValueError, KeyError, json.JSONDecodeError) as exc:
                evidence_abstentions.append({
                    "position_id": row["position_id"],
                    "evidence": "position_event",
                    "reason": str(exc) or "event_revalidation_failed",
                })

        if len(claim_by_identity) != len(events):
            evidence_abstentions.append({
                "position_id": None, "evidence": "event_claims",
                "reason": "event_claim_count_mismatch",
            })

        for row in manifests:
            try:
                payload = json.loads(row["manifest_json"])
                canonical = _canonical_json(payload)
                digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
                if canonical != row["manifest_json"] or digest != row["manifest_sha256"]:
                    raise ValueError("manifest_payload_hash_mismatch")
                position = position_by_id.get(row["position_id"])
                if position is None:
                    raise ValueError("manifest_position_missing")
                expected = {
                    "position_id": position["position_id"],
                    "mint": position["mint"],
                    "quote_mint": position["quote_mint"],
                    "route_program_ids": json.loads(position["route_program_ids_json"]),
                }
                validation = validate_position_manifest(
                    payload, expected, now_ms=row["accepted_at_ms"],
                )
                if validation.get("status") != "pass":
                    raise ValueError("manifest_revalidation_" + validation.get("reason", "failed"))
                if (row["manifest_id"] != validation["manifest_id"]
                        or row["provider_id"] != validation["provider_id"]
                        or row["provider_version"] != validation["provider_version"]
                        or row["validation_report_sha256"] != payload["validation_report_sha256"]
                        or row["watermark_slot"] != _u64_text(validation["watermark"][0])):
                    raise ValueError("manifest_row_binding_mismatch")
                if set(validation["event_identities"]) != event_ids_by_position.get(
                        row["position_id"], set()):
                    raise ValueError("manifest_event_identity_set_stale")
                if any(order > validation["watermark"]
                       for order in event_orders_by_position.get(row["position_id"], [])):
                    raise ValueError("manifest_watermark_before_event")
                valid_manifest_ids.add(row["manifest_id"])
                valid_manifest_rows[row["manifest_id"]] = row
            except (TypeError, ValueError, KeyError, json.JSONDecodeError) as exc:
                # Historical manifests may be superseded by later accepted events.
                # Only a manifest referenced by a closed position must remain the
                # current complete identity set for that closure.
                invalid_manifest_reasons[row["manifest_id"]] = (
                    str(exc) or "manifest_revalidation_failed"
                )
                position = position_by_id.get(row["position_id"])
                if position is not None and position["status"] != "closed":
                    evidence_abstentions.append({
                        "position_id": row["position_id"],
                        "evidence": "position_manifest",
                        "reason": invalid_manifest_reasons[row["manifest_id"]],
                    })

        valid_reconciliation_ids = set()
        valid_reconciliation_rows = {}
        invalid_reconciliation_reasons = {}
        for row in reconciliations:
            try:
                payload = json.loads(row["balance_proof_json"])
                canonical = _canonical_json(payload)
                digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
                if canonical != row["balance_proof_json"] or digest != row["balance_proof_sha256"]:
                    raise ValueError("balance_proof_payload_hash_mismatch")
                position = position_by_id.get(row["position_id"])
                if position is None:
                    raise ValueError("balance_proof_position_missing")
                if row["manifest_id"] not in valid_manifest_ids:
                    raise ValueError("balance_proof_manifest_missing_or_invalid")
                if payload.get("manifest_id") != row["manifest_id"]:
                    raise ValueError("balance_proof_manifest_row_binding_mismatch")
                expected = {
                    "manifest_id": row["manifest_id"],
                    "position_id": position["position_id"],
                    "mint": position["mint"],
                    "token_owner": position["token_owner"],
                    "token_program_id": position["token_program_id"],
                }
                validation = validate_balance_proof(
                    payload, expected, now_ms=row["accepted_at_ms"],
                )
                if validation.get("status") != "pass":
                    raise ValueError(
                        "balance_proof_revalidation_" + validation.get("reason", "failed")
                    )
                if (validation["proof_id"] != row["reconciliation_id"]
                        or validation["position_id"] != row["position_id"]
                        or validation["manifest_id"] != row["manifest_id"]
                        or str(validation["aggregate_amount_raw"]) != row["remaining_token_amount_raw"]
                        or _u64_text(validation["observation_slot"]) != row["observation_slot"]):
                    raise ValueError("balance_proof_row_binding_mismatch")
                event_stream = event_validations_by_position.get(row["position_id"], [])
                accounting = reconcile_position_event_stream(
                    event_stream, position_id=row["position_id"],
                )
                if accounting.get("status") != "pass":
                    raise ValueError(
                        "balance_proof_event_accounting_"
                        + accounting.get("reason", "failed")
                    )
                if validation["aggregate_amount_raw"] != accounting["remaining_token_amount_raw"]:
                    raise ValueError("balance_proof_event_exposure_mismatch")
                valid_reconciliation_ids.add(row["reconciliation_id"])
                valid_reconciliation_rows[row["reconciliation_id"]] = (row, validation)
            except (TypeError, ValueError, KeyError, json.JSONDecodeError) as exc:
                # A later event can supersede an earlier balance snapshot. Retain
                # the invalidation reason and enforce it if a closure references it.
                invalid_reconciliation_reasons[row["reconciliation_id"]] = (
                    str(exc) or "balance_proof_revalidation_failed"
                )
                position = position_by_id.get(row["position_id"])
                if position is not None and position["status"] != "closed":
                    evidence_abstentions.append({
                        "position_id": row["position_id"],
                        "evidence": "balance_proof",
                        "reason": invalid_reconciliation_reasons[row["reconciliation_id"]],
                    })

        active_position_count = len(positions)
        # A closed status is not sufficient to release capacity. Recovery
        # independently binds every closure to a valid manifest, accepted proof,
        # and zero reconstructed event exposure. Invalid closures remain allocated.
        unverified_closed_positions = []
        for position in all_positions:
            if position["status"] != "closed":
                continue
            try:
                proof_id = position["closure_reconciliation_id"]
                manifest_id = position["closure_manifest_id"]
                closed_at = position["closed_at_ms"]
                if (not _valid_text(proof_id) or not _valid_text(manifest_id)
                        or not _exact_int(closed_at)):
                    raise ValueError("closed_position_missing_valid_closure_evidence")
                if proof_id not in valid_reconciliation_ids:
                    raise ValueError(invalid_reconciliation_reasons.get(
                        proof_id, "closed_position_balance_proof_missing_or_invalid"))
                if manifest_id not in valid_manifest_ids:
                    raise ValueError(invalid_manifest_reasons.get(
                        manifest_id, "closed_position_manifest_missing_or_invalid"))
                proof_row, proof_validation = valid_reconciliation_rows[proof_id]
                manifest_row = valid_manifest_rows[manifest_id]
                proof_payload = json.loads(proof_row["balance_proof_json"])
                manifest_payload = json.loads(manifest_row["manifest_json"])
                expected_manifest = {
                    "position_id": position["position_id"],
                    "mint": position["mint"],
                    "quote_mint": position["quote_mint"],
                    "route_program_ids": json.loads(position["route_program_ids_json"]),
                }
                closure_manifest_validation = validate_position_manifest(
                    manifest_payload, expected_manifest, now_ms=closed_at)
                if closure_manifest_validation.get("status") != "pass":
                    raise ValueError("closed_position_manifest_invalid_at_closure_"
                                     + closure_manifest_validation.get("reason", "failed"))
                expected_proof = {
                    "manifest_id": manifest_id,
                    "position_id": position["position_id"],
                    "mint": position["mint"],
                    "token_owner": position["token_owner"],
                    "token_program_id": position["token_program_id"],
                }
                closure_proof_validation = validate_balance_proof(
                    proof_payload, expected_proof, now_ms=closed_at)
                if closure_proof_validation.get("status") != "pass":
                    raise ValueError("closed_position_balance_proof_invalid_at_closure_"
                                     + closure_proof_validation.get("reason", "failed"))
                if (manifest_row["accepted_at_ms"] > closed_at
                        or proof_row["accepted_at_ms"] > closed_at
                        or proof_row["accepted_at_ms"] < manifest_row["accepted_at_ms"]):
                    raise ValueError("closed_position_evidence_acceptance_time_order_invalid")
                if (proof_row["position_id"] != position["position_id"]
                        or proof_row["manifest_id"] != manifest_id
                        or closure_manifest_validation["manifest_id"] != manifest_id
                        or closure_proof_validation["proof_id"] != proof_id
                        or proof_validation["aggregate_amount_raw"] != 0
                        or closure_proof_validation["aggregate_amount_raw"] != 0
                        or position["remaining_token_amount_raw"] != "0"
                        or manifest_row["provider_id"] != closure_manifest_validation["provider_id"]
                        or manifest_row["provider_version"] != closure_manifest_validation["provider_version"]):
                    raise ValueError("closed_position_closure_row_binding_mismatch")
                event_stream = event_validations_by_position.get(position["position_id"], [])
                accounting = reconcile_position_event_stream(
                    event_stream, position_id=position["position_id"])
                if (accounting.get("status") != "pass"
                        or accounting["remaining_token_amount_raw"] != 0):
                    raise ValueError("closed_position_event_exposure_not_zero")
            except (TypeError, ValueError, KeyError, json.JSONDecodeError) as exc:
                unverified_closed_positions.append(position)
                evidence_abstentions.append({
                    "position_id": position["position_id"],
                    "evidence": "position_closure",
                    "reason": str(exc) or "closed_position_revalidation_failed",
                })

        if unverified_closed_positions:
            positions = positions + unverified_closed_positions
            try:
                position_stake = sum(parse_canonical_amount(row["stake_lamports"])
                                      for row in positions)
            except (TypeError, ValueError, OverflowError):
                return {"status": "abstain", "reason": "persisted_risk_amount_invalid"}

        reasons = []
        for position in positions:
            missing_context = (not position["token_owner"] or not position["token_program_id"])
            reasons.append({
                "position_id": position["position_id"],
                "reason": ("token_owner_or_program_context_missing" if missing_context
                           else "independent_complete_manifest_and_balance_proof_required"),
            })
        result = {
            "status": "abstain" if positions or evidence_abstentions else "pass",
            "reason": "open_positions_require_independent_reconciliation" if positions
                      else ("persisted_evidence_revalidation_failed" if evidence_abstentions
                            else "ledger_recovered_no_open_positions"),
            "portfolio_version": state["portfolio_version"],
            "reserved_count": len(reservations),
            "open_position_count": active_position_count,
            "allocated_stake_lamports": reserved_stake + position_stake,
            "event_count": len(events),
            "event_claim_count": len(claims),
            "position_abstentions": reasons,
            "evidence_abstentions": evidence_abstentions,
            "capacity_released": False,
        }
        if (len(reservations) + len(positions) > state["max_open_positions"]
                or reserved_stake + position_stake > int(state["max_total_stake_lamports"])):
            result["status"] = "abstain"
            result["reason"] = "persisted_capacity_invariant_violation"
        return result
