import json
import tempfile
import unittest
from pathlib import Path

from analysis.integrated_archive_policy_adapter import build, build_record


class IntegratedArchivePolicyAdapterTests(unittest.TestCase):
    def test_exact_mappings_receipt_times_unknowns_and_z_features(self):
        decision = {
            "decision_id":"d1","mint":"m","session_id":"s","as_of_slot":10,
            "as_of_chain_component_id":"c","as_of_chain_position":1,
            "schema_version":"source-v1",
            "features":{"top_buyer_share":0.4,"unique_external_buyers":4,
                        "recent_5_event_external_buy_count":3,
                        "recent_5_event_external_sell_count":2,
                        "external_net_sol":1.2,"recent_5_event_external_net_sol":0.2,
                        "external_buy_sol":2.0,"external_sell_sol":0.8}
        }
        wallet={"launch_creator_prior_launch_count":2,
                "wallet_prior_other_mint_history_coverage":0.5}
        chain={"post_virtual_sol_reserves":1_000_000_000,
               "post_virtual_token_reserves":123456}
        trade={"received_at":"2026-12-27T17:56:44.320Z"}
        launch={"notification_received_at":"2026-12-27T17:56:38.389Z",
                "timestamp_basis":"local_confirmed_notification_receipt"}
        micro={"causal_z_features":{"net_buy_depth":0.5},
               "coverage":{"net_buy_depth":{"status":"complete"}}}
        names={"decisions":"d","wallets":"w","chain_states":"s","trade_events":"t",
               "launches":"l","microstructure":"m"}
        row=build_record(decision,1,(1,wallet),(1,chain),(1,trade),(1,launch),(1,micro),names)
        self.assertAlmostEqual(row["market_features"]["normalized_external_net_sol_flow"]["value"],1.2)
        self.assertEqual(row["launch_age_ms"],5931)
        self.assertEqual(row["causal_z_features"]["net_buy_depth"]["value"],0.5)
        self.assertIsNone(row["market_features"]["market_cap_usd"]["value"])
        self.assertFalse(row["historical_policy_decision_performed"])

    def test_reserve_state_join_includes_mint_component_and_position(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            paths={name:root/f"{name}.jsonl" for name in
                   ("decisions","wallets","states","trades","launches","micro")}
            paths["decisions"].write_text(json.dumps({
                "decision_id":"d1","mint":"mint-A","session_id":"s",
                "as_of_chain_component_id":"shared-component",
                "as_of_chain_position":0,"features":{}})+"\n")
            paths["wallets"].write_text(json.dumps({"decision_id":"d1"})+"\n")
            paths["states"].write_text("\n".join(json.dumps(row) for row in [
                {"mint":"mint-B","chain_component_id":"shared-component",
                 "chain_position":0,"post_virtual_sol_reserves":111},
                {"mint":"mint-A","chain_component_id":"shared-component",
                 "chain_position":0,"post_virtual_sol_reserves":222}])+"\n")
            paths["trades"].write_text("")
            paths["launches"].write_text("")
            paths["micro"].write_text("")
            out,summary=root/"mapped.jsonl",root/"summary.json"
            result=build(paths["decisions"],paths["wallets"],paths["states"],
                         paths["trades"],paths["launches"],paths["micro"],out,summary)
            mapped=json.loads(out.read_text())
            self.assertEqual(mapped["market_features"]["quote_reserve_raw"]["value"],"222")
            self.assertEqual(result["counts"]["chain_state_joined"],1)

    def test_wallet_source_diagnostics_preserve_raw_fields_and_nulls(self):
        decision={"decision_id":"d-wallet","mint":"m","features":{}}
        wallet={"schema_version":"pumpfun-wallet-asof-context-v1",
                "status":"pass","history_basis":"strictly_lower_slot_only",
                "same_slot_activity":"excluded_order_ambiguous",
                "external_wallet_count":4,"indexed_external_wallet_count":3,
                "wallet_prior_history_coverage":0.5,
                "share_prior_other_mint_sell_heavy_among_cross_mint_history_wallets":None,
                "launch_creator_prior_launch_count":2,
                "limitations":["no history is not proof of new wallet"]}
        names={"decisions":"decisions.jsonl","wallets":"wallets.jsonl",
               "chain_states":"states.jsonl","trade_events":"trades.jsonl",
               "launches":"launches.jsonl","microstructure":"micro.jsonl"}
        row=build_record(decision,1,(7,wallet),None,None,None,None,None,names)
        diagnostics=row["wallet_source_diagnostics"]
        self.assertEqual(diagnostics["external_wallet_count"]["value"],4)
        self.assertEqual(diagnostics["indexed_external_wallet_count"]["value"],3)
        self.assertIsNone(diagnostics[
            "share_prior_other_mint_sell_heavy_among_cross_mint_history_wallets"]["value"])
        self.assertEqual(row["wallet_source_metadata"]["history_basis"],
                         "strictly_lower_slot_only")
        self.assertEqual(row["wallet_features"]["creator_prior_launch_count"]["value"],2)

    def test_missing_join_rows_remain_unknown(self):
        row=build_record({"decision_id":"d2","mint":"m","features":{}},1,
                         None,None,None,None,None,
                         {"decisions":"d","wallets":"w","chain_states":"s",
                          "trade_events":"t","launches":"l","microstructure":"m"})
        self.assertIsNone(row["decision_as_of_ms"])
        self.assertIsNone(row["causal_z_features"]["net_buy_depth"]["value"])

    def test_batch_join_and_summary(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            paths={name:root/f"{name}.jsonl" for name in
                   ("decisions","wallets","states","trades","launches","micro")}
            paths["decisions"].write_text(json.dumps({
                "decision_id":"d1","mint":"m","session_id":"s",
                "as_of_chain_component_id":"c","as_of_chain_position":0,
                "as_of_signature":"sig","as_of_instruction_index":1,
                "as_of_inner_instruction_index":2,
                "features":{"top_buyer_share":0.25,"external_net_sol":0.1,
                            "recent_5_event_external_net_sol":0.05}})+"\n")
            paths["wallets"].write_text(json.dumps({
                "decision_id":"d1","launch_creator_prior_launch_count":1,
                "wallet_prior_other_mint_history_coverage":0.0})+"\n")
            paths["states"].write_text(json.dumps({
                "mint":"m","chain_component_id":"c","chain_position":0,
                "signature":"sig","instruction_index":1,"inner_instruction_index":2,
                "post_virtual_sol_reserves":1_000_000_000,
                "post_virtual_token_reserves":20})+"\n")
            paths["trades"].write_text(json.dumps({
                "mint":"m","signature":"sig","instruction_index":1,
                "inner_instruction_index":2,"received_at":"2026-01-01T00:00:10Z"})+"\n")
            paths["launches"].write_text(json.dumps({
                "mint":"m","notification_received_at":"2026-01-01T00:00:00Z",
                "timestamp_basis":"local_confirmed_notification_receipt"})+"\n")
            paths["micro"].write_text(json.dumps({
                "decision_id":"d1","causal_z_features":{"net_buy_depth":0.5},
                "coverage":{"net_buy_depth":{"status":"complete"}}})+"\n")
            out,summary=root/"mapped.jsonl",root/"summary.json"
            result=build(paths["decisions"],paths["wallets"],paths["states"],
                         paths["trades"],paths["launches"],paths["micro"],out,summary)
            self.assertEqual(result["decision_count"],1)
            mapped=json.loads(out.read_text())
            self.assertEqual(mapped["causal_z_features"]["net_buy_depth"]["value"],0.5)
            self.assertEqual(mapped["decision_authorization"],"not_evaluated")


if __name__ == "__main__":
    unittest.main()
