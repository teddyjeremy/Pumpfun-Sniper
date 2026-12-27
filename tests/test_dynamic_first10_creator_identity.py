import json
import tempfile
import unittest
from pathlib import Path

from analysis.dynamic_first10_features import compute_features, load_trades


class CreatorIdentityFeatureTests(unittest.TestCase):
    def _load(self, rows, launch_creators):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "trade_events.jsonl"
            path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            return load_trades(path, {}, launch_creators)["mint-1"]

    def test_launch_creator_sell_after_creator_field_transition_is_not_external(self):
        rows = [
            {"mint": "mint-1", "status": "successful", "mayhem_mode": False,
             "elapsed_ms": 100, "sol_amount": 1_000_000_000, "token_amount": 100,
             "virtual_sol_reserves": 30_000_000_000, "virtual_token_reserves": 1_000,
             "slot": 1, "user": "launch-A", "creator": "launch-A", "is_buy": True},
            {"mint": "mint-1", "status": "successful", "mayhem_mode": False,
             "elapsed_ms": 200, "sol_amount": 500_000_000, "token_amount": 50,
             "virtual_sol_reserves": 30_500_000_000, "virtual_token_reserves": 950,
             "slot": 2, "user": "launch-A", "creator": "fee-recipient-B", "is_buy": False},
            {"mint": "mint-1", "status": "successful", "mayhem_mode": False,
             "elapsed_ms": 300, "sol_amount": 250_000_000, "token_amount": 25,
             "virtual_sol_reserves": 30_750_000_000, "virtual_token_reserves": 925,
             "slot": 3, "user": "fee-recipient-B", "creator": "fee-recipient-B", "is_buy": False},
            {"mint": "mint-1", "status": "successful", "mayhem_mode": False,
             "elapsed_ms": 400, "sol_amount": 2_000_000_000, "token_amount": 200,
             "virtual_sol_reserves": 32_750_000_000, "virtual_token_reserves": 725,
             "slot": 4, "user": "external-C", "creator": "fee-recipient-B", "is_buy": True},
        ]
        trades = self._load(rows, {"mint-1": "launch-A"})
        features = compute_features(trades, 500)

        self.assertAlmostEqual(features["launch_creator_net_sell"], -0.5 / 30)
        self.assertAlmostEqual(features["trade_event_creator_net_sell"], -0.75 / 30)
        self.assertAlmostEqual(features["creator_net_sell"], -0.75 / 30)
        self.assertAlmostEqual(features["net_buy_depth"], 2.0 / 30)
        self.assertEqual(features["counts"]["external_buys"], 1)
        self.assertEqual(features["counts"]["external_sells"], 0)
        self.assertEqual(features["counts"]["launch_creator_sells"], 1)
        self.assertEqual(features["counts"]["trade_event_creator_sells"], 1)
        self.assertEqual(features["creator_identity_coverage"], 1.0)

    def test_missing_launch_creator_fails_back_to_trade_event_creator(self):
        rows = [
            {"mint": "mint-1", "status": "successful", "mayhem_mode": False,
             "elapsed_ms": 100, "sol_amount": 1_000_000_000, "token_amount": 100,
             "virtual_sol_reserves": 30_000_000_000, "virtual_token_reserves": 1_000,
             "slot": 1, "user": "creator-A", "creator": "creator-A", "is_buy": False},
            {"mint": "mint-1", "status": "successful", "mayhem_mode": False,
             "elapsed_ms": 200, "sol_amount": 2_000_000_000, "token_amount": 200,
             "virtual_sol_reserves": 32_000_000_000, "virtual_token_reserves": 800,
             "slot": 2, "user": "external-B", "creator": "creator-A", "is_buy": True},
        ]
        trades = self._load(rows, {})
        features = compute_features(trades, 500)
        self.assertEqual(features["counts"]["external_buys"], 1)
        self.assertEqual(features["counts"]["external_sells"], 0)
        self.assertEqual(features["creator_identity_coverage"], 0.0)


if __name__ == "__main__":
    unittest.main()
