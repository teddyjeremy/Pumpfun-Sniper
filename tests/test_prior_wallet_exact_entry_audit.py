import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
from prior_wallet_exact_entry_audit import build_profiles, analyse, spearman


class PriorWalletExactEntryAuditTests(unittest.TestCase):
    def test_profile_requires_buy_and_two_events(self):
        rows = [
            {"status":"successful","mayhem_mode":False,"quote_mint":None,"user":"w1","mint":"m1","is_buy":True,"elapsed_ms":1,"token_amount":"100","sol_amount":"10"},
            {"status":"successful","mayhem_mode":False,"quote_mint":None,"user":"w1","mint":"m1","is_buy":False,"elapsed_ms":2,"token_amount":"50","sol_amount":"5"},
            {"status":"successful","mayhem_mode":False,"quote_mint":None,"user":"w2","mint":"m2","is_buy":True,"elapsed_ms":1,"token_amount":"100","sol_amount":"10"},
        ]
        profiles = build_profiles(rows)
        self.assertIn("w1", profiles)
        self.assertNotIn("w2", profiles)
        self.assertAlmostEqual(profiles["w1"]["prior_sell_fraction"], 1/3)

    def test_spearman_inverse(self):
        self.assertAlmostEqual(spearman([1,2,3,4],[4,3,2,1]), -1.0)

    def test_strictly_pre_entry_event_cutoff(self):
        prior_rows = [
            {"status":"successful","mayhem_mode":False,"quote_mint":None,"user":"w","mint":"old","is_buy":True,"elapsed_ms":1,"token_amount":"100","sol_amount":"10"},
            {"status":"successful","mayhem_mode":False,"quote_mint":None,"user":"w","mint":"old","is_buy":False,"elapsed_ms":2,"token_amount":"50","sol_amount":"5"},
        ]
        current_rows = [
            {"status":"successful","mayhem_mode":False,"quote_mint":None,"user":"w","mint":"new","is_buy":True,"elapsed_ms":100,"token_amount":"100","sol_amount":"10"},
            {"status":"successful","mayhem_mode":False,"quote_mint":None,"user":"x","mint":"new","is_buy":True,"elapsed_ms":200,"token_amount":"100","sol_amount":"10"},
        ]
        replay = {"policies":{"adaptive_combined_v3":{"trades":[
            {"mint":"new","entry_ms":200,"status":"resolved","exit_net_pct":1.0,"peak_net_pct":2.0}
        ]}}}
        result = analyse(prior_rows,current_rows,replay)
        row=result["rows"][0]
        self.assertEqual(row["prior_events_before_entry"],1)
        self.assertAlmostEqual(row["known_wallet_buy_sol_share"],1.0)
        self.assertAlmostEqual(row["prior_sell_fraction_buyweighted"],1/3)

    def test_unresolved_is_not_counted_as_loss(self):
        prior_rows=[]
        current_rows=[]
        replay={"policies":{"adaptive_combined_v3":{"trades":[
            {"mint":"a","entry_ms":1,"status":"unresolved","exit_net_pct":None,"peak_net_pct":None},
            {"mint":"b","entry_ms":1,"status":"resolved","exit_net_pct":-2.0,"peak_net_pct":1.0}
        ]}}}
        result=analyse(prior_rows,current_rows,replay)
        self.assertEqual(result["coverage"]["entry_attempts"],2)
        self.assertEqual(result["coverage"]["unresolved"],1)
        self.assertEqual(result["overall_resolved_outcomes"]["losses"],1)


if __name__ == "__main__":
    unittest.main()
