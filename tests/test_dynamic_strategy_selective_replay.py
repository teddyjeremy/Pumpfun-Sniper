import json
import tempfile
import unittest
from pathlib import Path

from analysis.dynamic_strategy_selective_replay import build_replay


def decision(mint, component, position, slot, net_flow, recent_flow=1.0,
             recent_sells=0, recent_count=5):
    return {
        "mint": mint,
        "decision_id": f"{component}:{position}",
        "as_of_chain_component_id": component,
        "as_of_chain_position": position,
        "as_of_slot": slot,
        "features": {
            "external_net_sol": net_flow,
            "recent_5_event_external_net_sol": recent_flow,
            "recent_5_event_external_sell_count": recent_sells,
            "recent_5_event_external_count": recent_count,
        },
        "entry_state_post_reserves": [1_000_000_000, 1_000_000_000_000],
        "gross_entry_token_quote": 99,
        "fee_adjusted_entry_token_quote": 99,
        "entry_fee_bps": 0,
        "stake_lamports": 100,
    }


def state(component, position, slot, sol_reserves, token_reserves, fee=0):
    return {
        "chain_component_id": component,
        "chain_position": position,
        "slot": slot,
        "post_virtual_sol_reserves": sol_reserves,
        "post_virtual_token_reserves": token_reserves,
        "fee_bps": fee,
    }


class SelectiveReplayTests(unittest.TestCase):
    def test_event_driven_exit_waits_for_recent_flow_exhaustion(self):
        decisions = [
            decision("mint-a", "mint-a:1", 1, 101, 0.03, 1.0),
            decision("mint-a", "mint-a:1", 2, 102, 0.04, 0.5),
            decision("mint-a", "mint-a:1", 3, 103, 0.05, 0.0, 2),
        ]
        states = [
            state("mint-a:1", 0, 100, 900_000_000, 1_100_000_000_000),
            state("mint-a:1", 1, 101, 1_000_000_000, 1_000_000_000_000),
            state("mint-a:1", 2, 102, 1_100_000_000, 900_000_000_000),
            state("mint-a:1", 3, 103, 1_200_000_000, 800_000_000_000),
        ]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name, rows in (("decisions", decisions), ("states", states)):
                (root / f"{name}.jsonl").write_text(
                    "".join(json.dumps(row) + "\n" for row in rows))
            summary = build_replay(
                root / "decisions.jsonl", root / "states.jsonl",
                root / "out.jsonl", flow_threshold=0.02,
                network_fee_lamports=0, minimum_recent_external_sells=2)
            record = json.loads((root / "out.jsonl").read_text().splitlines()[0])
        self.assertEqual(summary["coverage"]["candidate_entries"], 1)
        self.assertEqual(record["dynamic_exit_status"], "resolved")
        self.assertEqual(record["exit_chain_position"], 3)
        self.assertEqual(record["states_to_exit"], 2)

    def test_no_trigger_remains_unresolved_without_max_hold(self):
        decisions = [
            decision("mint-b", "mint-b:1", 1, 201, 0.03, 1.0),
            decision("mint-b", "mint-b:1", 2, 202, 0.04, 0.5),
        ]
        states = [
            state("mint-b:1", 0, 200, 900_000_000, 1_100_000_000_000),
            state("mint-b:1", 1, 201, 1_000_000_000, 1_000_000_000_000),
            state("mint-b:1", 2, 202, 1_100_000_000, 900_000_000_000),
        ]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name, rows in (("decisions", decisions), ("states", states)):
                (root / f"{name}.jsonl").write_text(
                    "".join(json.dumps(row) + "\n" for row in rows))
            summary = build_replay(
                root / "decisions.jsonl", root / "states.jsonl",
                root / "out.jsonl", network_fee_lamports=0)
            record = json.loads((root / "out.jsonl").read_text().splitlines()[0])
        self.assertEqual(summary["coverage"]["candidate_entries"], 1)
        self.assertEqual(summary["coverage"]["dynamic_exit_unresolved"], 1)
        self.assertEqual(record["dynamic_exit_status"], "unresolved_no_trigger")
        self.assertIsNone(record["dynamic_exit_net_bps"])

    def test_incomplete_recent_window_cannot_trigger_exit(self):
        decisions = [
            decision("mint-d", "mint-d:1", 1, 401, 0.03, 1.0),
            decision("mint-d", "mint-d:1", 2, 402, 0.0, 0.0, 2, 4),
        ]
        states = [
            state("mint-d:1", 0, 400, 900_000_000, 1_100_000_000_000),
            state("mint-d:1", 1, 401, 1_000_000_000, 1_000_000_000_000),
            state("mint-d:1", 2, 402, 1_100_000_000, 900_000_000_000),
        ]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name, rows in (("decisions", decisions), ("states", states)):
                (root / f"{name}.jsonl").write_text(
                    "".join(json.dumps(row) + "\\n" for row in rows))
            summary = build_replay(
                root / "decisions.jsonl", root / "states.jsonl",
                root / "out.jsonl", network_fee_lamports=0,
                minimum_recent_external_sells=2)
            record = json.loads((root / "out.jsonl").read_text().splitlines()[0])
        self.assertEqual(summary["coverage"]["dynamic_exit_unresolved"], 1)
        self.assertEqual(record["dynamic_exit_status"], "unresolved_no_trigger")

    def test_candidate_screen_is_strict_and_reserve_normalized(self):
        decisions = [
            decision("mint-c", "mint-c:1", 1, 301, 0.02, 0.0),
            decision("mint-c", "mint-c:1", 2, 302, 0.0, 0.0),
        ]
        states = [
            state("mint-c:1", 0, 300, 900_000_000, 1_100_000_000_000),
            state("mint-c:1", 1, 301, 1_000_000_000, 1_000_000_000_000),
            state("mint-c:1", 2, 302, 1_100_000_000, 900_000_000_000),
        ]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name, rows in (("decisions", decisions), ("states", states)):
                (root / f"{name}.jsonl").write_text(
                    "".join(json.dumps(row) + "\n" for row in rows))
            summary = build_replay(
                root / "decisions.jsonl", root / "states.jsonl",
                root / "out.jsonl", flow_threshold=0.02,
                network_fee_lamports=0)
        self.assertEqual(summary["coverage"]["candidate_entries"], 0)


if __name__ == "__main__":
    unittest.main()
