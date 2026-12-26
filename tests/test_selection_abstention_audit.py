import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "analysis" / "selection-abstention-audit.py"
spec = importlib.util.spec_from_file_location("selection_abstention_audit", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class SelectionAbstentionAuditTests(unittest.TestCase):
    def test_summary_keeps_unresolved_separate(self):
        trades = {
            "a": {"status": "resolved", "exit_net_pct": 10, "stake_lamports": 1_000_000_000},
            "b": {"status": "unresolved", "reason": "no_exit", "stake_lamports": 1_000_000_000},
        }
        got = mod.summarize({"a", "b", "c"}, {}, trades, 58)
        self.assertEqual(got["mints_selected"], 3)
        self.assertEqual(got["matched_entries"], 2)
        self.assertEqual(got["resolved"], 1)
        self.assertEqual(got["unresolved"], 1)
        self.assertEqual(got["positive_resolved"], 1)
        self.assertAlmostEqual(got["realized_paper_pnl_usd"], 5.8)

    def test_early_checks_are_point_in_time(self):
        rows = [
            {"status":"successful","mayhem_mode":False,"elapsed_ms":1000,"sol_amount":"1000000000","token_amount":"1000000","virtual_sol_reserves":"30000000000","virtual_token_reserves":"1000000000000","slot":1,"mint":"m","user":"w1","creator":"c","is_buy":True},
            {"status":"successful","mayhem_mode":False,"elapsed_ms":1800,"sol_amount":"1000000000","token_amount":"1000000","virtual_sol_reserves":"30000000000","virtual_token_reserves":"1000000000000","slot":2,"mint":"m","user":"w2","creator":"c","is_buy":True},
            {"status":"successful","mayhem_mode":False,"elapsed_ms":2500,"sol_amount":"99999999999","token_amount":"1000000","virtual_sol_reserves":"30000000000","virtual_token_reserves":"1000000000000","slot":3,"mint":"m","user":"w3","creator":"c","is_buy":False},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "events.jsonl"
            path.write_text("\n".join(json.dumps(x) for x in rows))
            got = mod.early_checks(path)["m"]
        self.assertEqual(got["early_buyers"], 2)
        self.assertEqual(got["early_net_sol"], 2.0)


if __name__ == "__main__":
    unittest.main()
