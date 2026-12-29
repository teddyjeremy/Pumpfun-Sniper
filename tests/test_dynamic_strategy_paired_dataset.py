import json
import tempfile
import unittest
from pathlib import Path

from analysis.dynamic_strategy_paired_dataset import (
    SOL_QUOTE_MINT, build_dataset, evaluate_future_state, load_events,
    reconstruct_linear_components,
)


def trade(mint, signature, pre_x, pre_y, post_x, post_y, buy=True,
          quote=SOL_QUOTE_MINT, fee=95, creator_fee=30, user="buyer"):
    sol = post_x - pre_x if buy else pre_x - post_x
    token = pre_y - post_y if buy else post_y - pre_y
    return {
        "mint": mint, "signature": signature, "instruction_index": 1,
        "inner_instruction_index": 2, "status": "successful",
        "mayhem_mode": False, "quote_mint": quote, "is_buy": buy,
        "virtual_sol_reserves": str(post_x), "virtual_token_reserves": str(post_y),
        "sol_amount": str(abs(sol)), "token_amount": str(abs(token)),
        "slot": 100 + int(signature[-1]), "user": user,
        "fee_basis_points": fee, "creator_fee_basis_points": creator_fee,
        "trade_event_creator": "creator",
    }


class PairedDatasetTests(unittest.TestCase):
    def test_non_sol_quote_is_excluded(self):
        rows = [
            trade("mint", "sig1", 1000, 10000, 1100, 9091),
            trade("other", "sig2", 1000, 10000, 1100, 9091, quote="USDC"),
        ]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "trades.jsonl"
            path.write_text("".join(json.dumps(x) + "\n" for x in rows))
            events, _, coverage = load_events(path)
        self.assertEqual(len(events), 1)
        self.assertEqual(coverage["excluded_non_sol_quote_rows"], 1)

    def test_linear_chain_and_future_path_reference(self):
        rows = [
            trade("mint", "sig1", 1000, 10000, 1100, 9091),
            trade("mint", "sig2", 1100, 9091, 1200, 8334),
        ]
        for i, row in enumerate(rows):
            row["_input_line"] = i + 1
            row["_pre_state"] = ((int(row["virtual_sol_reserves"]) - int(row["sol_amount"])),
                                 (int(row["virtual_token_reserves"]) + int(row["token_amount"])))
            row["_post_state"] = (int(row["virtual_sol_reserves"]), int(row["virtual_token_reserves"]))
        components, _ = reconstruct_linear_components(rows)
        self.assertEqual(len(components), 1)
        self.assertEqual(len(components[0][1]), 2)
        with tempfile.TemporaryDirectory() as temp:
            summary = build_dataset(components, {"mint": {"creator_arg": "creator"}},
                                     temp, stake_lamports=10, session_index=13)
            decision_rows = (Path(temp) / "decision_examples.jsonl").read_text().splitlines()
            decision = json.loads(decision_rows[0])
            second_decision = json.loads(decision_rows[1])
            state = json.loads((Path(temp) / "chain_states.jsonl").read_text().splitlines()[1])
        self.assertEqual(summary["decision_examples"], 2)
        self.assertEqual(decision["future_path_ref"]["state_count"], 1)
        self.assertEqual(decision["external_wallets"], ["buyer"])
        self.assertEqual(decision["features"]["recent_5_event_external_buy_count"], 1)
        self.assertEqual(decision["features"]["recent_5_event_external_sell_count"], 0)
        self.assertEqual(decision["features"]["recent_5_event_external_count"], 1)
        self.assertEqual(second_decision["features"]["recent_5_event_external_buy_count"], 2)
        self.assertEqual(second_decision["features"]["recent_5_event_external_count"], 2)
        self.assertEqual(state["chain_position"], 1)
        outcome = evaluate_future_state(decision, state)
        self.assertEqual(outcome["status"], "resolved")
        self.assertIsNotNone(outcome["gross_edge_bps"])

    def test_gross_quote_does_not_depend_on_fee_schedule(self):
        decision = {
            "as_of_chain_component_id": "mint:1", "as_of_chain_position": 0,
            "entry_state_post_reserves": [1000, 10000],
            "gross_entry_token_quote": 990, "fee_adjusted_entry_token_quote": 900,
            "entry_fee_bps": 100, "stake_lamports": 100,
        }
        future = {
            "chain_component_id": "mint:1", "chain_position": 1,
            "post_virtual_sol_reserves": 1100, "post_virtual_token_reserves": 9000,
            "fee_bps": 100,
        }
        outcome = evaluate_future_state(decision, future)
        self.assertIsNotNone(outcome["gross_edge_bps"])
        self.assertIsNotNone(outcome["fee_only_net_edge_bps"])
        decision["entry_fee_bps"] = None
        decision["fee_adjusted_entry_token_quote"] = None
        without_fee = evaluate_future_state(decision, future)
        self.assertEqual(outcome["gross_edge_bps"], without_fee["gross_edge_bps"])
        self.assertIsNone(without_fee["fee_only_net_edge_bps"])

    def test_rejects_future_state_from_other_component_or_past(self):
        decision = {"as_of_chain_component_id": "mint:1", "as_of_chain_position": 2}
        other = {"chain_component_id": "mint:2", "chain_position": 3}
        past = {"chain_component_id": "mint:1", "chain_position": 2}
        self.assertEqual(evaluate_future_state(decision, other)["reason"], "cross_component_state")
        self.assertEqual(evaluate_future_state(decision, past)["reason"], "not_a_future_successor")

    def test_isolated_chain_state_is_preserved_as_unresolved(self):
        row = trade("single", "sig1", 1000, 10000, 1100, 9091)
        row["_input_line"] = 1
        row["_pre_state"] = (1000, 10000)
        row["_post_state"] = (1100, 9091)
        components, _ = reconstruct_linear_components([row])
        with tempfile.TemporaryDirectory() as temp:
            summary = build_dataset(components, {"single": {"creator_arg": "creator"}},
                                    temp, stake_lamports=10)
            decision = json.loads((Path(temp) / "decision_examples.jsonl").read_text())
        self.assertEqual(summary["decision_examples"], 1)
        self.assertEqual(summary["unresolved_decisions"], 1)
        self.assertEqual(decision["label_status"], "unresolved")
        self.assertEqual(decision["future_path_ref"]["state_count"], 0)


    def test_chain_order_is_reconstructed_when_input_rows_are_reversed(self):
        first = trade("mint", "sig1", 1000, 10000, 1100, 9091)
        second = trade("mint", "sig2", 1100, 9091, 1200, 8334)
        rows = [first, second]
        for i, row in enumerate(rows):
            row["_input_line"] = i + 1
            row["_pre_state"] = (
                int(row["virtual_sol_reserves"]) - int(row["sol_amount"]),
                int(row["virtual_token_reserves"]) + int(row["token_amount"]))
            row["_post_state"] = (
                int(row["virtual_sol_reserves"]), int(row["virtual_token_reserves"]))
        components, _ = reconstruct_linear_components(list(reversed(rows)))
        self.assertEqual(len(components), 1)
        self.assertEqual(
            [r["signature"] for r in components[0][1]], ["sig1", "sig2"])

    def test_branching_reserve_graph_is_not_greedily_linearized(self):
        first = trade("mint", "sig1", 1000, 10000, 1100, 9091)
        second = trade("mint", "sig2", 1100, 9091, 1200, 8334)
        third = trade("mint", "sig3", 1100, 9091, 1300, 8400)
        rows = [first, second, third]
        for i, row in enumerate(rows):
            row["_input_line"] = i + 1
            row["_pre_state"] = (
                int(row["virtual_sol_reserves"]) - int(row["sol_amount"]),
                int(row["virtual_token_reserves"]) + int(row["token_amount"]))
            row["_post_state"] = (
                int(row["virtual_sol_reserves"]), int(row["virtual_token_reserves"]))
        components, coverage = reconstruct_linear_components(rows)
        self.assertEqual(components, [])
        self.assertEqual(coverage["ambiguous_components"], 1)


if __name__ == "__main__":
    unittest.main()
