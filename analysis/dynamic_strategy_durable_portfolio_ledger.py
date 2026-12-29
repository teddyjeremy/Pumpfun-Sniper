"""SQLite schema and read-only recovery for the offline durable portfolio ledger.

This is deliberately a bootstrap/recovery foundation, not a trading adapter.
It does not write reservations, accept provider evidence, or release capacity.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path


SCHEMA_VERSION = 1
U64_MAX = (1 << 64) - 1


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
            if meta is None or meta["schema_version"] != SCHEMA_VERSION:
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

    def recover(self):
        """Recompute persisted capacity without mutating or releasing anything."""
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
            positions = conn.execute(
                """SELECT * FROM positions
                   WHERE portfolio_id=? AND status IN ('open','quarantined')""",
                (self.portfolio_id,),
            ).fetchall()
            event_count = conn.execute(
                """SELECT COUNT(*) FROM position_events e
                   JOIN positions p ON p.position_id=e.position_id
                   WHERE p.portfolio_id=?""",
                (self.portfolio_id,),
            ).fetchone()[0]
            claims = conn.execute(
                """SELECT COUNT(*) FROM event_claims c
                   JOIN positions p ON p.position_id=c.position_id
                   WHERE p.portfolio_id=?""",
                (self.portfolio_id,),
            ).fetchone()[0]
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
        reasons = []
        for position in positions:
            reasons.append({
                "position_id": position["position_id"],
                "reason": "independent_complete_manifest_and_balance_proof_required",
            })
        result = {
            "status": "abstain" if positions else "pass",
            "reason": "open_positions_require_independent_reconciliation" if positions
                      else "ledger_recovered_no_open_positions",
            "portfolio_version": state["portfolio_version"],
            "reserved_count": len(reservations),
            "open_position_count": len(positions),
            "allocated_stake_lamports": reserved_stake + position_stake,
            "event_count": event_count,
            "event_claim_count": claims,
            "position_abstentions": reasons,
            "capacity_released": False,
        }
        if (len(reservations) + len(positions) > state["max_open_positions"]
                or reserved_stake + position_stake > int(state["max_total_stake_lamports"])):
            result["status"] = "abstain"
            result["reason"] = "persisted_capacity_invariant_violation"
        return result
