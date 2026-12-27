import json
import tempfile
import unittest
from pathlib import Path

from analysis.matched_entry_timing_replay import run


class MatchedEntryTimingTests(unittest.TestCase):
    def test_variants_use_same_universe_and_ordinal_external_buys(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = root / "trade_events.jsonl"
            chains = root / "reserve_chains.jsonl"
            mint = "mint-A"
            rows = [
                {"status": "successful", "mayhem_mode": False, "mint": mint,
                 "slot": 100, "elapsed_ms": 1000, "sol_amount": 1000000,
                 "token_amount": 1000000, "virtual_sol_reserves": 30000000000,
                 "virtual_token_reserves": 1000000000000, "is_buy": True,
                 "user": "creator-A", "creator": "creator-A",
                 "is_create_transaction": True, "creator_arg": "creator-A",
                 "classification": ["create"], "fee_basis_points": 100,
                 "creator_fee_basis_points": 0},
                {"status": "successful", "mayhem_mode": False, "mint": mint,
                 "slot": 102, "elapsed_ms": 2500, "sol_amount": 1000000,
                 "token_amount": 1000000, "virtual_sol_reserves": 31000000000,
                 "virtual_token_reserves": 990000000000, "is_buy": True,
                 "user": "creator-A", "creator": "creator-A",
                 "fee_basis_points": 100, "creator_fee_basis_points": 0},
                {"status": "successful", "mayhem_mode": False, "mint": mint,
                 "slot": 103, "elapsed_ms": 2600, "sol_amount": 1000000,
                 "token_amount": 1000000, "virtual_sol_reserves": 32000000000,
                 "virtual_token_reserves": 980000000000, "is_buy": True,
                 "user": "buyer-B", "creator": "creator-A",
                 "fee_basis_points": 100, "creator_fee_basis_points": 0},
                {"status": "successful", "mayhem_mode": False, "mint": mint,
                 "slot": 104, "elapsed_ms": 2700, "sol_amount": 1000000,
                 "token_amount": 1000000, "virtual_sol_reserves": 33000000000,
                 "virtual_token_reserves": 970000000000, "is_buy": True,
                 "user": "buyer-C", "creator": "creator-A",
                 "fee_basis_points": 100, "creator_fee_basis_points": 0},
            ]
            raw.write_text("".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8")
            events = []
            for line, row in enumerate(rows, 1):
                events.append({
                    "input_line": line, "slot": row["slot"],
                    "elapsed_ms": row["elapsed_ms"],
                    "post_state": [row["virtual_sol_reserves"], row["virtual_token_reserves"]],
                    "fee_basis_points": 100, "creator_fee_basis_points": 0,
                })
            chains.write_text(json.dumps({"status": "linear", "component_id": "c1",
                                          "events": events}) + "\n", encoding="utf-8")
            result = run(raw, chains, stake_usd=0.1, sol_usd=58,
                         network_fee_lamports=1, slippage_bps=0)
            self.assertEqual(result["candidate_count"], 1)
            baseline = result["trades"]["first_external_buy_wait2"][0]
            second = result["trades"]["second_external_buy_wait2"][0]
            third = result["trades"]["third_external_buy_wait2"][0]
            self.assertEqual(baseline["entry_line"], 3)  # creator buy is excluded
            self.assertEqual(second["entry_line"], 4)
            self.assertEqual(third["status"], "no_entry")
            self.assertEqual(
                {v["candidate_universe"] for v in result["summaries"].values()}, {1}
            )
            self.assertEqual(result["assumptions"]["session6_used"], False)


if __name__ == "__main__":
    unittest.main()
