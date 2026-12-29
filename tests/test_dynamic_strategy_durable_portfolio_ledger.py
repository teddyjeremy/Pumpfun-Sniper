"""Tests for durable portfolio ledger schema and conservative recovery."""
# This suite runs independently of archived market-data replay workflows.
import sqlite3
import hashlib
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from analysis import dynamic_strategy_position_event_evidence as evidence_contract
from analysis import dynamic_strategy_balance_proof_evidence as balance_contract
from analysis import dynamic_strategy_position_manifest_evidence as manifest_contract
from pathlib import Path

from analysis.dynamic_strategy_durable_portfolio_ledger import (
    DurablePortfolioLedger, LedgerSchemaError, _u64_text, U64_MAX,
)


class DurablePortfolioLedgerTests(unittest.TestCase):
    def make_ledger(self, path, **overrides):
        values = dict(
            database_path=path, portfolio_id="paper-main",
            max_open_positions=3, max_total_stake_lamports=10_000_000,
            max_position_stake_lamports=5_000_000, created_at_ms=100,
        )
        values.update(overrides)
        return DurablePortfolioLedger(**values)

    def test_fresh_database_bootstraps_and_recovers_without_open_positions(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "ledger.sqlite")
            ledger = self.make_ledger(path)
            self.assertEqual(ledger.integrity_check()["status"], "pass")
            result = ledger.recover()
            self.assertEqual(result["status"], "pass")
            self.assertEqual(result["allocated_stake_lamports"], 0)
            self.assertFalse(result["capacity_released"])
            ledger.close()

    def test_restart_preserves_portfolio_version_and_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "ledger.sqlite")
            first = self.make_ledger(path)
            first._connection.execute(
                "UPDATE portfolio_state SET portfolio_version=7 WHERE portfolio_id='paper-main'"
            )
            first.close()
            second = self.make_ledger(path)
            self.assertEqual(second.recover()["portfolio_version"], 7)
            second.close()

    def test_open_position_recovery_abstains_and_never_releases_capacity(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "ledger.sqlite")
            ledger = self.make_ledger(path)
            c = ledger._connection
            c.execute("BEGIN IMMEDIATE")
            c.execute(
                """INSERT INTO reservations VALUES
                   ('r1','paper-main','q1','mint1','sol','["route"]','1000',
                    100,200,0,'committed','{}','digest')"""
            )
            c.execute(
                """INSERT INTO positions
                   (position_id,portfolio_id,reservation_id,mint,quote_mint,
                    route_program_ids_json,stake_lamports,opened_at_ms,status,
                    remaining_token_amount_raw,last_manifest_sha256,last_reconciliation_id,
                    token_owner,token_program_id)
                   VALUES ('p1','paper-main','r1','mint1','sol','["route"]','1000',
                           150,'open',NULL,NULL,NULL,NULL,NULL)"""
            )
            c.commit()
            result = ledger.recover()
            self.assertEqual(result["status"], "abstain")
            self.assertEqual(result["open_position_count"], 1)
            self.assertFalse(result["capacity_released"])
            self.assertEqual(
                result["position_abstentions"][0]["reason"],
                "token_owner_or_program_context_missing",
            )
            ledger.close()

    def test_unknown_schema_fails_closed_without_overwriting_existing_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "legacy.sqlite")
            c = sqlite3.connect(path)
            c.execute("CREATE TABLE user_data (payload TEXT)")
            c.execute("INSERT INTO user_data VALUES ('preserve-me')")
            c.commit()
            c.close()
            with self.assertRaises(LedgerSchemaError):
                self.make_ledger(path)
            c = sqlite3.connect(path)
            self.assertEqual(c.execute("SELECT payload FROM user_data").fetchone()[0],
                             "preserve-me")
            c.close()

    def test_unsupported_schema_version_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "ledger.sqlite")
            ledger = self.make_ledger(path)
            ledger._connection.execute(
                "UPDATE ledger_meta SET schema_version=999 WHERE singleton=1"
            )
            ledger.close()
            with self.assertRaises(LedgerSchemaError):
                self.make_ledger(path)

    def test_configuration_mismatch_does_not_reconfigure_existing_portfolio(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "ledger.sqlite")
            ledger = self.make_ledger(path)
            ledger.close()
            with self.assertRaises(LedgerSchemaError):
                self.make_ledger(path, max_open_positions=4)
            c = sqlite3.connect(path)
            self.assertEqual(c.execute(
                "SELECT max_open_positions FROM portfolio_state"
            ).fetchone()[0], 3)
            c.close()


    def test_incomplete_existing_schema_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "partial.sqlite")
            c = sqlite3.connect(path)
            c.execute("CREATE TABLE ledger_meta (singleton INTEGER PRIMARY KEY, schema_version INTEGER)")
            c.execute("INSERT INTO ledger_meta VALUES (1,1)")
            c.commit()
            c.close()
            with self.assertRaises(LedgerSchemaError):
                self.make_ledger(path)

    def test_corrupt_persisted_risk_amount_abstains_on_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "ledger.sqlite")
            ledger = self.make_ledger(path)
            c = ledger._connection
            c.execute("BEGIN IMMEDIATE")
            c.execute(
                """INSERT INTO reservations VALUES
                   ('r1','paper-main','q1','mint1','sol','["route"]','01',
                    100,200,0,'reserved','{}','digest')"""
            )
            c.commit()
            result = ledger.recover()
            self.assertEqual(result["status"], "abstain")
            self.assertEqual(result["reason"], "persisted_risk_amount_invalid")
            ledger.close()

    def test_u64_execution_coordinate_encoding_is_exact_and_orderable(self):
        values = [0, 1, (1 << 63) - 1, 1 << 63, U64_MAX]
        encoded = [_u64_text(value) for value in values]
        self.assertEqual(encoded, sorted(encoded))
        self.assertEqual(len(encoded[-1]), 20)
        with self.assertRaises(ValueError):
            _u64_text(True)
        with self.assertRaises(ValueError):
            _u64_text(U64_MAX + 1)

    def test_bool_and_float_limits_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "ledger.sqlite")
            with self.assertRaises(ValueError):
                self.make_ledger(path, max_total_stake_lamports=True)
            with self.assertRaises(ValueError):
                self.make_ledger(path, max_position_stake_lamports=1.5)


    def reserve_args(self, **overrides):
        values = dict(
            request_id="request-1", mint="mint-1", quote_mint="So111",
            route_program_ids=["program-a", "program-b"], stake_lamports=1000,
            now_ms=1000, expires_at_ms=2000, expected_version=0,
        )
        values.update(overrides)
        return values

    def test_reserve_persists_and_increments_version_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "ledger.sqlite")
            ledger = self.make_ledger(path)
            result = ledger.reserve(**self.reserve_args())
            self.assertEqual(result["status"], "pass")
            self.assertFalse(result["idempotent"])
            self.assertEqual(result["portfolio_version"], 1)
            recovered = ledger.recover()
            self.assertEqual(recovered["reserved_count"], 1)
            self.assertEqual(recovered["allocated_stake_lamports"], 1000)
            ledger.close()
            reopened = self.make_ledger(path)
            self.assertEqual(reopened.recover()["portfolio_version"], 1)
            reopened.close()

    def test_exact_reservation_retry_is_idempotent_without_version_increment(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            first = ledger.reserve(**self.reserve_args())
            second = ledger.reserve(**self.reserve_args())
            self.assertEqual(first["reservation_id"], second["reservation_id"])
            self.assertTrue(second["idempotent"])
            self.assertEqual(second["portfolio_version"], 1)
            self.assertEqual(ledger.recover()["reserved_count"], 1)
            ledger.close()

    def test_changed_payload_reusing_request_id_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            ledger.reserve(**self.reserve_args())
            with self.assertRaisesRegex(Exception, "idempotency_payload_conflict"):
                ledger.reserve(**self.reserve_args(stake_lamports=1001))
            self.assertEqual(ledger.recover()["portfolio_version"], 1)
            self.assertEqual(ledger.recover()["reserved_count"], 1)
            ledger.close()

    def test_stale_version_does_not_mutate(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            ledger.reserve(**self.reserve_args())
            with self.assertRaisesRegex(Exception, "portfolio_version_conflict"):
                ledger.reserve(**self.reserve_args(
                    request_id="request-2", mint="mint-2", expected_version=0))
            self.assertEqual(ledger.recover()["portfolio_version"], 1)
            self.assertEqual(ledger.recover()["reserved_count"], 1)
            ledger.close()

    def test_position_and_portfolio_capacity_are_enforced_from_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = self.make_ledger(
                str(Path(tmp) / "ledger.sqlite"), max_open_positions=1,
                max_total_stake_lamports=1500, max_position_stake_lamports=1500)
            ledger.reserve(**self.reserve_args(stake_lamports=1000))
            with self.assertRaisesRegex(Exception, "open_position_limit_exceeded"):
                ledger.reserve(**self.reserve_args(
                    request_id="request-2", mint="mint-2", stake_lamports=100,
                    expected_version=1))
            self.assertEqual(ledger.recover()["reserved_count"], 1)
            ledger.close()

    def test_duplicate_mint_is_rejected_across_active_reservations(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            ledger.reserve(**self.reserve_args())
            with self.assertRaisesRegex(Exception, "mint_already_allocated"):
                ledger.reserve(**self.reserve_args(
                    request_id="request-2", expected_version=1))
            self.assertEqual(ledger.recover()["reserved_count"], 1)
            ledger.close()

    def test_expired_reservation_is_replaced_atomically(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            ledger.reserve(**self.reserve_args())
            result = ledger.reserve(**self.reserve_args(
                request_id="request-2", mint="mint-2", now_ms=2000,
                expires_at_ms=3000, expected_version=1))
            self.assertEqual(result["portfolio_version"], 2)
            statuses = [r[0] for r in ledger._connection.execute(
                "SELECT status FROM reservations ORDER BY request_id")]
            self.assertEqual(statuses, ["expired", "reserved"])
            self.assertEqual(ledger.recover()["reserved_count"], 1)
            ledger.close()

    def test_crash_after_reservation_insert_rolls_back_all_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            def crash(stage):
                if stage == "after_reservation_insert":
                    raise RuntimeError("injected_crash")
            with self.assertRaisesRegex(RuntimeError, "injected_crash"):
                ledger.reserve(**self.reserve_args(), _fault_injector=crash)
            self.assertEqual(ledger.recover()["portfolio_version"], 0)
            self.assertEqual(ledger.recover()["reserved_count"], 0)
            ledger.close()

    def test_two_independent_connections_cannot_overallocate(self):
        import threading
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "ledger.sqlite")
            first = self.make_ledger(path, max_open_positions=1)
            second = self.make_ledger(path, max_open_positions=1)
            barrier = threading.Barrier(2)
            outcomes = []
            def attempt(ledger, request_id, mint):
                barrier.wait()
                try:
                    outcomes.append(("pass", ledger.reserve(**self.reserve_args(
                        request_id=request_id, mint=mint))))
                except Exception as exc:
                    outcomes.append(("reject", str(exc)))
            a = threading.Thread(target=attempt, args=(first, "r-a", "mint-a"))
            b = threading.Thread(target=attempt, args=(second, "r-b", "mint-b"))
            a.start(); b.start(); a.join(); b.join()
            self.assertEqual(sum(1 for status, _ in outcomes if status == "pass"), 1)
            self.assertEqual(first.recover()["reserved_count"], 1)
            first.close(); second.close()

    def test_invalid_values_fail_before_opening_transaction(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            for overrides in (
                {"stake_lamports": True}, {"stake_lamports": 1.5},
                {"now_ms": False}, {"route_program_ids": ["x", "x"]},
                {"expires_at_ms": 1000},
            ):
                with self.assertRaises(Exception):
                    ledger.reserve(**self.reserve_args(**overrides))
                self.assertFalse(ledger._connection.in_transaction)
            self.assertEqual(ledger.recover()["portfolio_version"], 0)
            ledger.close()


    def fill_evidence(self, position_id):
        return {
            "schema_version": "pumpfun-position-accounting-event-v1",
            "event_type": "fill", "status": "confirmed", "commitment": "finalized",
            "provider_id": "ledger-test-fixture", "provider_version": "1",
            "validation_id": "validation-fixture",
            "validation_report_sha256": "b" * 64,
            "event_id": "fill-event-1", "signature": "signature-1",
            "position_id": position_id, "mint": "mint-1", "quote_mint": "So111",
            "token_owner": "11111111111111111111111111111111",
            "token_program_id": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
            "route_program_ids": ["program-a", "program-b"],
            "slot": 10, "transaction_index": 0, "instruction_index": 1,
            "inner_instruction_index": 0, "event_index": 0,
            "observed_at_ms": 1000, "expires_at_ms": 3000,
            "token_amount_raw": 5000, "quote_amount_raw": 1000,
            "stake_lamports": 1000,
        }

    def fill_approval(self):
        return patch.dict(
            evidence_contract.APPROVED_POSITION_EVENT_PROVIDERS,
            {("ledger-test-fixture", "1"): {
                "validation_id": "validation-fixture",
                "validation_report_sha256": "b" * 64,
            }},
        )

    def test_first_fill_commit_is_atomic_and_persists_event_claim(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval():
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            reserved = ledger.reserve(**self.reserve_args())
            position_id = hashlib.sha256(
                ("paper-main\\0position\\0" + reserved["reservation_id"]).encode()
            ).hexdigest()
            result = ledger.commit_first_fill(
                reservation_id=reserved["reservation_id"],
                evidence=self.fill_evidence(position_id),
                now_ms=1100, expected_version=1,
            )
            self.assertEqual(result["status"], "pass")
            self.assertEqual(result["portfolio_version"], 2)
            self.assertEqual(ledger.recover()["open_position_count"], 1)
            self.assertEqual(ledger.recover()["event_count"], 1)
            self.assertEqual(ledger.recover()["event_claim_count"], 1)
            self.assertEqual(ledger._connection.execute(
                "SELECT status FROM reservations WHERE reservation_id=?",
                (reserved["reservation_id"],)
            ).fetchone()[0], "committed")
            ledger.close()

    def test_first_fill_exact_retry_does_not_increment_version(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval():
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            reserved = ledger.reserve(**self.reserve_args())
            position_id = hashlib.sha256(
                ("paper-main\\0position\\0" + reserved["reservation_id"]).encode()
            ).hexdigest()
            evidence = self.fill_evidence(position_id)
            first = ledger.commit_first_fill(
                reservation_id=reserved["reservation_id"], evidence=evidence,
                now_ms=1100, expected_version=1)
            retry = ledger.commit_first_fill(
                reservation_id=reserved["reservation_id"], evidence=evidence,
                now_ms=1100, expected_version=1)
            self.assertFalse(first["idempotent"])
            self.assertTrue(retry["idempotent"])
            self.assertEqual(ledger.recover()["portfolio_version"], 2)
            self.assertEqual(ledger.recover()["event_count"], 1)
            ledger.close()

    def test_unapproved_fill_provider_cannot_create_position(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            reserved = ledger.reserve(**self.reserve_args())
            position_id = hashlib.sha256(
                ("paper-main\\0position\\0" + reserved["reservation_id"]).encode()
            ).hexdigest()
            with self.assertRaisesRegex(Exception, "provider_not_approved"):
                ledger.commit_first_fill(
                    reservation_id=reserved["reservation_id"],
                    evidence=self.fill_evidence(position_id),
                    now_ms=1100, expected_version=1)
            self.assertEqual(ledger.recover()["reserved_count"], 1)
            self.assertEqual(ledger.recover()["open_position_count"], 0)
            ledger.close()

    def test_first_fill_crash_rolls_back_every_lifecycle_write(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval():
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            reserved = ledger.reserve(**self.reserve_args())
            position_id = hashlib.sha256(
                ("paper-main\\0position\\0" + reserved["reservation_id"]).encode()
            ).hexdigest()
            def crash(stage):
                if stage == "after_event_claim":
                    raise RuntimeError("injected_fill_crash")
            with self.assertRaisesRegex(RuntimeError, "injected_fill_crash"):
                ledger.commit_first_fill(
                    reservation_id=reserved["reservation_id"],
                    evidence=self.fill_evidence(position_id),
                    now_ms=1100, expected_version=1, _fault_injector=crash)
            recovered = ledger.recover()
            self.assertEqual(recovered["reserved_count"], 1)
            self.assertEqual(recovered["open_position_count"], 0)
            self.assertEqual(recovered["event_count"], 0)
            self.assertEqual(recovered["event_claim_count"], 0)
            self.assertEqual(recovered["portfolio_version"], 1)
            ledger.close()

    def test_first_fill_rejects_stake_mismatch_without_mutation(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval():
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            reserved = ledger.reserve(**self.reserve_args())
            position_id = hashlib.sha256(
                ("paper-main\\0position\\0" + reserved["reservation_id"]).encode()
            ).hexdigest()
            evidence = self.fill_evidence(position_id)
            evidence["stake_lamports"] = 999
            with self.assertRaisesRegex(Exception, "fill_stake_binding_mismatch"):
                ledger.commit_first_fill(
                    reservation_id=reserved["reservation_id"], evidence=evidence,
                    now_ms=1100, expected_version=1)
            self.assertEqual(ledger.recover()["reserved_count"], 1)
            self.assertEqual(ledger.recover()["open_position_count"], 0)
            ledger.close()


    def test_first_fill_rejects_boolean_stake_even_when_integer_value_matches(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval():
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            reserved = ledger.reserve(**self.reserve_args(stake_lamports=1))
            position_id = hashlib.sha256(
                ("paper-main\\0position\\0" + reserved["reservation_id"]).encode()
            ).hexdigest()
            evidence = self.fill_evidence(position_id)
            evidence["stake_lamports"] = True
            with self.assertRaisesRegex(Exception, "fill_stake_binding_mismatch"):
                ledger.commit_first_fill(
                    reservation_id=reserved["reservation_id"], evidence=evidence,
                    now_ms=1100, expected_version=1)
            self.assertEqual(ledger.recover()["reserved_count"], 1)
            self.assertEqual(ledger.recover()["open_position_count"], 0)
            ledger.close()


    def accounting_event(self, position_id, *, event_id, event_type="fill",
                         slot=11, token_amount_raw=2000, quote_amount_raw=500):
        evidence = self.fill_evidence(position_id)
        evidence.update({
            "event_id": event_id, "signature": "signature-" + event_id,
            "event_type": event_type, "slot": slot,
            "token_amount_raw": token_amount_raw,
            "quote_amount_raw": quote_amount_raw,
        })
        return evidence

    def prepare_open_position(self, ledger):
        import hashlib
        reserved = ledger.reserve(**self.reserve_args())
        position_id = hashlib.sha256(
            ("paper-main\\0position\\0" + reserved["reservation_id"]).encode()
        ).hexdigest()
        ledger.commit_first_fill(
            reservation_id=reserved["reservation_id"],
            evidence=self.fill_evidence(position_id),
            now_ms=1100, expected_version=1,
        )
        return position_id

    def test_partial_fill_and_close_reconstruct_exposure_atomically(self):
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval():
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id = self.prepare_open_position(ledger)
            fill = self.accounting_event(position_id, event_id="fill-2", slot=11)
            added = ledger.append_position_event(
                position_id=position_id, evidence=fill, now_ms=1200,
                expected_version=2)
            self.assertEqual(added["remaining_token_amount_raw"], 7000)
            close = self.accounting_event(
                position_id, event_id="close-1", event_type="close",
                slot=12, token_amount_raw=3000, quote_amount_raw=900)
            closed_part = ledger.append_position_event(
                position_id=position_id, evidence=close, now_ms=1300,
                expected_version=3)
            self.assertEqual(closed_part["remaining_token_amount_raw"], 4000)
            self.assertEqual(closed_part["position_status"], "open")
            self.assertFalse(closed_part["capacity_released"])
            self.assertEqual(ledger.recover()["event_count"], 3)
            self.assertEqual(ledger.recover()["allocated_stake_lamports"], 1000)
            ledger.close()

    def test_exact_partial_event_retry_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval():
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id = self.prepare_open_position(ledger)
            event = self.accounting_event(position_id, event_id="fill-retry", slot=11)
            first = ledger.append_position_event(
                position_id=position_id, evidence=event, now_ms=1200,
                expected_version=2)
            retry = ledger.append_position_event(
                position_id=position_id, evidence=event, now_ms=1200,
                expected_version=2)
            self.assertFalse(first["idempotent"])
            self.assertTrue(retry["idempotent"])
            self.assertEqual(ledger.recover()["portfolio_version"], 3)
            self.assertEqual(ledger.recover()["event_count"], 2)
            ledger.close()

    def test_partial_close_cannot_oversell_and_rolls_back(self):
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval():
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id = self.prepare_open_position(ledger)
            oversell = self.accounting_event(
                position_id, event_id="oversell", event_type="close",
                slot=11, token_amount_raw=5001, quote_amount_raw=900)
            with self.assertRaisesRegex(Exception, "close_exceeds_confirmed_exposure"):
                ledger.append_position_event(
                    position_id=position_id, evidence=oversell, now_ms=1200,
                    expected_version=2)
            self.assertEqual(ledger.recover()["portfolio_version"], 2)
            self.assertEqual(ledger.recover()["event_count"], 1)
            self.assertEqual(ledger._connection.execute(
                "SELECT remaining_token_amount_raw FROM positions WHERE position_id=?",
                (position_id,),
            ).fetchone()[0], "5000")
            ledger.close()

    def test_zero_reconstructed_exposure_does_not_close_or_release_capacity(self):
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval():
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id = self.prepare_open_position(ledger)
            full_close = self.accounting_event(
                position_id, event_id="full-close", event_type="close",
                slot=11, token_amount_raw=5000, quote_amount_raw=1500)
            result = ledger.append_position_event(
                position_id=position_id, evidence=full_close, now_ms=1200,
                expected_version=2)
            status = ledger._connection.execute(
                "SELECT status FROM positions WHERE position_id=?", (position_id,)
            ).fetchone()[0]
            self.assertEqual(result["remaining_token_amount_raw"], 0)
            self.assertEqual(status, "open")
            self.assertFalse(result["capacity_released"])
            self.assertEqual(ledger.recover()["open_position_count"], 1)
            ledger.close()

    def test_partial_event_crash_rolls_back_event_claim_exposure_and_version(self):
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval():
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id = self.prepare_open_position(ledger)
            event = self.accounting_event(position_id, event_id="crash-fill", slot=11)
            def crash(stage):
                if stage == "after_event_claim":
                    raise RuntimeError("injected_partial_event_crash")
            with self.assertRaisesRegex(RuntimeError, "injected_partial_event_crash"):
                ledger.append_position_event(
                    position_id=position_id, evidence=event, now_ms=1200,
                    expected_version=2, _fault_injector=crash)
            recovered = ledger.recover()
            self.assertEqual(recovered["portfolio_version"], 2)
            self.assertEqual(recovered["event_count"], 1)
            self.assertEqual(recovered["event_claim_count"], 1)
            self.assertEqual(ledger._connection.execute(
                "SELECT remaining_token_amount_raw FROM positions WHERE position_id=?",
                (position_id,),
            ).fetchone()[0], "5000")
            ledger.close()

    def test_changed_payload_reusing_partial_event_identity_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval():
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id = self.prepare_open_position(ledger)
            event = self.accounting_event(position_id, event_id="same-event", slot=11)
            ledger.append_position_event(
                position_id=position_id, evidence=event, now_ms=1200,
                expected_version=2)
            altered = dict(event)
            altered["token_amount_raw"] = 2500
            with self.assertRaisesRegex(Exception, "position_event_identity_conflict"):
                ledger.append_position_event(
                    position_id=position_id, evidence=altered, now_ms=1200,
                    expected_version=3)
            self.assertEqual(ledger.recover()["portfolio_version"], 3)
            self.assertEqual(ledger.recover()["event_count"], 2)
            ledger.close()


    def test_execution_order_not_receipt_order_controls_reconstruction(self):
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval():
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id = self.prepare_open_position(ledger)
            later_fill = self.accounting_event(
                position_id, event_id="later-fill", slot=13,
                token_amount_raw=2000, quote_amount_raw=500)
            ledger.append_position_event(
                position_id=position_id, evidence=later_fill, now_ms=1200,
                expected_version=2)
            earlier_close = self.accounting_event(
                position_id, event_id="earlier-close", event_type="close",
                slot=11, token_amount_raw=3000, quote_amount_raw=900)
            result = ledger.append_position_event(
                position_id=position_id, evidence=earlier_close, now_ms=1300,
                expected_version=3)
            # Chain order is: original fill 5,000; close 3,000; later fill 2,000.
            self.assertEqual(result["remaining_token_amount_raw"], 4000)
            ledger.close()

    def test_two_connections_serialize_competing_position_events(self):
        import threading
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval():
            path = str(Path(tmp) / "ledger.sqlite")
            first = self.make_ledger(path)
            position_id = self.prepare_open_position(first)
            second = self.make_ledger(path)
            barrier = threading.Barrier(2)
            outcomes = []
            def attempt(ledger, event_id, slot):
                barrier.wait()
                event = self.accounting_event(
                    position_id, event_id=event_id, slot=slot)
                try:
                    result = ledger.append_position_event(
                        position_id=position_id, evidence=event, now_ms=1200,
                        expected_version=2)
                    outcomes.append(("pass", result))
                except Exception as exc:
                    outcomes.append(("reject", str(exc)))
            a = threading.Thread(target=attempt, args=(first, "race-a", 11))
            b = threading.Thread(target=attempt, args=(second, "race-b", 12))
            a.start(); b.start(); a.join(); b.join()
            self.assertEqual(sum(1 for status, _ in outcomes if status == "pass"), 1)
            self.assertEqual(first.recover()["portfolio_version"], 3)
            self.assertEqual(first.recover()["event_count"], 2)
            first.close(); second.close()

    def manifest_evidence(self, position_id, event_identities, *, manifest_id="manifest-1", watermark_slot=10):
        return {
            "schema_version": manifest_contract.POSITION_MANIFEST_SCHEMA,
            "status": "complete", "commitment": "finalized",
            "provider_id": "manifest-test-fixture", "provider_version": "1",
            "validation_id": "manifest-validation",
            "validation_report_sha256": "c" * 64,
            "manifest_id": manifest_id, "position_id": position_id,
            "mint": "mint-1", "quote_mint": "So111",
            "route_program_ids": ["program-a", "program-b"],
            "observed_at_ms": 1000, "expires_at_ms": 3000,
            "watermark_slot": watermark_slot,
            "watermark_transaction_index": 0,
            "watermark_instruction_index": 10,
            "watermark_inner_instruction_index": 10,
            "watermark_event_index": 10,
            "event_identities": [dict(provider_id=p, provider_version=v, event_id=e)
                                 for p, v, e in event_identities],
        }

    def manifest_approval(self):
        return patch.dict(
            manifest_contract.APPROVED_POSITION_MANIFEST_PROVIDERS,
            {("manifest-test-fixture", "1"): {
                "validation_id": "manifest-validation",
                "validation_report_sha256": "c" * 64,
            }},
        )

    def test_complete_finalized_manifest_accepts_exact_persisted_identity_set(self):
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval(), self.manifest_approval():
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id = self.prepare_open_position(ledger)
            manifest = self.manifest_evidence(
                position_id, [("ledger-test-fixture", "1", "fill-event-1")])
            result = ledger.accept_position_manifest(
                position_id=position_id, evidence=manifest, now_ms=1200,
                expected_version=2)
            self.assertEqual(result["status"], "pass")
            self.assertEqual(result["portfolio_version"], 3)
            self.assertFalse(result["capacity_released"])
            self.assertEqual(ledger.recover()["open_position_count"], 1)
            ledger.close()

    def test_manifest_provider_must_be_explicitly_approved(self):
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval():
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id = self.prepare_open_position(ledger)
            manifest = self.manifest_evidence(
                position_id, [("ledger-test-fixture", "1", "fill-event-1")])
            with self.assertRaisesRegex(Exception, "manifest_provider_not_approved"):
                ledger.accept_position_manifest(
                    position_id=position_id, evidence=manifest, now_ms=1200,
                    expected_version=2)
            self.assertEqual(ledger.recover()["portfolio_version"], 2)
            ledger.close()

    def test_manifest_missing_or_extra_event_identity_abstains(self):
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval(), self.manifest_approval():
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id = self.prepare_open_position(ledger)
            manifest = self.manifest_evidence(
                position_id, [("ledger-test-fixture", "1", "not-stored")])
            with self.assertRaisesRegex(Exception, "event_identity_set_mismatch"):
                ledger.accept_position_manifest(
                    position_id=position_id, evidence=manifest, now_ms=1200,
                    expected_version=2)
            self.assertEqual(ledger.recover()["portfolio_version"], 2)
            self.assertEqual(ledger._connection.execute(
                "SELECT COUNT(*) FROM position_manifests").fetchone()[0], 0)
            ledger.close()

    def test_manifest_watermark_must_cover_every_stored_execution_coordinate(self):
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval(), self.manifest_approval():
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id = self.prepare_open_position(ledger)
            manifest = self.manifest_evidence(
                position_id, [("ledger-test-fixture", "1", "fill-event-1")],
                watermark_slot=9)
            with self.assertRaisesRegex(Exception, "watermark_before_stored_event"):
                ledger.accept_position_manifest(
                    position_id=position_id, evidence=manifest, now_ms=1200,
                    expected_version=2)
            self.assertEqual(ledger.recover()["portfolio_version"], 2)
            ledger.close()

    def test_manifest_exact_retry_is_idempotent_and_changed_reuse_rejects(self):
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval(), self.manifest_approval():
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id = self.prepare_open_position(ledger)
            manifest = self.manifest_evidence(
                position_id, [("ledger-test-fixture", "1", "fill-event-1")])
            first = ledger.accept_position_manifest(
                position_id=position_id, evidence=manifest, now_ms=1200,
                expected_version=2)
            retry = ledger.accept_position_manifest(
                position_id=position_id, evidence=manifest, now_ms=1200,
                expected_version=2)
            self.assertFalse(first["idempotent"])
            self.assertTrue(retry["idempotent"])
            altered = dict(manifest)
            altered["watermark_slot"] = 11
            with self.assertRaisesRegex(Exception, "manifest_identity_conflict"):
                ledger.accept_position_manifest(
                    position_id=position_id, evidence=altered, now_ms=1200,
                    expected_version=3)
            self.assertEqual(ledger.recover()["portfolio_version"], 3)
            self.assertEqual(ledger._connection.execute(
                "SELECT COUNT(*) FROM position_manifests").fetchone()[0], 1)
            ledger.close()

    def test_manifest_insert_crash_rolls_back_manifest_and_version(self):
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval(), self.manifest_approval():
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id = self.prepare_open_position(ledger)
            manifest = self.manifest_evidence(
                position_id, [("ledger-test-fixture", "1", "fill-event-1")])
            def crash(stage):
                if stage == "after_manifest_insert":
                    raise RuntimeError("injected_manifest_crash")
            with self.assertRaisesRegex(RuntimeError, "injected_manifest_crash"):
                ledger.accept_position_manifest(
                    position_id=position_id, evidence=manifest, now_ms=1200,
                    expected_version=2, _fault_injector=crash)
            self.assertEqual(ledger.recover()["portfolio_version"], 2)
            self.assertEqual(ledger._connection.execute(
                "SELECT COUNT(*) FROM position_manifests").fetchone()[0], 0)
            self.assertEqual(ledger.recover()["open_position_count"], 1)
            ledger.close()



    def prepare_manifested_balance_position(self, ledger):
        import hashlib
        mint = "So11111111111111111111111111111111111111112"
        reserved = ledger.reserve(**self.reserve_args(mint=mint))
        position_id = hashlib.sha256(
            ("paper-main\\0position\\0" + reserved["reservation_id"]).encode()
        ).hexdigest()
        fill = self.fill_evidence(position_id)
        fill["mint"] = mint
        ledger.commit_first_fill(
            reservation_id=reserved["reservation_id"], evidence=fill,
            now_ms=1100, expected_version=1,
        )
        manifest = self.manifest_evidence(
            position_id, [("ledger-test-fixture", "1", "fill-event-1")])
        manifest["mint"] = mint
        ledger.accept_position_manifest(
            position_id=position_id, evidence=manifest, now_ms=1200,
            expected_version=2,
        )
        return position_id, mint, manifest

    def balance_proof_evidence(self, position_id, mint, manifest_id="manifest-1"):
        import hashlib
        owner = "11111111111111111111111111111111"
        token_program = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
        account = {
            "token_account": "11111111111111111111111111111111",
            "mint": mint, "owner": owner, "token_program_id": token_program,
            "state": "initialized", "amount_raw": 5000, "extension_ids": [],
        }
        normalized = [{
            "token_account": account["token_account"], "mint": mint,
            "owner": owner, "token_program_id": token_program,
            "state": "initialized", "amount_raw": 5000, "extension_ids": [],
        }]
        digest = hashlib.sha256(
            balance_contract.canonical_json(normalized).encode()
        ).hexdigest()
        return {
            "schema_version": balance_contract.BALANCE_PROOF_SCHEMA,
            "status": "complete", "commitment": "finalized",
            "provider_id": "balance-test-fixture", "provider_version": "1",
            "validation_id": "balance-validation",
            "validation_report_sha256": "d" * 64,
            "proof_id": "balance-proof-1", "manifest_id": manifest_id,
            "position_id": position_id, "mint": mint, "token_owner": owner,
            "token_program_id": token_program,
            "observed_at_ms": 1000, "expires_at_ms": 3000,
            "observation_slot": 11, "account_count": 1,
            "aggregate_amount_raw": 5000, "enumeration_complete": True,
            "all_pages_complete": True, "next_cursor": None,
            "extensions_review_status": "complete", "unsupported_extensions": [],
            "accounts": [account], "account_set_sha256": digest,
        }

    def balance_approval(self):
        return patch.dict(
            balance_contract.APPROVED_BALANCE_PROOF_PROVIDERS,
            {("balance-test-fixture", "1"): {
                "validation_id": "balance-validation",
                "validation_report_sha256": "d" * 64,
            }},
        )

    def test_balance_proof_is_atomically_accepted_only_after_manifest(self):
        with (tempfile.TemporaryDirectory() as tmp, self.fill_approval(),
              self.manifest_approval(), self.balance_approval()):
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id, mint, _ = self.prepare_manifested_balance_position(ledger)
            proof = self.balance_proof_evidence(position_id, mint)
            result = ledger.accept_balance_proof(
                position_id=position_id, evidence=proof, now_ms=1300,
                expected_version=3,
            )
            self.assertEqual(result["status"], "pass")
            self.assertEqual(result["portfolio_version"], 4)
            self.assertEqual(result["remaining_token_amount_raw"], 5000)
            self.assertEqual(result["position_status"], "open")
            self.assertFalse(result["capacity_released"])
            self.assertEqual(ledger._connection.execute(
                "SELECT COUNT(*) FROM reconciliations").fetchone()[0], 1)
            self.assertEqual(ledger.recover()["open_position_count"], 1)
            self.assertEqual(ledger.recover()["allocated_stake_lamports"], 1000)
            ledger.close()

    def test_balance_proof_requires_an_accepted_manifest(self):
        with (tempfile.TemporaryDirectory() as tmp, self.fill_approval(),
              self.manifest_approval(), self.balance_approval()):
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            mint = "So11111111111111111111111111111111111111112"
            reserved = ledger.reserve(**self.reserve_args(mint=mint))
            import hashlib
            position_id = hashlib.sha256(
                ("paper-main\\0position\\0" + reserved["reservation_id"]).encode()
            ).hexdigest()
            fill = self.fill_evidence(position_id); fill["mint"] = mint
            ledger.commit_first_fill(
                reservation_id=reserved["reservation_id"], evidence=fill,
                now_ms=1100, expected_version=1)
            proof = self.balance_proof_evidence(position_id, mint)
            with self.assertRaisesRegex(Exception, "balance_proof_manifest_not_accepted"):
                ledger.accept_balance_proof(
                    position_id=position_id, evidence=proof, now_ms=1200,
                    expected_version=2)
            self.assertEqual(ledger.recover()["portfolio_version"], 2)
            self.assertEqual(ledger._connection.execute(
                "SELECT COUNT(*) FROM reconciliations").fetchone()[0], 0)
            ledger.close()

    def test_balance_proof_must_match_reconstructed_event_exposure(self):
        with (tempfile.TemporaryDirectory() as tmp, self.fill_approval(),
              self.manifest_approval(), self.balance_approval()):
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id, mint, _ = self.prepare_manifested_balance_position(ledger)
            proof = self.balance_proof_evidence(position_id, mint)
            proof["aggregate_amount_raw"] = 4999
            with self.assertRaisesRegex(Exception, "balance_proof_aggregate_mismatch"):
                ledger.accept_balance_proof(
                    position_id=position_id, evidence=proof, now_ms=1300,
                    expected_version=3)
            self.assertEqual(ledger.recover()["portfolio_version"], 3)
            self.assertEqual(ledger._connection.execute(
                "SELECT COUNT(*) FROM reconciliations").fetchone()[0], 0)
            ledger.close()

    def test_balance_proof_exact_retry_is_idempotent_and_changed_reuse_rejects(self):
        with (tempfile.TemporaryDirectory() as tmp, self.fill_approval(),
              self.manifest_approval(), self.balance_approval()):
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id, mint, _ = self.prepare_manifested_balance_position(ledger)
            proof = self.balance_proof_evidence(position_id, mint)
            first = ledger.accept_balance_proof(
                position_id=position_id, evidence=proof, now_ms=1300,
                expected_version=3)
            retry = ledger.accept_balance_proof(
                position_id=position_id, evidence=proof, now_ms=1300,
                expected_version=3)
            self.assertFalse(first["idempotent"])
            self.assertTrue(retry["idempotent"])
            changed = dict(proof); changed["observation_slot"] = 12
            with self.assertRaisesRegex(Exception, "balance_proof_identity_conflict"):
                ledger.accept_balance_proof(
                    position_id=position_id, evidence=changed, now_ms=1300,
                    expected_version=4)
            self.assertEqual(ledger.recover()["portfolio_version"], 4)
            self.assertEqual(ledger._connection.execute(
                "SELECT COUNT(*) FROM reconciliations").fetchone()[0], 1)
            ledger.close()

    def test_balance_proof_insert_crash_rolls_back_proof_and_version(self):
        with (tempfile.TemporaryDirectory() as tmp, self.fill_approval(),
              self.manifest_approval(), self.balance_approval()):
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id, mint, _ = self.prepare_manifested_balance_position(ledger)
            proof = self.balance_proof_evidence(position_id, mint)
            def crash(stage):
                if stage == "after_balance_proof_insert":
                    raise RuntimeError("injected_balance_proof_crash")
            with self.assertRaisesRegex(RuntimeError, "injected_balance_proof_crash"):
                ledger.accept_balance_proof(
                    position_id=position_id, evidence=proof, now_ms=1300,
                    expected_version=3, _fault_injector=crash)
            self.assertEqual(ledger.recover()["portfolio_version"], 3)
            self.assertEqual(ledger._connection.execute(
                "SELECT COUNT(*) FROM reconciliations").fetchone()[0], 0)
            self.assertEqual(ledger.recover()["open_position_count"], 1)
            ledger.close()


    def test_recovery_revalidates_persisted_balance_proof_after_provider_revocation(self):
        with (tempfile.TemporaryDirectory() as tmp, self.fill_approval(),
              self.manifest_approval(), self.balance_approval()):
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id, mint, _ = self.prepare_manifested_balance_position(ledger)
            proof = self.balance_proof_evidence(position_id, mint)
            ledger.accept_balance_proof(
                position_id=position_id, evidence=proof, now_ms=1300,
                expected_version=3)
            balance_contract.APPROVED_BALANCE_PROOF_PROVIDERS.clear()
            recovered = ledger.recover()
            self.assertEqual(recovered["status"], "abstain")
            self.assertTrue(any(
                item["evidence"] == "balance_proof"
                and "provider_not_approved" in item["reason"]
                for item in recovered["evidence_abstentions"]
            ))
            self.assertEqual(recovered["allocated_stake_lamports"], 1000)
            self.assertFalse(recovered["capacity_released"])
            ledger.close()

    def test_recovery_detects_tampered_persisted_balance_proof(self):
        with (tempfile.TemporaryDirectory() as tmp, self.fill_approval(),
              self.manifest_approval(), self.balance_approval()):
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id, mint, _ = self.prepare_manifested_balance_position(ledger)
            proof = self.balance_proof_evidence(position_id, mint)
            ledger.accept_balance_proof(
                position_id=position_id, evidence=proof, now_ms=1300,
                expected_version=3)
            altered = proof.copy()
            altered["observation_slot"] = 12
            ledger._connection.execute(
                "UPDATE reconciliations SET balance_proof_json=? WHERE reconciliation_id=?",
                (balance_contract.canonical_json(altered), proof["proof_id"]),
            )
            recovered = ledger.recover()
            self.assertEqual(recovered["status"], "abstain")
            self.assertTrue(any(
                item["evidence"] == "balance_proof"
                and item["reason"] == "balance_proof_payload_hash_mismatch"
                for item in recovered["evidence_abstentions"]
            ))
            self.assertEqual(recovered["allocated_stake_lamports"], 1000)
            self.assertFalse(recovered["capacity_released"])
            ledger.close()

    def test_recovery_revalidates_event_provider_approval_after_revocation(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval():
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            reserved = ledger.reserve(**self.reserve_args())
            position_id = hashlib.sha256(
                ("paper-main\\0position\\0" + reserved["reservation_id"]).encode()
            ).hexdigest()
            ledger.commit_first_fill(
                reservation_id=reserved["reservation_id"],
                evidence=self.fill_evidence(position_id),
                now_ms=1100, expected_version=1,
            )
            evidence_contract.APPROVED_POSITION_EVENT_PROVIDERS.clear()
            recovered = ledger.recover()
            self.assertEqual(recovered["status"], "abstain")
            self.assertTrue(any(
                item["evidence"] == "position_event"
                and "provider_not_approved" in item["reason"]
                for item in recovered["evidence_abstentions"]
            ))
            self.assertEqual(recovered["allocated_stake_lamports"], 1000)
            self.assertFalse(recovered["capacity_released"])
            ledger.close()

    def test_recovery_detects_tampered_persisted_event_payload(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval():
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            reserved = ledger.reserve(**self.reserve_args())
            position_id = hashlib.sha256(
                ("paper-main\\0position\\0" + reserved["reservation_id"]).encode()
            ).hexdigest()
            ledger.commit_first_fill(
                reservation_id=reserved["reservation_id"],
                evidence=self.fill_evidence(position_id),
                now_ms=1100, expected_version=1,
            )
            row = ledger._connection.execute(
                "SELECT provider_id,provider_version,event_id,payload_json "
                "FROM position_events"
            ).fetchone()
            altered = row["payload_json"].replace('"quote_amount_raw":1000',
                                                   '"quote_amount_raw":1001')
            ledger._connection.execute(
                """UPDATE position_events SET payload_json=?
                   WHERE provider_id=? AND provider_version=? AND event_id=?""",
                (altered, row["provider_id"], row["provider_version"], row["event_id"]),
            )
            recovered = ledger.recover()
            self.assertEqual(recovered["status"], "abstain")
            self.assertTrue(any(
                item["evidence"] == "position_event"
                and "payload_hash_mismatch" in item["reason"]
                for item in recovered["evidence_abstentions"]
            ))
            self.assertFalse(recovered["capacity_released"])
            ledger.close()


    def test_first_fill_persists_token_owner_and_program_context(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval():
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            reservation = ledger.reserve(**self.reserve_args())
            position_id = hashlib.sha256((
                "paper-main\\0position\\0" + reservation["reservation_id"]
            ).encode()).hexdigest()
            evidence = self.fill_evidence(position_id)
            ledger.commit_first_fill(reservation_id=reservation["reservation_id"],
                                     evidence=evidence, now_ms=1100, expected_version=1)
            row = ledger._connection.execute(
                "SELECT token_owner,token_program_id FROM positions WHERE position_id=?",
                (position_id,),
            ).fetchone()
            self.assertEqual(row["token_owner"], evidence["token_owner"])
            self.assertEqual(row["token_program_id"], evidence["token_program_id"])
            ledger.close()

    def test_v1_schema_migration_preserves_positions_and_fails_closed_for_missing_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "ledger.sqlite")
            ledger = self.make_ledger(path)
            conn = ledger._connection
            conn.execute("INSERT INTO reservations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                         ("r1", "paper-main", "q1", "mint1", "sol", '["route"]',
                          "1000", 100, 200, 0, "committed", "{}", "digest"))
            conn.execute("INSERT INTO positions (position_id,portfolio_id,reservation_id,mint,quote_mint,route_program_ids_json,stake_lamports,opened_at_ms,status,remaining_token_amount_raw,last_manifest_sha256,last_reconciliation_id,token_owner,token_program_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                         ("p1", "paper-main", "r1", "mint1", "sol", '["route"]',
                          "1000", 150, "open", None, None, None,
                          "11111111111111111111111111111111",
                          "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"))
            conn.execute("ALTER TABLE positions DROP COLUMN token_program_id")
            conn.execute("ALTER TABLE positions DROP COLUMN token_owner")
            conn.execute("UPDATE ledger_meta SET schema_version=1")
            conn.commit()
            ledger.close()
            migrated = self.make_ledger(path)
            version = migrated._connection.execute(
                "SELECT schema_version FROM ledger_meta WHERE singleton=1"
            ).fetchone()[0]
            row = migrated._connection.execute(
                "SELECT position_id,token_owner,token_program_id FROM positions WHERE position_id='p1'"
            ).fetchone()
            self.assertEqual(version, 3)
            self.assertEqual(row["position_id"], "p1")
            self.assertIsNone(row["token_owner"])
            self.assertIsNone(row["token_program_id"])
            recovery = migrated.recover()
            self.assertEqual(recovery["status"], "abstain")
            self.assertEqual(recovery["position_abstentions"][0]["reason"],
                             "token_owner_or_program_context_missing")
            migrated.close()

    def test_subsequent_event_cannot_change_token_owner_or_program(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval():
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            reservation = ledger.reserve(**self.reserve_args())
            position_id = hashlib.sha256((
                "paper-main\\0position\\0" + reservation["reservation_id"]
            ).encode()).hexdigest()
            ledger.commit_first_fill(reservation_id=reservation["reservation_id"],
                                     evidence=self.fill_evidence(position_id),
                                     now_ms=1100, expected_version=1)
            changed = self.fill_evidence(position_id)
            changed.update(event_id="changed-owner-event", event_type="close", slot=11,
                           token_owner="TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA")
            with self.assertRaisesRegex(Exception, "position_binding_mismatch"):
                ledger.append_position_event(position_id=position_id, evidence=changed,
                                             now_ms=1200, expected_version=2)
            self.assertEqual(ledger.recover()["portfolio_version"], 2)
            self.assertEqual(ledger.recover()["event_count"], 1)
            ledger.close()

    def test_first_fill_rejects_invalid_owner_and_unsupported_program(self):
        import hashlib
        cases = (("token_owner", "not-a-public-key", "token_owner_invalid"),
                 ("token_program_id", "11111111111111111111111111111111",
                  "token_program_unsupported"))
        for field, value, reason in cases:
            with self.subTest(field=field), tempfile.TemporaryDirectory() as tmp, self.fill_approval():
                ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
                reservation = ledger.reserve(**self.reserve_args())
                position_id = hashlib.sha256((
                    "paper-main\\0position\\0" + reservation["reservation_id"]
                ).encode()).hexdigest()
                evidence = self.fill_evidence(position_id)
                evidence[field] = value
                with self.assertRaisesRegex(Exception, reason):
                    ledger.commit_first_fill(reservation_id=reservation["reservation_id"],
                                             evidence=evidence, now_ms=1100, expected_version=1)
                self.assertEqual(ledger.recover()["portfolio_version"], 1)
                self.assertEqual(ledger.recover()["open_position_count"], 0)
                ledger.close()


    def prepare_zero_balance_position(self, ledger):
        mint = "So11111111111111111111111111111111111111112"
        reserved = ledger.reserve(**self.reserve_args(mint=mint))
        position_id = hashlib.sha256(
            ("paper-main\\0position\\0" + reserved["reservation_id"]).encode()
        ).hexdigest()
        fill = self.fill_evidence(position_id)
        fill["mint"] = mint
        ledger.commit_first_fill(reservation_id=reserved["reservation_id"],
                                 evidence=fill, now_ms=1100, expected_version=1)
        close_event = self.accounting_event(
            position_id, event_id="close-zero", event_type="close",
            slot=11, token_amount_raw=5000, quote_amount_raw=900)
        close_event["mint"] = mint
        ledger.append_position_event(position_id=position_id, evidence=close_event,
                                     now_ms=1200, expected_version=2)
        manifest = self.manifest_evidence(
            position_id,
            [("ledger-test-fixture", "1", "fill-event-1"),
             ("ledger-test-fixture", "1", "close-zero")],
            watermark_slot=11)
        manifest["mint"] = mint
        ledger.accept_position_manifest(position_id=position_id, evidence=manifest,
                                        now_ms=1300, expected_version=3)
        proof = self.balance_proof_evidence(position_id, mint)
        proof.update(proof_id="balance-proof-zero", manifest_id="manifest-1",
                     observed_at_ms=1300, expires_at_ms=2500,
                     observation_slot=12, account_count=0,
                     aggregate_amount_raw=0, accounts=[])
        proof["account_set_sha256"] = hashlib.sha256(
            balance_contract.canonical_json([]).encode()).hexdigest()
        ledger.accept_balance_proof(position_id=position_id, evidence=proof,
                                    now_ms=1400, expected_version=4)
        return position_id, proof

    def test_atomic_zero_balance_closure_releases_capacity_and_recovers(self):
        with (tempfile.TemporaryDirectory() as tmp, self.fill_approval(),
              self.manifest_approval(), self.balance_approval()):
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id, proof = self.prepare_zero_balance_position(ledger)
            result = ledger.close_position_with_balance_proof(
                position_id=position_id, manifest_id="manifest-1",
                reconciliation_id="balance-proof-zero", now_ms=1500,
                expected_version=5)
            self.assertEqual(result["position_status"], "closed")
            self.assertTrue(result["capacity_released"])
            self.assertEqual(result["portfolio_version"], 6)
            self.assertEqual(ledger.recover()["status"], "pass")
            self.assertEqual(ledger.recover()["allocated_stake_lamports"], 0)
            retry = ledger.close_position_with_balance_proof(
                position_id=position_id, manifest_id="manifest-1",
                reconciliation_id="balance-proof-zero", now_ms=1500,
                expected_version=6)
            self.assertTrue(retry["idempotent"])
            ledger.close()

    def test_recovery_accepts_closure_after_superseded_manifest_and_proof(self):
        with (tempfile.TemporaryDirectory() as tmp, self.fill_approval(),
              self.manifest_approval(), self.balance_approval()):
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            mint = "So11111111111111111111111111111111111111112"
            reserved = ledger.reserve(**self.reserve_args(mint=mint))
            position_id = hashlib.sha256(
                ("paper-main\\0position\\0" + reserved["reservation_id"]).encode()
            ).hexdigest()
            fill = self.fill_evidence(position_id)
            fill["mint"] = mint
            ledger.commit_first_fill(reservation_id=reserved["reservation_id"],
                evidence=fill, now_ms=1100, expected_version=1)
            first_manifest = self.manifest_evidence(
                position_id, [("ledger-test-fixture", "1", "fill-event-1")],
                manifest_id="manifest-first", watermark_slot=10)
            first_manifest["mint"] = mint
            ledger.accept_position_manifest(position_id=position_id,
                evidence=first_manifest, now_ms=1150, expected_version=2)
            first_proof = self.balance_proof_evidence(
                position_id, mint, manifest_id="manifest-first")
            first_proof["proof_id"] = "balance-proof-first"
            ledger.accept_balance_proof(position_id=position_id,
                evidence=first_proof, now_ms=1200, expected_version=3)

            close_event = self.accounting_event(
                position_id, event_id="close-zero-later", event_type="close",
                slot=11, token_amount_raw=5000, quote_amount_raw=900)
            close_event["mint"] = mint
            ledger.append_position_event(position_id=position_id,
                evidence=close_event, now_ms=1300, expected_version=4)

            final_manifest = self.manifest_evidence(
                position_id,
                [("ledger-test-fixture", "1", "fill-event-1"),
                 ("ledger-test-fixture", "1", "close-zero-later")],
                manifest_id="manifest-final", watermark_slot=11)
            final_manifest["mint"] = mint
            ledger.accept_position_manifest(position_id=position_id,
                evidence=final_manifest, now_ms=1400, expected_version=5)

            final_proof = self.balance_proof_evidence(
                position_id, mint, manifest_id="manifest-final")
            final_proof.update(proof_id="balance-proof-final",
                observed_at_ms=1400, expires_at_ms=2500, observation_slot=12,
                account_count=0, aggregate_amount_raw=0, accounts=[])
            final_proof["account_set_sha256"] = hashlib.sha256(
                balance_contract.canonical_json([]).encode()).hexdigest()
            ledger.accept_balance_proof(position_id=position_id,
                evidence=final_proof, now_ms=1500, expected_version=6)
            ledger.close_position_with_balance_proof(
                position_id=position_id, manifest_id="manifest-final",
                reconciliation_id="balance-proof-final", now_ms=1600,
                expected_version=7)

            recovered = ledger.recover()
            self.assertEqual(recovered["status"], "pass")
            self.assertEqual(recovered["allocated_stake_lamports"], 0)
            self.assertEqual(recovered["open_position_count"], 0)
            self.assertEqual(recovered["evidence_abstentions"], [])
            ledger.close()

    def test_closed_position_idempotent_retry_revalidates_provider_approval(self):
        with (tempfile.TemporaryDirectory() as tmp, self.fill_approval(),
              self.manifest_approval(), self.balance_approval()):
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id, _ = self.prepare_zero_balance_position(ledger)
            ledger.close_position_with_balance_proof(
                position_id=position_id, manifest_id="manifest-1",
                reconciliation_id="balance-proof-zero", now_ms=1500,
                expected_version=5)
            balance_contract.APPROVED_BALANCE_PROOF_PROVIDERS.pop(
                ("balance-test-fixture", "1"))
            with self.assertRaisesRegex(Exception,
                    "position_closure_recovery_revalidation_failed"):
                ledger.close_position_with_balance_proof(
                    position_id=position_id, manifest_id="manifest-1",
                    reconciliation_id="balance-proof-zero", now_ms=1600,
                    expected_version=6)
            ledger.close()

    def test_recovery_rejects_manifest_expired_before_closure_time(self):
        with (tempfile.TemporaryDirectory() as tmp, self.fill_approval(),
              self.manifest_approval(), self.balance_approval()):
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id, _ = self.prepare_zero_balance_position(ledger)
            ledger.close_position_with_balance_proof(
                position_id=position_id, manifest_id="manifest-1",
                reconciliation_id="balance-proof-zero", now_ms=1500,
                expected_version=5)
            row = ledger._connection.execute(
                "SELECT manifest_json FROM position_manifests WHERE manifest_id=?",
                ("manifest-1",)).fetchone()
            payload = json.loads(row["manifest_json"])
            payload["expires_at_ms"] = 1400
            canonical = manifest_contract.canonical_json(payload)
            digest = hashlib.sha256(canonical.encode()).hexdigest()
            ledger._connection.execute(
                "UPDATE position_manifests SET manifest_json=?,manifest_sha256=? WHERE manifest_id=?",
                (canonical, digest, "manifest-1"))
            recovered = ledger.recover()
            self.assertEqual(recovered["status"], "abstain")
            self.assertTrue(any(
                item["evidence"] == "position_closure"
                and "manifest_invalid_at_closure" in item["reason"]
                for item in recovered["evidence_abstentions"]))
            self.assertEqual(recovered["allocated_stake_lamports"], 1000)
            ledger.close()

    def test_closure_rejects_timestamp_before_proof_acceptance(self):
        with (tempfile.TemporaryDirectory() as tmp, self.fill_approval(),
              self.manifest_approval(), self.balance_approval()):
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id, _ = self.prepare_zero_balance_position(ledger)
            with self.assertRaisesRegex(Exception,
                    "position_closure_evidence_acceptance_time_order_invalid"):
                ledger.close_position_with_balance_proof(
                    position_id=position_id, manifest_id="manifest-1",
                    reconciliation_id="balance-proof-zero", now_ms=1350,
                    expected_version=5)
            self.assertEqual(ledger.recover()["open_position_count"], 1)
            self.assertEqual(ledger.recover()["allocated_stake_lamports"], 1000)
            ledger.close()

    def test_closure_rejects_nonzero_accepted_balance_proof(self):
        with (tempfile.TemporaryDirectory() as tmp, self.fill_approval(),
              self.manifest_approval(), self.balance_approval()):
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id, _, _ = self.prepare_manifested_balance_position(ledger)
            proof = self.balance_proof_evidence(position_id, "So11111111111111111111111111111111111111112")
            ledger.accept_balance_proof(position_id=position_id, evidence=proof,
                                         now_ms=1300, expected_version=3)
            with self.assertRaisesRegex(Exception, "position_closure_requires_exact_zero_balance"):
                ledger.close_position_with_balance_proof(
                    position_id=position_id, manifest_id="manifest-1",
                    reconciliation_id="balance-proof-1", now_ms=1400,
                    expected_version=4)
            self.assertEqual(ledger.recover()["open_position_count"], 1)
            self.assertEqual(ledger.recover()["allocated_stake_lamports"], 1000)
            ledger.close()

    def test_closure_rejects_balance_proof_stale_at_closure_time(self):
        with (tempfile.TemporaryDirectory() as tmp, self.fill_approval(),
              self.manifest_approval(), self.balance_approval()):
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id, _ = self.prepare_zero_balance_position(ledger)
            with self.assertRaisesRegex(Exception, "balance_proof_stale_or_future"):
                ledger.close_position_with_balance_proof(
                    position_id=position_id, manifest_id="manifest-1",
                    reconciliation_id="balance-proof-zero", now_ms=2600,
                    expected_version=5)
            self.assertEqual(ledger.recover()["open_position_count"], 1)
            self.assertEqual(ledger.recover()["allocated_stake_lamports"], 1000)
            ledger.close()

    def test_closed_position_rejects_changed_closure_identity_retry(self):
        with (tempfile.TemporaryDirectory() as tmp, self.fill_approval(),
              self.manifest_approval(), self.balance_approval()):
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id, _ = self.prepare_zero_balance_position(ledger)
            ledger.close_position_with_balance_proof(
                position_id=position_id, manifest_id="manifest-1",
                reconciliation_id="balance-proof-zero", now_ms=1500,
                expected_version=5)
            with self.assertRaisesRegex(Exception, "position_closure_identity_conflict"):
                ledger.close_position_with_balance_proof(
                    position_id=position_id, manifest_id="manifest-1",
                    reconciliation_id="different-proof", now_ms=1500,
                    expected_version=6)
            ledger.close()

    def test_closure_crash_after_status_update_rolls_back_status_and_version(self):
        with (tempfile.TemporaryDirectory() as tmp, self.fill_approval(),
              self.manifest_approval(), self.balance_approval()):
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id, _ = self.prepare_zero_balance_position(ledger)
            def crash(stage):
                if stage == "after_position_status_update":
                    raise RuntimeError("injected_closure_crash")
            with self.assertRaisesRegex(RuntimeError, "injected_closure_crash"):
                ledger.close_position_with_balance_proof(
                    position_id=position_id, manifest_id="manifest-1",
                    reconciliation_id="balance-proof-zero", now_ms=1500,
                    expected_version=5, _fault_injector=crash)
            row = ledger._connection.execute(
                "SELECT status,closed_at_ms FROM positions WHERE position_id=?",
                (position_id,)).fetchone()
            self.assertEqual(row["status"], "open")
            self.assertIsNone(row["closed_at_ms"])
            self.assertEqual(ledger.recover()["portfolio_version"], 5)
            self.assertEqual(ledger.recover()["allocated_stake_lamports"], 1000)
            ledger.close()

    def test_concurrent_exact_closure_is_single_atomic_transition(self):
        with (tempfile.TemporaryDirectory() as tmp, self.fill_approval(),
              self.manifest_approval(), self.balance_approval()):
            path = str(Path(tmp) / "ledger.sqlite")
            first = self.make_ledger(path)
            position_id, _ = self.prepare_zero_balance_position(first)
            second = self.make_ledger(path)
            def close(ledger):
                return ledger.close_position_with_balance_proof(
                    position_id=position_id, manifest_id="manifest-1",
                    reconciliation_id="balance-proof-zero", now_ms=1500,
                    expected_version=5)
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(close, (first, second)))
            self.assertEqual(sorted(item["idempotent"] for item in results),
                             [False, True])
            self.assertEqual(first.recover()["status"], "pass")
            self.assertEqual(first.recover()["allocated_stake_lamports"], 0)
            second.close()
            first.close()

    def test_closure_crash_after_version_update_rolls_back_everything(self):
        with (tempfile.TemporaryDirectory() as tmp, self.fill_approval(),
              self.manifest_approval(), self.balance_approval()):
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id, _ = self.prepare_zero_balance_position(ledger)
            def crash(stage):
                if stage == "after_version_update":
                    raise RuntimeError("injected_version_stage_crash")
            with self.assertRaisesRegex(RuntimeError, "injected_version_stage_crash"):
                ledger.close_position_with_balance_proof(
                    position_id=position_id, manifest_id="manifest-1",
                    reconciliation_id="balance-proof-zero", now_ms=1500,
                    expected_version=5, _fault_injector=crash)
            row = ledger._connection.execute(
                "SELECT status,closed_at_ms FROM positions WHERE position_id=?",
                (position_id,)).fetchone()
            self.assertEqual(row["status"], "open")
            self.assertIsNone(row["closed_at_ms"])
            self.assertEqual(ledger.recover()["portfolio_version"], 5)
            self.assertEqual(ledger.recover()["allocated_stake_lamports"], 1000)
            ledger.close()

    def test_reserve_allows_remaining_capacity_with_valid_open_position(self):
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval():
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            self.prepare_open_position(ledger)
            result = ledger.reserve(**self.reserve_args(
                request_id="request-2", mint="mint-2", expected_version=2))
            self.assertEqual(result["status"], "pass")
            self.assertEqual(ledger.recover()["allocated_stake_lamports"], 2000)
            ledger.close()

    def test_reserve_abstains_when_open_position_event_evidence_is_tampered(self):
        with tempfile.TemporaryDirectory() as tmp, self.fill_approval():
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id = self.prepare_open_position(ledger)
            ledger._connection.execute(
                "UPDATE position_events SET payload_json='{}' WHERE position_id=?",
                (position_id,))
            with self.assertRaisesRegex(Exception, "ledger_recovery_abstain"):
                ledger.reserve(**self.reserve_args(
                    request_id="request-2", mint="mint-2", expected_version=2))
            self.assertEqual(ledger.recover()["allocated_stake_lamports"], 1000)
            ledger.close()

    def test_recovery_keeps_stake_allocated_for_tampered_closed_row(self):
        with (tempfile.TemporaryDirectory() as tmp, self.fill_approval(),
              self.manifest_approval(), self.balance_approval()):
            ledger = self.make_ledger(str(Path(tmp) / "ledger.sqlite"))
            position_id, _ = self.prepare_zero_balance_position(ledger)
            ledger.close_position_with_balance_proof(
                position_id=position_id, manifest_id="manifest-1",
                reconciliation_id="balance-proof-zero", now_ms=1500,
                expected_version=5)
            ledger._connection.execute(
                "UPDATE positions SET closure_reconciliation_id='missing-proof' WHERE position_id=?",
                (position_id,))
            recovered = ledger.recover()
            self.assertEqual(recovered["status"], "abstain")
            self.assertEqual(recovered["allocated_stake_lamports"], 1000)
            self.assertTrue(any(
                item["evidence"] == "position_closure"
                for item in recovered["evidence_abstentions"]))
            with self.assertRaisesRegex(Exception, "closed_position_recovery_abstain"):
                ledger.reserve(**self.reserve_args(request_id="new-request", mint="mint-2",
                                                   expected_version=6))
            ledger.close()


if __name__ == "__main__":
    unittest.main()
