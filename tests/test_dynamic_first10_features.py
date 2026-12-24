import json, tempfile, unittest
from pathlib import Path
from analysis.dynamic_first10_features import compute_features

class First10FeatureTests(unittest.TestCase):
    def rows(self):
        return [
            {"ms":100,"sol":1.0,"token":10,"slot":1,"wallet":"a","creator":"c","is_creator":False,"buy":True,"chain_id":"x","chain_pos":0,"x":31,"y":990},
            {"ms":200,"sol":0.5,"token":5,"slot":1,"wallet":"b","creator":"c","is_creator":False,"buy":True,"chain_id":"x","chain_pos":1,"x":31.5,"y":985},
            {"ms":300,"sol":0.2,"token":2,"slot":2,"wallet":"c","creator":"c","is_creator":True,"buy":False,"chain_id":"x","chain_pos":2,"x":31.3,"y":987},
            {"ms":700,"sol":0.25,"token":2,"slot":2,"wallet":"a","creator":"c","is_creator":False,"buy":False,"chain_id":None,"chain_pos":None,"x":31,"y":989},
        ]

    def test_snapshot_excludes_future_events(self):
        x=compute_features(self.rows(),250)
        self.assertEqual(x["counts"]["events"],2)
        self.assertAlmostEqual(x["buy_depth"],1.5/30)
        self.assertEqual(x["sell_depth"],0)

    def test_creator_flow_is_separate(self):
        x=compute_features(self.rows(),500)
        self.assertAlmostEqual(x["creator_net_sell"],0.2/30)

    def test_disconnected_event_not_used_for_price_chain(self):
        x=compute_features(self.rows(),1000)
        self.assertAlmostEqual(x["price_impact"],(31.3/987)/(31/990)-1)
        self.assertEqual(x["counts"]["connected_events"],3)

    def test_buyer_fingerprints_are_stable_hashes(self):
        x=compute_features(self.rows(),1000)
        self.assertEqual(len(x["wallet_fingerprints"]),2)
        self.assertTrue(all(len(v)==64 for v in x["wallet_fingerprints"]))

    def test_wallet_recurrence_counts_only_prior_launch_wallets(self):
        x=compute_features(self.rows(),1000,recurrence={"a","prior-wallet"})
        self.assertEqual(x["wallet_recurrence"],1)

    def test_same_slot_breadth_requires_chain_link(self):
        x=compute_features(self.rows(),1000)
        self.assertEqual(x["same_slot_buyer_breadth"],2)
        self.assertTrue(x["quality"]["same_slot_breadth_is_lower_bound"])

if __name__ == "__main__": unittest.main()
