import importlib.util
from pathlib import Path
import unittest

MODULE = Path(__file__).resolve().parents[1] / "analysis" / "creator_prior_sell_history_audit.py"
spec = importlib.util.spec_from_file_location("creator_prior_sell_history_audit", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class CreatorPriorSellHistoryAuditTests(unittest.TestCase):

    def test_history_uses_only_strictly_prior_launches(self):
        s4_launches = [
            {"mint":"a","creator":"wallet","create_user":"wallet","slot":1},
            {"mint":"b","creator":"wallet","create_user":"wallet","slot":2},
        ]
        s5_launches = [
            {"mint":"c","creator":"wallet","create_user":"wallet","slot":3},
        ]
        s4_profiles = {
            "a":{"creator":"wallet","launch_slot":1,"sold":True},
            "b":{"creator":"wallet","launch_slot":2,"sold":False},
        }
        s5_profiles = {
            "c":{"creator":"wallet","launch_slot":3,"sold":True},
        }
        history = mod.build_history(s4_launches,s4_profiles,s5_launches,s5_profiles)
        self.assertEqual(history["s4"]["a"]["prior_launches"],0)
        self.assertEqual(history["s4"]["b"]["prior_launches"],1)
        self.assertEqual(history["s4"]["b"]["prior_sold_launches"],1)
        self.assertEqual(history["s5"]["c"]["prior_launches"],2)
        self.assertEqual(history["s5"]["c"]["prior_sold_launches"],1)
        self.assertEqual(history["s5"]["c"]["prior_sell_rate"],0.5)

    def test_group_summary_separates_current_sells_and_unique_creators(self):
        rows = [
            {"creator":"a","current_sold":True,"first_sell_elapsed_ms":1000},
            {"creator":"a","current_sold":True,"first_sell_elapsed_ms":5000},
            {"creator":"b","current_sold":False,"first_sell_elapsed_ms":None},
        ]
        summary = mod.group_summary(rows)
        self.assertEqual(summary["launches"],3)
        self.assertEqual(summary["unique_creators"],2)
        self.assertEqual(summary["current_creator_sells"],2)
        self.assertEqual(summary["unique_creators_with_current_sell"],1)
        self.assertEqual(summary["current_sells_within_2s"],1)
        self.assertEqual(summary["current_sells_within_10s"],2)


if __name__ == "__main__":
    unittest.main()
