"""Tests for durable portfolio ledger schema and conservative recovery."""
import sqlite3
import tempfile
import unittest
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
                """INSERT INTO positions VALUES
                   ('p1','paper-main','r1','mint1','sol','["route"]','1000',
                    150,'open',NULL,NULL,NULL)"""
            )
            c.commit()
            result = ledger.recover()
            self.assertEqual(result["status"], "abstain")
            self.assertEqual(result["open_position_count"], 1)
            self.assertFalse(result["capacity_released"])
            self.assertEqual(
                result["position_abstentions"][0]["reason"],
                "independent_complete_manifest_and_balance_proof_required",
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


if __name__ == "__main__":
    unittest.main()
