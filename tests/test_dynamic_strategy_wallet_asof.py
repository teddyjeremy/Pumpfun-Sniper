import json
import tempfile
import unittest
from pathlib import Path

from analysis.dynamic_strategy_wallet_asof import (
    build_context, build_wallet_history, wallet_stats,
)


def trade(wallet, mint, slot, buy=True, amount=100, quote="11111111111111111111111111111111"):
    return {
        "status": "successful", "mayhem_mode": False, "quote_mint": quote,
        "user": wallet, "mint": mint, "slot": slot, "signature": f"{wallet}-{mint}-{slot}",
        "instruction_index": 1, "inner_instruction_index": 1,
        "is_buy": buy, "sol_amount": str(amount),
        "trade_event_creator": "creator",
    }


class WalletAsOfTests(unittest.TestCase):
    def test_same_slot_and_future_activity_are_excluded(self):
        with tempfile.TemporaryDirectory() as temp:
            trades = Path(temp) / "trades.jsonl"
            launches = Path(temp) / "launches.jsonl"
            rows = [
                trade("wallet-a", "mint-1", 9, True, 100),
                trade("wallet-a", "mint-2", 10, False, 200),
                trade("wallet-a", "mint-3", 11, True, 300),
            ]
            trades.write_text("".join(json.dumps(x) + "\n" for x in rows))
            launches.write_text("")
            wallet_index, creator_index, _ = build_wallet_history([trades], [launches])
            stats = wallet_stats(wallet_index["wallet-a"], 10)
        self.assertEqual(stats["prior_trade_events"], 1)
        self.assertEqual(stats["prior_buy_events"], 1)
        self.assertEqual(stats["prior_sell_events"], 0)
        self.assertEqual(stats["prior_distinct_mints"], 1)

    def test_no_prior_archive_history_is_not_called_new_wallet(self):
        wallet_index = {}
        context = build_context({
            "decision_id": "d1", "mint": "mint", "as_of_slot": 100,
            "external_wallets": ["wallet-a"], "launch_creator": None,
        }, wallet_index, {})
        self.assertEqual(context["wallets_without_prior_archive_history"], 1)
        self.assertTrue(any("does not mean a wallet is new" in x
                            for x in context["limitations"]))

    def test_non_sol_trade_is_not_in_wallet_history(self):
        with tempfile.TemporaryDirectory() as temp:
            trades = Path(temp) / "trades.jsonl"
            launches = Path(temp) / "launches.jsonl"
            trades.write_text(json.dumps(trade("wallet-a", "mint", 1, quote="USDC")) + "\n")
            launches.write_text("")
            wallet_index, _, coverage = build_wallet_history([trades], [launches])
        self.assertNotIn("wallet-a", wallet_index)
        self.assertEqual(coverage["excluded_non_sol_rows"], 1)

    def test_creator_launch_history_uses_strictly_prior_slots(self):
        with tempfile.TemporaryDirectory() as temp:
            trades = Path(temp) / "trades.jsonl"
            launches = Path(temp) / "launches.jsonl"
            trades.write_text("")
            rows = [
                {"mint": "old", "creator_arg": "creator", "slot": 10, "mayhem_mode": False},
                {"mint": "current", "creator_arg": "creator", "slot": 15, "mayhem_mode": False},
                {"mint": "future", "creator_arg": "creator", "slot": 30, "mayhem_mode": False},
            ]
            launches.write_text("".join(json.dumps(x) + "\n" for x in rows))
            wallet_index, creator_index, _ = build_wallet_history([trades], [launches])
            result = build_context({
                "decision_id": "d", "mint": "current", "as_of_slot": 20,
                "external_wallets": [], "launch_creator": "creator",
            }, wallet_index, creator_index)
        self.assertEqual(result["launch_creator_prior_launch_count"], 1)
        self.assertEqual(result["launch_creator_prior_launch_mints"], 1)

    def test_wallets_without_history_do_not_create_zero_mean_claims(self):
        context = build_context({
            "decision_id": "d", "mint": "mint", "as_of_slot": 20,
            "external_wallets": ["unknown"], "launch_creator": None,
        }, {}, {})
        self.assertIsNone(context["mean_prior_trade_events_per_indexed_external_wallet"])
        self.assertEqual(context["wallet_prior_history_coverage"], 0.0)

    def test_cross_mint_intensity_metrics_use_history_wallet_denominator(self):
        with tempfile.TemporaryDirectory() as temp:
            trades = Path(temp) / "trades.jsonl"
            launches = Path(temp) / "launches.jsonl"
            rows = [
                trade("wallet-a", "other-1", 8, True, 100),
                trade("wallet-a", "other-2", 9, False, 100),
                trade("wallet-b", "other-3", 9, True, 100),
                trade("wallet-c", "current", 20, True, 100),
            ]
            trades.write_text("".join(json.dumps(x) + "\n" for x in rows))
            launches.write_text("")
            wallet_index, creator_index, _ = build_wallet_history([trades], [launches])
            result = build_context({
                "decision_id": "d", "mint": "current", "as_of_slot": 20,
                "external_wallets": ["wallet-a", "wallet-b", "wallet-c"],
                "launch_creator": None,
            }, wallet_index, creator_index)
        self.assertEqual(result["wallets_with_prior_other_mint_history"], 2)
        self.assertAlmostEqual(result["wallet_prior_other_mint_history_coverage"], 2 / 3)
        self.assertAlmostEqual(result["mean_prior_distinct_other_mints_per_indexed_external_wallet"], 1.0)
        self.assertAlmostEqual(result["mean_prior_distinct_other_mints_per_history_wallet"], 1.5)
        self.assertAlmostEqual(result["share_prior_multi_other_mint_among_indexed_wallets"], 1 / 3)
        self.assertAlmostEqual(result["share_prior_multi_other_mint_among_history_wallets"], 0.5)

    def test_current_mint_activity_is_separate_from_cross_mint_history(self):
        with tempfile.TemporaryDirectory() as temp:
            trades = Path(temp) / "trades.jsonl"
            launches = Path(temp) / "launches.jsonl"
            rows = [
                trade("wallet-a", "current", 9, True, 100),
                trade("wallet-a", "other", 8, False, 200),
                trade("wallet-a", "current", 10, False, 300),
            ]
            trades.write_text("".join(json.dumps(x) + "\n" for x in rows))
            launches.write_text("")
            wallet_index, _, _ = build_wallet_history([trades], [launches])
            stats = wallet_stats(wallet_index["wallet-a"], 11, "current")
        self.assertEqual(stats["prior_trade_events"], 3)
        self.assertEqual(stats["prior_same_mint_trade_events"], 2)
        self.assertEqual(stats["prior_other_mint_trade_events"], 1)
        self.assertEqual(stats["prior_distinct_other_mints"], 1)
        self.assertEqual(stats["prior_other_mint_sell_events"], 1)


if __name__ == "__main__":
    unittest.main()
