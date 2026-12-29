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


if __name__ == "__main__":
    unittest.main()
