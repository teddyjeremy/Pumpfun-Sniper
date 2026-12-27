import json
import tempfile
import unittest
from pathlib import Path

from analysis.matched_entry_timing_chain_order_replay import run


def row(slot, ms, signature, user, creator="creator-A", is_buy=True, create=False,
        x=31_000_000_000, y=990_000_000_000):
    return {
        "status": "successful", "mayhem_mode": False, "mint": "mint-A",
        "slot": slot, "elapsed_ms": ms, "signature": signature,
        "sol_amount": 1_000_000, "token_amount": 1_000_000,
        "virtual_sol_reserves": x, "virtual_token_reserves": y,
        "is_buy": is_buy, "user": user, "creator": creator,
        "is_create_transaction": create, "creator_arg": creator if create else None,
        "classification": ["create"] if create else ["buy"],
        "fee_basis_points": 100, "creator_fee_basis_points": 0,
        "instruction_index": 1, "inner_instruction_index": 1,
    }


def run_fixture(rows, components):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        raw = root / "trade_events.jsonl"
        chains = root / "reserve_chains.jsonl"
        raw.write_text("".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8")
        with chains.open("w", encoding="utf-8") as handle:
            for component in components:
                handle.write(json.dumps(component) + "\n")
        return run(raw, chains, stake_usd=0.1, sol_usd=58,
                   network_fee_lamports=1, slippage_bps=0)


class ChainOrderedEntryTimingTests(unittest.TestCase):
    def test_same_slot_triggers_follow_reserve_chain_not_receipt_order(self):
        rows = [
            row(100, 1000, "create-sig", "creator-A", create=True),
            row(102, 2600, "buyer-B-sig", "buyer-B", x=32_000_000_000, y=980_000_000_000),
            row(102, 2700, "buyer-C-sig", "buyer-C", x=33_000_000_000, y=970_000_000_000),
        ]
        component = {
            "status": "linear", "component_id": "mint-A:1",
            "events": [
                {"input_line": 1, "slot": 100, "post_state": [31_000_000_000, 990_000_000_000]},
                {"input_line": 3, "slot": 102, "post_state": [33_000_000_000, 970_000_000_000]},
                {"input_line": 2, "slot": 102, "post_state": [32_000_000_000, 980_000_000_000]},
            ],
        }
        result = run_fixture(rows, [component])
        first = result["trades"]["first_external_buy_wait2"][0]
        second = result["trades"]["second_external_buy_wait2"][0]
        self.assertEqual(first["trigger_line"], 3)
        self.assertEqual(second["trigger_line"], 2)
        self.assertEqual(first["trigger_order_source"], "slot_then_linear_reserve_chain_position")

    def test_multiple_trade_events_in_one_transaction_use_final_post_state(self):
        rows = [
            row(100, 1000, "create-sig", "creator-A", create=True),
            row(102, 2600, "multi-trade-sig", "buyer-B", x=32_000_000_000, y=980_000_000_000),
            row(102, 2600, "multi-trade-sig", "buyer-C", x=33_000_000_000, y=970_000_000_000),
        ]
        component = {
            "status": "linear", "component_id": "mint-A:1",
            "events": [
                {"input_line": 1, "slot": 100, "post_state": [31_000_000_000, 990_000_000_000]},
                {"input_line": 2, "slot": 102, "post_state": [32_000_000_000, 980_000_000_000]},
                {"input_line": 3, "slot": 102, "post_state": [33_000_000_000, 970_000_000_000]},
            ],
        }
        result = run_fixture(rows, [component])
        trade = result["trades"]["first_external_buy_wait2"][0]
        self.assertEqual(trade["trigger_line"], 2)
        self.assertEqual(trade["entry_line"], 3)
        self.assertEqual(trade["same_transaction_trade_events"], 2)

    def test_same_slot_candidates_in_disconnected_components_abstain(self):
        rows = [
            row(100, 1000, "create-sig", "creator-A", create=True),
            row(102, 2600, "buyer-B-sig", "buyer-B", x=32_000_000_000, y=980_000_000_000),
            row(102, 2700, "buyer-C-sig", "buyer-C", x=33_000_000_000, y=970_000_000_000),
        ]
        components = [
            {"status": "linear", "component_id": "mint-A:1", "events": [
                {"input_line": 1, "slot": 100, "post_state": [31_000_000_000, 990_000_000_000]},
                {"input_line": 2, "slot": 102, "post_state": [32_000_000_000, 980_000_000_000]},
            ]},
            {"status": "linear", "component_id": "mint-A:2", "events": [
                {"input_line": 3, "slot": 102, "post_state": [33_000_000_000, 970_000_000_000]},
            ]},
        ]
        result = run_fixture(rows, components)
        trade = result["trades"]["first_external_buy_wait2"][0]
        self.assertEqual(trade["status"], "no_entry")
        self.assertEqual(trade["reason"], "same_slot_candidates_across_components")
        self.assertEqual(result["summaries"]["first_external_buy_wait2"]["unorderable_abstentions"], 1)


if __name__ == "__main__":
    unittest.main()
