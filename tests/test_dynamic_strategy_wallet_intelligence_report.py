import json
import tempfile
import unittest
from pathlib import Path

from analysis.dynamic_strategy_wallet_intelligence_report import build_report


class WalletIntelligenceOutcomeReportTests(unittest.TestCase):
    def test_report_joins_prior_wallet_context_and_replay_by_decision_and_mint(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            decisions = root / "decisions.jsonl"
            wallets = root / "wallets.jsonl"
            replay = root / "replay.jsonl"
            output = root / "report.json"
            decisions.write_text(json.dumps({
                "mint": "m1", "decision_id": "d1", "session_id": "s5",
                "as_of_chain_position": 1, "as_of_slot": 100,
                "as_of_chain_component_id": "m1:1",
                "entry_state_post_reserves": [10_000_000_000, 1_000_000],
                "features": {"external_net_sol": 0.5, "top_buyer_share": 0.8},
            }) + "\n")
            wallets.write_text(json.dumps({
                "decision_id": "d1", "status": "pass",
                "wallet_prior_history_coverage": 0.5,
                "launch_creator_prior_launch_count": 2,
            }) + "\n")
            replay.write_text(json.dumps({
                "mint": "m1", "decision_id": "d1",
                "dynamic_exit_status": "resolved", "dynamic_exit_net_bps": 120,
                "first_successor_net_bps": 80,
            }) + "\n")
            build_report(decisions, wallets, replay, output)
            report = json.loads(output.read_text())
            self.assertEqual(report["coverage"]["pressure_candidates"], 1)
            self.assertEqual(report["coverage"]["candidate_exit_resolved"], 1)
            self.assertEqual(report["per_launch"][0]["wallet_prior_history_coverage"], 0.5)
            self.assertEqual(report["candidate_outcomes"]["dynamic_exit_net_bps"]["mean_bps"], 120)


if __name__ == "__main__":
    unittest.main()
