import unittest

from analysis.causal_microstructure_features import (
    causal_z_by_slot, compute_raw_features,
)


class CausalMicrostructureFeatureTests(unittest.TestCase):
    def test_current_window_excludes_future_chain_positions_and_creator(self):
        history = {("m", "c"): [
            {"position":0,"time_ms":1000,"reserve_sol":1000000000,
             "reserve_token":1000,"price":1.0,"amount_lamports":100000000,
             "user":"creator","is_buy":True,"launch_creator":"creator","event_creator":"creator"},
            {"position":1,"time_ms":2000,"reserve_sol":1000000000,
             "reserve_token":1000,"price":1.0,"amount_lamports":200000000,
             "user":"buyer-a","is_buy":True,"launch_creator":None,"event_creator":None},
            {"position":2,"time_ms":3000,"reserve_sol":1000000000,
             "reserve_token":1000,"price":1.0,"amount_lamports":100000000,
             "user":"buyer-b","is_buy":False,"launch_creator":None,"event_creator":None},
            {"position":3,"time_ms":4000,"reserve_sol":1000000000,
             "reserve_token":1000,"price":1.0,"amount_lamports":900000000,
             "user":"future-buyer","is_buy":True,"launch_creator":None,"event_creator":None},
        ]}
        decision = {"mint":"m","as_of_chain_component_id":"c",
                    "as_of_chain_position":2,"launch_creator":"creator"}
        values, diag = compute_raw_features(decision, history)
        self.assertAlmostEqual(values["net_buy_depth"], 0.1)
        self.assertEqual(values["unique_buyer_rate"], 0.2)
        self.assertEqual(diag["window_5s_external_events"], 2)

    def test_same_slot_rows_share_strictly_prior_baseline(self):
        rows = []
        for slot, value in enumerate([float(i) for i in range(25)], start=1):
            rows.append({"decision_id":f"d{slot}","mint":"m",
                         "as_of_slot":slot,"as_of_chain_component_id":"c",
                         "as_of_chain_position":slot,
                         "raw_features":{name:value for name in
                             ("net_buy_depth","buy_acceleration","unique_buyer_rate",
                              "effective_buyers","price_impact","sell_depth")}})
        rows.append({"decision_id":"same-a","mint":"m","as_of_slot":26,
                     "as_of_chain_component_id":"c","as_of_chain_position":26,
                     "raw_features":{name:25.0 for name in
                         ("net_buy_depth","buy_acceleration","unique_buyer_rate",
                          "effective_buyers","price_impact","sell_depth")}})
        rows.append({"decision_id":"same-b","mint":"m","as_of_slot":26,
                     "as_of_chain_component_id":"c","as_of_chain_position":27,
                     "raw_features":{name:26.0 for name in
                         ("net_buy_depth","buy_acceleration","unique_buyer_rate",
                          "effective_buyers","price_impact","sell_depth")}})
        output = causal_z_by_slot(rows, min_prior=20)
        self.assertAlmostEqual(output["same-a"]["causal_z_features"]["net_buy_depth"], 13.0 / (1.4826 * 6.0), places=6)
        self.assertAlmostEqual(output["same-b"]["causal_z_features"]["net_buy_depth"], 14.0 / (1.4826 * 6.0), places=6)
        self.assertEqual(output["same-a"]["coverage"]["net_buy_depth"]["prior_sample_count"], 25)

    def test_insufficient_prior_samples_abstains(self):
        rows = [{"decision_id":"a","as_of_slot":1,"raw_features":{"net_buy_depth":1.0}}]
        result = causal_z_by_slot(rows, min_prior=20)["a"]
        self.assertIsNone(result["causal_z_features"]["net_buy_depth"])
        self.assertEqual(result["coverage"]["net_buy_depth"]["status"],
                         "insufficient_strictly_prior_slots")


if __name__ == "__main__":
    unittest.main()
