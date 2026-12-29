import hashlib
import json
import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from analysis import dynamic_strategy_position_event_evidence as evidence_contract
from analysis.dynamic_strategy_durable_position_event_journal import (
    DurablePositionEventJournal,
)


class DurablePositionEventJournalTests(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(prefix="position-journal-", suffix=".sqlite")
        os.close(handle)
        self.expected = {
            "position_id": "position-a",
            "mint": "mint-a",
            "quote_mint": "So111",
            "token_owner": "11111111111111111111111111111111",
            "token_program_id": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
            "route_program_ids": ["Router111", "Pool111"],
        }
        self.approval = {
            ("accounting-fixture", "1"): {
                "validation_id": "validation-a",
                "validation_report_sha256": "a" * 64,
            }
        }

    def tearDown(self):
        for suffix in ("", "-wal", "-shm"):
            try:
                os.remove(self.path + suffix)
            except FileNotFoundError:
                pass


    @staticmethod
    def manifest(*events):
        return [
            {
                "provider_id": event["provider_id"],
                "provider_version": event["provider_version"],
                "event_id": event["event_id"],
            }
            for event in events
        ]

    def approved(self):
        return patch.dict(
            evidence_contract.APPROVED_POSITION_EVENT_PROVIDERS,
            self.approval,
        )

    def event(self, event_id, event_type, *, slot, token=100, quote=50):
        return {
            "schema_version": "pumpfun-position-accounting-event-v1",
            "event_type": event_type,
            "status": "confirmed",
            "commitment": "finalized",
            "provider_id": "accounting-fixture",
            "provider_version": "1",
            "validation_id": "validation-a",
            "validation_report_sha256": "a" * 64,
            "event_id": event_id,
            "signature": "signature-" + event_id,
            "position_id": "position-a",
            "mint": "mint-a",
            "quote_mint": "So111",
            "token_owner": "11111111111111111111111111111111",
            "token_program_id": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
            "route_program_ids": ["Router111", "Pool111"],
            "slot": slot,
            "transaction_index": 0,
            "instruction_index": 0,
            "inner_instruction_index": 0,
            "event_index": 0,
            "observed_at_ms": 99,
            "expires_at_ms": 500,
            "token_amount_raw": token,
            "quote_amount_raw": quote,
        }

    def test_reopens_and_recovers_partial_position_after_restart(self):
        events = [
            self.event("fill-a", "fill", slot=10, token=1000, quote=500),
            self.event("close-a", "close", slot=11, token=250, quote=120),
        ]
        with self.approved():
            journal = DurablePositionEventJournal(self.path)
            appended = journal.append_batch(
                events, expected_position=self.expected, accepted_at_ms=100,
            )
            self.assertEqual(appended["inserted_count"], 2)
            journal.close()

            recovered = DurablePositionEventJournal(self.path)
            result = recovered.reconcile(expected_position=self.expected, expected_event_identities=self.manifest(*events))
            self.assertEqual(result["status"], "pass")
            self.assertEqual(result["remaining_token_amount_raw"], 750)
            self.assertEqual(result["position_status"], "open")
            self.assertTrue(result["recovered_from_journal"])
            self.assertEqual(recovered.integrity_check()["status"], "pass")
            recovered.close()

    def test_exact_retry_is_idempotent(self):
        event = self.event("fill-a", "fill", slot=10)
        with self.approved(), DurablePositionEventJournal(self.path) as journal:
            first = journal.append_batch(
                [event], expected_position=self.expected, accepted_at_ms=100,
            )
            retry = journal.append_batch(
                [event], expected_position=self.expected, accepted_at_ms=100,
            )
        self.assertEqual(first["inserted_count"], 1)
        self.assertEqual(retry["inserted_count"], 0)
        self.assertEqual(retry["idempotent_count"], 1)

    def test_independent_journal_instances_serialize_duplicate_concurrent_appends(self):
        event = self.event("fill-race", "fill", slot=10)
        with self.approved():
            first = DurablePositionEventJournal(self.path)
            second = DurablePositionEventJournal(self.path)
            try:
                with ThreadPoolExecutor(max_workers=2) as pool:
                    results = list(pool.map(
                        lambda journal: journal.append_batch(
                            [event], expected_position=self.expected,
                            accepted_at_ms=100,
                        ),
                        [first, second],
                    ))
                self.assertTrue(all(result["status"] == "pass" for result in results))
                self.assertEqual(
                    sorted(result["inserted_count"] for result in results), [0, 1]
                )
                self.assertEqual(
                    sorted(result["idempotent_count"] for result in results), [0, 1]
                )
                recovered = first.reconcile(expected_position=self.expected, expected_event_identities=self.manifest(event))
                self.assertEqual(recovered["durable_event_count"], 1)
            finally:
                first.close()
                second.close()

    def test_same_event_identity_with_changed_payload_aborts(self):
        first = self.event("fill-a", "fill", slot=10, token=100)
        changed = self.event("fill-a", "fill", slot=10, token=101)
        with self.approved(), DurablePositionEventJournal(self.path) as journal:
            journal.append_batch(
                [first], expected_position=self.expected, accepted_at_ms=100,
            )
            result = journal.append_batch(
                [changed], expected_position=self.expected, accepted_at_ms=100,
            )
            recovered = journal.reconcile(expected_position=self.expected, expected_event_identities=self.manifest(first))
        self.assertEqual(result["reason"], "event_identity_payload_conflict")
        self.assertEqual(recovered["filled_token_amount_raw"], 100)

    def test_coordinate_conflict_rolls_back_whole_batch(self):
        first = self.event("fill-a", "fill", slot=10)
        conflicting = self.event("fill-b", "fill", slot=10)
        with self.approved(), DurablePositionEventJournal(self.path) as journal:
            result = journal.append_batch(
                [first, conflicting], expected_position=self.expected,
                accepted_at_ms=100,
            )
            recovered = journal.reconcile(expected_position=self.expected, expected_event_identities=self.manifest(first, conflicting))
        self.assertEqual(result["reason"], "event_execution_coordinate_conflict")
        self.assertEqual(recovered["reason"], "events_missing")

    def test_invalid_event_prevents_any_batch_write(self):
        first = self.event("fill-a", "fill", slot=10)
        second = self.event("close-a", "close", slot=11, token=10)
        second["commitment"] = "confirmed"
        with self.approved(), DurablePositionEventJournal(self.path) as journal:
            result = journal.append_batch(
                [first, second], expected_position=self.expected,
                accepted_at_ms=100,
            )
            recovered = journal.reconcile(expected_position=self.expected, expected_event_identities=self.manifest(first, second))
        self.assertEqual(result["reason"], "accounting_event_validation_failed")
        self.assertEqual(recovered["reason"], "events_missing")

    def test_tampered_payload_fails_integrity_verification(self):
        event = self.event("fill-a", "fill", slot=10)
        with self.approved(), DurablePositionEventJournal(self.path) as journal:
            journal.append_batch(
                [event], expected_position=self.expected, accepted_at_ms=100,
            )
            journal._connection.execute(
                "UPDATE position_events SET payload_json=? WHERE event_id=?",
                (json.dumps({"tampered": True}), "fill-a"),
            )
            result = journal.reconcile(expected_position=self.expected, expected_event_identities=self.manifest(event))
        self.assertEqual(result["reason"], "journal_payload_integrity_failure")


    def test_unsigned_u64_execution_coordinates_round_trip(self):
        event = self.event("fill-u64", "fill", slot=(1 << 64) - 1)
        event["transaction_index"] = (1 << 64) - 1
        event["instruction_index"] = (1 << 64) - 2
        event["inner_instruction_index"] = (1 << 64) - 3
        event["event_index"] = (1 << 64) - 4
        with self.approved(), DurablePositionEventJournal(self.path) as journal:
            appended = journal.append_batch(
                [event], expected_position=self.expected, accepted_at_ms=100,
            )
            recovered = journal.reconcile(expected_position=self.expected, expected_event_identities=self.manifest(event))
        self.assertEqual(appended["status"], "pass")
        self.assertEqual(recovered["status"], "pass")
        self.assertEqual(recovered["last_execution_order"], [
            (1 << 64) - 1, (1 << 64) - 1, (1 << 64) - 2,
            (1 << 64) - 3, (1 << 64) - 4,
        ])

    def test_incomplete_manifest_abstains_instead_of_reconstructing_partial_state(self):
        fill = self.event("fill-a", "fill", slot=10, token=1000, quote=500)
        close = self.event("close-a", "close", slot=11, token=250, quote=120)
        with self.approved(), DurablePositionEventJournal(self.path) as journal:
            journal.append_batch(
                [fill], expected_position=self.expected, accepted_at_ms=100,
            )
            result = journal.reconcile(
                expected_position=self.expected,
                expected_event_identities=self.manifest(fill, close),
            )
        self.assertEqual(result["status"], "abstain")
        self.assertEqual(result["reason"], "event_manifest_storage_mismatch")

    def test_missing_manifest_abstains(self):
        fill = self.event("fill-a", "fill", slot=10)
        with self.approved(), DurablePositionEventJournal(self.path) as journal:
            journal.append_batch(
                [fill], expected_position=self.expected, accepted_at_ms=100,
            )
            result = journal.reconcile(expected_position=self.expected)
        self.assertEqual(result["reason"], "complete_event_manifest_required")

    def test_migrates_legacy_signed_integer_coordinate_schema(self):
        event = self.event("legacy-fill", "fill", slot=123)
        payload = json.dumps(
            event, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False,
        )
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        connection = sqlite3.connect(self.path)
        connection.execute("""
            CREATE TABLE position_events (
                provider_id TEXT NOT NULL,
                provider_version TEXT NOT NULL,
                event_id TEXT NOT NULL,
                position_id TEXT NOT NULL,
                slot INTEGER NOT NULL,
                transaction_index INTEGER NOT NULL,
                instruction_index INTEGER NOT NULL,
                inner_instruction_index INTEGER NOT NULL,
                event_index INTEGER NOT NULL,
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
        connection.execute(
            """INSERT INTO position_events VALUES
               (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                event["provider_id"], event["provider_version"], event["event_id"],
                event["position_id"], event["slot"], event["transaction_index"],
                event["instruction_index"], event["inner_instruction_index"],
                event["event_index"], payload, digest, 100,
            ),
        )
        connection.commit()
        connection.close()

        with self.approved(), DurablePositionEventJournal(self.path) as journal:
            result = journal.reconcile(
                expected_position=self.expected,
                expected_event_identities=self.manifest(event),
            )
            columns = {
                row["name"]: row["type"].upper()
                for row in journal._connection.execute("PRAGMA table_info(position_events)")
            }
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["filled_token_amount_raw"], 100)
        self.assertEqual(columns["slot"], "TEXT")

    def test_provider_revocation_aborts_recovery(self):
        event = self.event("fill-a", "fill", slot=10)
        with self.approved():
            with DurablePositionEventJournal(self.path) as journal:
                journal.append_batch(
                    [event], expected_position=self.expected, accepted_at_ms=100,
                )
        with patch.dict(evidence_contract.APPROVED_POSITION_EVENT_PROVIDERS, {}, clear=True):
            with DurablePositionEventJournal(self.path) as journal:
                result = journal.reconcile(expected_position=self.expected, expected_event_identities=self.manifest(event))
        self.assertEqual(result["reason"], "journal_event_revalidation_failed")
        self.assertEqual(result["event_reason"], "accounting_event_provider_not_approved")


if __name__ == "__main__":
    unittest.main()
