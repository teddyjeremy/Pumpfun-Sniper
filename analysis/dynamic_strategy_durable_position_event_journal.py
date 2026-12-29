"""Durable, offline SQLite journal for validated partial position events.

This is a research recovery primitive, not a live execution component. It stores
immutable provider evidence only after validation, uses SQLite transactions and
unique constraints for durable event identity/order, and reconstructs accounting
after reopening the database. It never mutates portfolio reservations.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading

from analysis.dynamic_strategy_position_event_evidence import (
    validate_position_accounting_event,
)
from analysis.dynamic_strategy_position_event_reconciliation import (
    reconcile_position_event_stream,
)

_ORDER_FIELDS = (
    "slot", "transaction_index", "instruction_index",
    "inner_instruction_index", "event_index",
)


def _canonical_json(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False,
    )


def _sha256(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class DurablePositionEventJournal:
    """SQLite-backed append-only event journal with restart reconstruction.

    The caller supplies an already configured local database path. A journal
    may be closed and reopened to recover events. Provider approval is checked
    on append and again on recovery; the original accepted_at_ms is retained so
    recovery does not incorrectly treat an already accepted event as a new,
    stale observation. Provider revocation still causes recovery to abstain.
    """

    def __init__(self, database_path):
        if not isinstance(database_path, str) or not database_path.strip():
            raise ValueError("database_path_invalid")
        self.database_path = database_path
        self._lock = threading.RLock()
        self._connection = sqlite3.connect(
            database_path, timeout=10, isolation_level=None,
            check_same_thread=False,
        )
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._connection.execute("PRAGMA busy_timeout = 10000")
        if database_path != ":memory:":
            self._connection.execute("PRAGMA journal_mode = WAL")
            self._connection.execute("PRAGMA synchronous = FULL")
        self._connection.executescript("""
            CREATE TABLE IF NOT EXISTS position_events (
                provider_id TEXT NOT NULL,
                provider_version TEXT NOT NULL,
                event_id TEXT NOT NULL,
                position_id TEXT NOT NULL,
                slot TEXT NOT NULL,
                transaction_index TEXT NOT NULL,
                instruction_index TEXT NOT NULL,
                inner_instruction_index TEXT NOT NULL,
                event_index TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                payload_sha256 TEXT NOT NULL,
                accepted_at_ms INTEGER NOT NULL,
                PRIMARY KEY (provider_id, provider_version, event_id),
                UNIQUE (
                    position_id, slot, transaction_index, instruction_index,
                    inner_instruction_index, event_index
                )
            )
        """)
        self._migrate_legacy_coordinate_columns()

    def _migrate_legacy_coordinate_columns(self):
        """Upgrade the first journal schema's signed INTEGER coordinates to u64 TEXT."""
        columns = {
            row["name"]: row["type"].upper()
            for row in self._connection.execute("PRAGMA table_info(position_events)")
        }
        if columns.get("slot") == "TEXT":
            return
        coordinate_fields = (
            "slot", "transaction_index", "instruction_index",
            "inner_instruction_index", "event_index",
        )
        if any(columns.get(field) != "INTEGER" for field in coordinate_fields):
            raise RuntimeError("journal_schema_coordinate_type_unsupported")
        invalid = self._connection.execute(
            """SELECT COUNT(*) FROM position_events
               WHERE typeof(slot) != 'integer' OR slot < 0
                  OR typeof(transaction_index) != 'integer' OR transaction_index < 0
                  OR typeof(instruction_index) != 'integer' OR instruction_index < 0
                  OR typeof(inner_instruction_index) != 'integer' OR inner_instruction_index < 0
                  OR typeof(event_index) != 'integer' OR event_index < 0"""
        ).fetchone()[0]
        if invalid:
            raise RuntimeError("journal_schema_legacy_coordinate_corrupt")
        connection = self._connection
        try:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("ALTER TABLE position_events RENAME TO position_events_legacy")
            connection.execute("""
                CREATE TABLE position_events (
                    provider_id TEXT NOT NULL,
                    provider_version TEXT NOT NULL,
                    event_id TEXT NOT NULL,
                    position_id TEXT NOT NULL,
                    slot TEXT NOT NULL,
                    transaction_index TEXT NOT NULL,
                    instruction_index TEXT NOT NULL,
                    inner_instruction_index TEXT NOT NULL,
                    event_index TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    payload_sha256 TEXT NOT NULL,
                    accepted_at_ms INTEGER NOT NULL,
                    PRIMARY KEY (provider_id, provider_version, event_id),
                    UNIQUE (
                        position_id, slot, transaction_index, instruction_index,
                        inner_instruction_index, event_index
                    )
                )
            """)
            connection.execute("""
                INSERT INTO position_events (
                    provider_id, provider_version, event_id, position_id,
                    slot, transaction_index, instruction_index,
                    inner_instruction_index, event_index, payload_json,
                    payload_sha256, accepted_at_ms
                )
                SELECT provider_id, provider_version, event_id, position_id,
                       printf('%020d', slot),
                       printf('%020d', transaction_index),
                       printf('%020d', instruction_index),
                       printf('%020d', inner_instruction_index),
                       printf('%020d', event_index),
                       payload_json, payload_sha256, accepted_at_ms
                FROM position_events_legacy
            """)
            connection.execute("DROP TABLE position_events_legacy")
            connection.execute("COMMIT")
        except sqlite3.Error as error:
            connection.execute("ROLLBACK")
            raise RuntimeError("journal_schema_migration_failed") from error

    def close(self):
        with self._lock:
            self._connection.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        self.close()

    def append_batch(self, evidence_events, *, expected_position, accepted_at_ms):
        """Validate and atomically append a complete batch.

        Exact retries are idempotent. Reuse of an event identity or execution
        coordinate with a changed/different payload aborts the entire batch.
        No partial insert is committed.
        """
        if not isinstance(evidence_events, list) or not evidence_events:
            return {"status": "abstain", "reason": "events_missing"}
        if (not isinstance(accepted_at_ms, int) or isinstance(accepted_at_ms, bool)
                or accepted_at_ms < 0 or accepted_at_ms > ((1 << 63) - 1)):
            return {"status": "abstain", "reason": "accepted_at_ms_invalid"}
        if not isinstance(expected_position, dict):
            return {"status": "abstain", "reason": "expected_position_invalid"}

        prepared = []
        for index, evidence in enumerate(evidence_events):
            validation = validate_position_accounting_event(
                evidence, expected_position, now_ms=accepted_at_ms,
            )
            if validation.get("status") != "pass":
                return {
                    "status": "abstain",
                    "reason": "accounting_event_validation_failed",
                    "event_index": index,
                    "event_reason": validation.get("reason", "accounting_event_invalid"),
                }
            try:
                payload = _canonical_json(evidence)
            except (TypeError, ValueError, OverflowError):
                return {"status": "abstain", "reason": "event_payload_not_canonical"}
            prepared.append({
                "provider_id": validation["provider_id"],
                "provider_version": validation["provider_version"],
                "event_id": validation["event_id"],
                "position_id": validation["position_id"],
                "order": tuple(f"{validation[field]:020d}" for field in _ORDER_FIELDS),
                "payload": payload,
                "digest": _sha256(payload),
                "accepted_at_ms": accepted_at_ms,
            })

        position_ids = {item["position_id"] for item in prepared}
        if len(position_ids) != 1:
            return {"status": "abstain", "reason": "batch_position_mismatch"}

        inserted = 0
        idempotent = 0
        with self._lock:
            connection = self._connection
            try:
                connection.execute("BEGIN IMMEDIATE")
                for item in prepared:
                    existing = connection.execute(
                        """SELECT position_id, slot, transaction_index,
                                  instruction_index, inner_instruction_index,
                                  event_index, payload_sha256
                           FROM position_events
                           WHERE provider_id=? AND provider_version=? AND event_id=?""",
                        (item["provider_id"], item["provider_version"], item["event_id"]),
                    ).fetchone()
                    if existing is not None:
                        existing_order = tuple(existing[field] for field in _ORDER_FIELDS)
                        if (existing["position_id"] != item["position_id"]
                                or existing_order != item["order"]
                                or existing["payload_sha256"] != item["digest"]):
                            raise ValueError("event_identity_payload_conflict")
                        idempotent += 1
                        continue

                    connection.execute(
                        """INSERT INTO position_events (
                            provider_id, provider_version, event_id, position_id,
                            slot, transaction_index, instruction_index,
                            inner_instruction_index, event_index, payload_json,
                            payload_sha256, accepted_at_ms
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            item["provider_id"], item["provider_version"],
                            item["event_id"], item["position_id"],
                            *item["order"], item["payload"], item["digest"],
                            item["accepted_at_ms"],
                        ),
                    )
                    inserted += 1
                connection.execute("COMMIT")
            except sqlite3.IntegrityError:
                connection.execute("ROLLBACK")
                return {"status": "abstain", "reason": "event_execution_coordinate_conflict"}
            except (ValueError, OverflowError, sqlite3.Error) as error:
                connection.execute("ROLLBACK")
                reason = str(error) if isinstance(error, ValueError) else "journal_write_failed"
                return {"status": "abstain", "reason": reason}

        return {
            "status": "pass",
            "reason": "event_batch_durably_appended",
            "inserted_count": inserted,
            "idempotent_count": idempotent,
            "event_count": len(prepared),
        }

    def reconcile(self, *, expected_position, expected_event_identities=None):
        """Reconcile only when caller's finalized event manifest matches storage.

        expected_event_identities is a list of exact
        {provider_id, provider_version, event_id} objects from an independently
        obtained complete finalized position-event manifest. This method checks
        set equality; it cannot authenticate the manifest or prove provider
        completeness. Without an authoritative manifest, recovery abstains.
        """
        if not isinstance(expected_position, dict):
            return {"status": "abstain", "reason": "expected_position_invalid"}
        position_id = expected_position.get("position_id")
        if not isinstance(position_id, str) or not position_id.strip():
            return {"status": "abstain", "reason": "position_id_invalid"}

        if not isinstance(expected_event_identities, list) or not expected_event_identities:
            return {"status": "abstain", "reason": "complete_event_manifest_required"}
        expected_keys = []
        for item in expected_event_identities:
            if (not isinstance(item, dict)
                    or set(item) != {"provider_id", "provider_version", "event_id"}
                    or any(not isinstance(item[key], str) or not item[key].strip()
                           for key in ("provider_id", "provider_version", "event_id"))):
                return {"status": "abstain", "reason": "event_manifest_entry_invalid"}
            expected_keys.append((item["provider_id"], item["provider_version"], item["event_id"]))
        if len(set(expected_keys)) != len(expected_keys):
            return {"status": "abstain", "reason": "event_manifest_duplicate_identity"}

        with self._lock:
            try:
                rows = self._connection.execute(
                    """SELECT provider_id, provider_version, event_id,
                              payload_json, payload_sha256, accepted_at_ms
                       FROM position_events WHERE position_id=?
                       ORDER BY slot, transaction_index, instruction_index,
                                inner_instruction_index, event_index""",
                    (position_id,),
                ).fetchall()
            except sqlite3.Error:
                return {"status": "abstain", "reason": "journal_read_failed"}

        if not rows:
            return {"status": "abstain", "reason": "events_missing"}
        stored_keys = [
            (row["provider_id"], row["provider_version"], row["event_id"])
            for row in rows
        ]
        if set(stored_keys) != set(expected_keys) or len(stored_keys) != len(expected_keys):
            return {
                "status": "abstain",
                "reason": "event_manifest_storage_mismatch",
                "expected_event_count": len(expected_keys),
                "stored_event_count": len(stored_keys),
            }

        normalized = []
        for index, row in enumerate(rows):
            payload = row["payload_json"]
            if _sha256(payload) != row["payload_sha256"]:
                return {
                    "status": "abstain",
                    "reason": "journal_payload_integrity_failure",
                    "event_index": index,
                }
            try:
                evidence = json.loads(payload)
            except (TypeError, ValueError):
                return {
                    "status": "abstain",
                    "reason": "journal_payload_decode_failure",
                    "event_index": index,
                }
            validation = validate_position_accounting_event(
                evidence, expected_position, now_ms=row["accepted_at_ms"],
            )
            if validation.get("status") != "pass":
                return {
                    "status": "abstain",
                    "reason": "journal_event_revalidation_failed",
                    "event_index": index,
                    "event_reason": validation.get("reason", "accounting_event_invalid"),
                }
            normalized.append(validation)

        result = reconcile_position_event_stream(
            normalized, position_id=position_id,
        )
        if result.get("status") == "pass":
            result["durable_event_count"] = len(rows)
            result["recovered_from_journal"] = True
        return result

    def integrity_check(self):
        """Expose SQLite's read-only integrity check for diagnostics."""
        with self._lock:
            try:
                rows = self._connection.execute("PRAGMA integrity_check").fetchall()
            except sqlite3.Error:
                return {"status": "abstain", "reason": "journal_integrity_check_failed"}
        values = [row[0] for row in rows]
        if values == ["ok"]:
            return {"status": "pass", "reason": "journal_integrity_ok"}
        return {"status": "abstain", "reason": "journal_integrity_failure",
                "details": values}
