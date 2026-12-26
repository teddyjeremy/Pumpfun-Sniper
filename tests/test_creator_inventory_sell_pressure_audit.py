import importlib.util
from pathlib import Path
import unittest

MODULE = Path(__file__).resolve().parents[1] / "analysis" / "creator_inventory_sell_pressure_audit.py"
spec = importlib.util.spec_from_file_location("creator_inventory_sell_pressure_audit", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class CreatorInventorySellPressureAuditTests(unittest.TestCase):

    def test_event_key_deduplicates_same_instruction(self):
        event = {
            "mint":"mint-a","signature":"sig-a","instruction_index":2,
            "inner_instruction_index":1,"user":"creator","is_buy":False,
            "sol_amount":"100","token_amount":"200",
        }
        self.assertEqual(mod.event_key(event), mod.event_key(dict(event)))

    def test_creator_identity_requires_launch_creator_and_create_user_match(self):
        matched, is_match = mod.creator_identity({"creator":"wallet-a","create_user":"wallet-a"})
        self.assertEqual(matched, "wallet-a")
        self.assertTrue(is_match)
        _, is_match = mod.creator_identity({"creator":"wallet-a","create_user":"wallet-b"})
        self.assertFalse(is_match)

    def test_group_summary_keeps_unresolved_separate(self):
        rows = [
            {"status":"resolved","exit_net_pct":5.0,"reason":"tp"},
            {"status":"resolved","exit_net_pct":-4.0,"reason":"sl"},
            {"status":"unresolved","exit_net_pct":None,"reason":"no_exit"},
            {"status":"abstained","exit_net_pct":None,"reason":"portfolio_concurrent_position_cap"},
        ]
        summary = mod.summarize_group(rows)
        self.assertEqual(summary["resolved"], 2)
        self.assertEqual(summary["unresolved"], 1)
        self.assertEqual(summary["capacity_abstained"], 1)
        self.assertEqual(summary["wins"], 1)
        self.assertEqual(summary["losses"], 1)


if __name__ == "__main__":
    unittest.main()
