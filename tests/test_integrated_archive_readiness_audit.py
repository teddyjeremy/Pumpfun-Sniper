import json
import tempfile
import unittest
from pathlib import Path

from analysis.integrated_archive_readiness_audit import audit_decision, run_audit


class IntegratedArchiveReadinessAuditTests(unittest.TestCase):
    def test_missing_archive_fields_remain_missing_not_zero(self):
        row = audit_decision({
            "decision_id": "d1", "mint": "mint1", "session_id": "session5",
            "schema_version": "pumpfun-chain-paired-example-v1",
            "features": {"market_cap_usd": 7500.0, "external_net_sol": 0.5,
                         "unique_external_buyers": 3},
        }, {})
        self.assertEqual(row["market_snapshot_v1"]["status"], "partial")
        self.assertNotIn("market_cap_usd", row["market_snapshot_v1"]["missing"])
        self.assertIn("market_cap_usd", row["market_snapshot_v1"]["present"])
        self.assertEqual(row["wallet_snapshot_v1"]["status"], "unknown")
        self.assertEqual(row["causal_z_features"]["status"], "unknown")
        self.assertEqual(row["decision_authorization"], "not_evaluated")
        self.assertFalse(row["historical_policy_decision_performed"])
        self.assertEqual(row["market_source_diagnostics"]["status"], "unknown")
        self.assertEqual(row["wallet_source_diagnostics"]["status"], "unknown")

    def test_causal_microstructure_join_removes_false_missing_z_report(self):
        decision = {"decision_id":"d1","mint":"m1","features":{}}
        micro = {"decision_id":"d1","schema_version":"pumpfun-causal-microstructure-v1",
                 "causal_z_features":{
                     "net_buy_depth":0.2,"buy_acceleration":0.3,
                     "unique_buyer_rate":-0.1,"effective_buyers":0.5,
                     "price_impact":0.4,"sell_depth":-0.2},
                 "coverage":{name:{"status":"complete","prior_sample_count":25}
                             for name in ("net_buy_depth","buy_acceleration",
                                          "unique_buyer_rate","effective_buyers",
                                          "price_impact","sell_depth")}}
        row = audit_decision(decision, {}, micro)
        self.assertEqual(row["causal_z_features"]["status"], "complete")
        self.assertNotIn("causal_z_features", row["missing_required_evidence"])
        self.assertTrue(row["microstructure_joined"])

    def test_wallet_and_microstructure_rows_match_by_decision_id(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            decisions = root / "decisions.jsonl"
            wallets = root / "wallets.jsonl"
            micro = root / "micro.jsonl"
            output = root / "audit.jsonl"
            summary = root / "summary.json"
            decisions.write_text(json.dumps({
                "decision_id":"d1","mint":"m1","features":{},
                "schema_version":"paired-v1"})+"\n")
            wallets.write_text(json.dumps({
                "decision_id":"d1","schema_version":"pumpfun-wallet-asof-context-v1",
                "history_basis":"strictly_lower_slot_only"})+"\n")
            micro.write_text(
                json.dumps({
                    "decision_id":"d1","schema_version":"pumpfun-causal-microstructure-v1",
                    "causal_z_features":{
                        "net_buy_depth":1.0,"buy_acceleration":1.0,
                        "unique_buyer_rate":-1.0,"effective_buyers":-1.0,
                        "price_impact":1.0,"sell_depth":-1.0},
                    "coverage":{name:{"status":"complete"} for name in
                        ("net_buy_depth","buy_acceleration","unique_buyer_rate",
                         "effective_buyers","price_impact","sell_depth")}})+"\n"
                + json.dumps({"decision_id":"orphan","schema_version":"pumpfun-causal-microstructure-v1"})+"\n"
            )
            result=run_audit(decisions,wallets,output,summary,micro)
            record=json.loads(output.read_text().strip())
            self.assertEqual(result["wallet_context_match_count"],1)
            self.assertEqual(result["microstructure_match_count"],1)
            self.assertEqual(result["source_feature_field_counts"], {})
            self.assertEqual(result["wallet_context_field_counts"], {
                "decision_id": 1, "history_basis": 1, "schema_version": 1})
            self.assertEqual(record["available_wallet_context_fields"],
                             ["decision_id", "history_basis", "schema_version"])
            self.assertEqual(record["causal_z_features"]["status"],"complete")
            self.assertEqual(record["wallet_snapshot_v1"]["status"],"unknown")
            self.assertEqual(result["historical_policy_decisions_performed"],0)
            self.assertEqual(result["market_source_diagnostics_status_counts"], {"unknown": 1})
            self.assertEqual(result["wallet_source_diagnostics_status_counts"], {"unknown": 1})

    def test_wallet_source_diagnostics_preserve_strict_prior_slot_contract(self):
        decision = {
            "decision_id": "d1", "mint": "m1", "as_of_slot": 100,
        }
        wallet = {
            "schema_version": "pumpfun-wallet-asof-context-v1",
            "decision_id": "d1", "mint": "m1", "as_of_slot": 99,
            "history_basis": "strictly_lower_slot_only",
            "same_slot_activity": "excluded_order_ambiguous",
            "external_wallet_count": 4,
            "indexed_external_wallet_count": 3,
            "wallet_prior_history_coverage": 0.5,
            "wallet_prior_other_mint_history_coverage": 0.25,
            "share_prior_multi_other_mint_among_history_wallets": 0.2,
            "share_prior_other_mint_sell_heavy_among_cross_mint_history_wallets": 0.3,
            "share_prior_other_mint_creator_role_among_cross_mint_history_wallets": None,
            "top_indexed_wallet_prior_other_mint_volume_share": 0.7,
            "launch_creator_prior_launch_count": 2,
            "launch_creator_prior_launch_mints": 2,
            "launch_creator_prior_other_mint_trade_events": 5,
        }
        row = audit_decision(decision, wallet)
        diagnostics = row["wallet_source_diagnostics"]
        self.assertEqual(diagnostics["status"], "available")
        self.assertEqual(diagnostics["history_basis"], "strictly_lower_slot_only")
        self.assertEqual(diagnostics["creator_history"]["prior_launch_count"], 2)
        self.assertEqual(
            diagnostics["external_wallet_behaviour"]["top_indexed_wallet_other_mint_volume_share"],
            0.7)
        self.assertIn("known_sniper_buy_share", diagnostics["unavailable_contract_features"])
        self.assertEqual(row["wallet_snapshot_v1"]["status"], "unknown")

    def test_market_source_diagnostics_are_joined_to_each_exact_decision(self):
        decision = {
            "schema_version": "pumpfun-chain-paired-example-v1",
            "feature_schema_version": 1,
            "decision_id": "d1", "mint": "m1", "as_of_slot": 100,
            "feature_basis": "exact_linear_reserve_chain_order",
            "entry_state_post_reserves": [10_000_000_000, 1_000_000_000],
            "features": {
                "external_buy_sol": 1.0, "external_sell_sol": 0.2,
                "external_net_sol": 0.8, "recent_5_event_external_net_sol": 0.3,
                "recent_5_event_external_buy_count": 3,
                "recent_5_event_external_sell_count": 2,
                "recent_5_event_external_count": 5,
                "unique_external_buyers": 4, "top_buyer_share": 0.5,
                "launch_creator_net_sell_sol": 0.0,
                "reserve_spot_price_change": 0.12, "chain_events_seen": 8,
            },
        }
        row = audit_decision(decision, {})
        diagnostics = row["market_source_diagnostics"]
        self.assertEqual(diagnostics["status"], "available")
        self.assertEqual(diagnostics["decision_id"], "d1")
        self.assertEqual(diagnostics["observed"]["external_net_sol_cumulative"], 0.8)
        self.assertIn("market_cap_usd", diagnostics["unavailable_contract_features"])
        self.assertEqual(row["market_snapshot_v1"]["status"], "partial")

    def test_duplicate_wallet_decision_ids_fail_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"wallets.jsonl"
            path.write_text('{"decision_id":"d1"}\n{"decision_id":"d1"}\n')
            from analysis.integrated_archive_readiness_audit import index_wallets
            with self.assertRaises(ValueError):
                index_wallets(path)



    def test_security_source_diagnostics_reject_future_record_in_audit(self):
        from analysis.security_evidence_contract import REQUIRED_CHECKS
        mint = "Mint111111111111111111111111111111111"
        checks = {name: {"status": "pass", "observed_at": "2026-12-29T10:00:00Z",
                         "observed_slot": 101,
                         "source": {"provider": "fixture", "method": "fixture",
                                    "account": "Account1111111111111111111111111111111",
                                    "program_id": "Program111111111111111111111111111111"},
                         "evidence": {"decoded": True}}
                  for name in REQUIRED_CHECKS}
        security = {"schema_version": "pumpfun-security-evidence-v1",
                    "mint": mint, "observed_at": "2026-12-29T10:00:00Z",
                    "observed_slot": 101, "policy_version": "test-v1",
                    "checks": checks}
        row = audit_decision({"decision_id": "d1", "mint": mint, "as_of_slot": 100},
                             {}, security_records={mint: [security]})
        self.assertEqual(row["security_source_diagnostics"]["status"], "rejected_future_evidence")
        self.assertEqual(row["decision_authorization"], "not_evaluated")

    def test_security_source_diagnostics_keep_prior_record_unknown(self):
        from analysis.security_evidence_contract import REQUIRED_CHECKS
        mint = "Mint111111111111111111111111111111111"
        checks = {name: {"status": "pass", "observed_at": "2026-12-29T10:00:00Z",
                         "observed_slot": 99,
                         "source": {"provider": "fixture", "method": "fixture",
                                    "account": "Account1111111111111111111111111111111",
                                    "program_id": "Program111111111111111111111111111111"},
                         "evidence": {"decoded": True}}
                  for name in REQUIRED_CHECKS}
        security = {"schema_version": "pumpfun-security-evidence-v1",
                    "mint": mint, "observed_at": "2026-12-29T10:00:00Z",
                    "observed_slot": 99, "policy_version": "test-v1",
                    "checks": checks}
        row = audit_decision({"decision_id": "d1", "mint": mint, "as_of_slot": 100},
                             {}, security_records={mint: [security]})
        self.assertEqual(row["security_source_diagnostics"]["status"], "unknown")
        self.assertIn("security_freshness_policy_not_configured",
                      row["security_source_diagnostics"]["reason_codes"])

    def test_run_audit_loads_security_jsonl_and_counts_statuses(self):
        from analysis.security_evidence_contract import REQUIRED_CHECKS
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            mint = "Mint111111111111111111111111111111111"
            decisions, wallets = root / "decisions.jsonl", root / "wallets.jsonl"
            security, output, summary = root / "security.jsonl", root / "audit.jsonl", root / "summary.json"
            decisions.write_text(json.dumps({"decision_id": "d1", "mint": mint,
                                             "as_of_slot": 100, "features": {}}) + "\n")
            wallets.write_text(json.dumps({"decision_id": "d1"}) + "\n")
            checks = {name: {"status": "pass", "observed_at": "2026-12-29T10:00:00Z",
                             "observed_slot": 101,
                             "source": {"provider": "fixture", "method": "fixture",
                                        "account": "Account1111111111111111111111111111111",
                                        "program_id": "Program111111111111111111111111111111"},
                             "evidence": {"decoded": True}}
                      for name in REQUIRED_CHECKS}
            security.write_text(json.dumps({"schema_version": "pumpfun-security-evidence-v1",
                                            "mint": mint, "observed_at": "2026-12-29T10:00:00Z",
                                            "observed_slot": 101, "policy_version": "test-v1",
                                            "checks": checks}) + "\n")
            result = run_audit(decisions, wallets, output, summary, security_path=security)
            row = json.loads(output.read_text().strip())
            self.assertEqual(row["security_source_diagnostics"]["status"], "rejected_future_evidence")
            self.assertEqual(result["security_source_diagnostics_status_counts"],
                             {"rejected_future_evidence": 1})


    def test_run_audit_joins_exact_entry_trade_fee_and_counts_coverage(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            mint = "Mint111111111111111111111111111111111"
            decisions, wallets = root / "decisions.jsonl", root / "wallets.jsonl"
            trades, output, summary = root / "trades.jsonl", root / "audit.jsonl", root / "summary.json"
            decisions.write_text(json.dumps({
                "decision_id": "d1", "mint": mint, "as_of_slot": 100,
                "as_of_signature": "sig1", "as_of_instruction_index": 2,
                "as_of_inner_instruction_index": 0, "features": {}}) + "\n")
            wallets.write_text(json.dumps({"decision_id": "d1"}) + "\n")
            trades.write_text(json.dumps({
                "mint": mint, "signature": "sig1", "instruction_index": 2,
                "inner_instruction_index": 0, "slot": 100,
                "transaction_fee_lamports": 5000,
                "schema_version": "pumpfun-trade-event-v1"}) + "\n")
            result = run_audit(decisions, wallets, output, summary,
                               trade_events_path=trades)
            row = json.loads(output.read_text().strip())
            self.assertEqual(row["decision_event_fee_diagnostics"]["status"],
                             "decision_event_fee_available")
            self.assertEqual(row["decision_event_fee_diagnostics"]["decision_event_transaction_fee_lamports"],
                             5000)
            self.assertIsNone(row["decision_event_fee_diagnostics"]["round_trip_network_fee_lamports"])
            self.assertEqual(result["decision_event_fee_status_counts"],
                             {"decision_event_fee_available": 1})

    def test_run_audit_reports_prior_fee_environment_without_authorizing_execution(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            mint = "Mint111111111111111111111111111111111"
            decisions, wallets = root / "decisions.jsonl", root / "wallets.jsonl"
            trades, output, summary = root / "trades.jsonl", root / "audit.jsonl", root / "summary.json"
            decisions.write_text(json.dumps({
                "decision_id": "d1", "mint": mint, "as_of_slot": 100,
                "as_of_signature": "sig-current", "as_of_instruction_index": 2,
                "as_of_inner_instruction_index": 0, "stake_lamports": 1_000_000,
                "features": {}}) + "\\n")
            wallets.write_text(json.dumps({"decision_id": "d1"}) + "\\n")
            prior = [
                {"mint": "other-mint-" + str(i), "signature": "sig-" + str(i),
                 "instruction_index": 1, "inner_instruction_index": 0,
                 "slot": i, "transaction_fee_lamports": i * 100}
                for i in range(1, 6)
            ]
            current = {
                "mint": mint, "signature": "sig-current", "instruction_index": 2,
                "inner_instruction_index": 0, "slot": 100,
                "transaction_fee_lamports": 5000,
            }
            trades.write_text("".join(json.dumps(row) + "\\n" for row in prior + [current]))
            result = run_audit(decisions, wallets, output, summary, trade_events_path=trades)
            row = json.loads(output.read_text().strip())
            diagnostics = row["prior_fee_environment_diagnostics"]
            self.assertEqual(diagnostics["status"], "prior_fee_environment_available")
            self.assertEqual(diagnostics["prior_transaction_fee_p50_lamports"], 300)
            self.assertEqual(diagnostics["prior_transaction_fee_p90_lamports"], 500)
            self.assertFalse(diagnostics["strategy_order_fee_estimate"])
            self.assertFalse(diagnostics["execution_cost_evidence_complete"])
            self.assertFalse(diagnostics["entry_authorization"])
            self.assertEqual(result["prior_fee_environment_status_counts"],
                             {"prior_fee_environment_available": 1})
            self.assertEqual(result["prior_fee_environment_index"]["unique_signatures_with_valid_fee"], 6)

    def test_run_audit_does_not_join_nearby_or_mismatched_trade_event(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            mint = "Mint111111111111111111111111111111111"
            decisions, wallets = root / "decisions.jsonl", root / "wallets.jsonl"
            trades, output, summary = root / "trades.jsonl", root / "audit.jsonl", root / "summary.json"
            decisions.write_text(json.dumps({
                "decision_id": "d1", "mint": mint, "as_of_slot": 100,
                "as_of_signature": "sig1", "as_of_instruction_index": 2,
                "as_of_inner_instruction_index": 0, "features": {}}) + "\n")
            wallets.write_text(json.dumps({"decision_id": "d1"}) + "\n")
            trades.write_text(json.dumps({
                "mint": mint, "signature": "sig1", "instruction_index": 2,
                "inner_instruction_index": 1, "slot": 100,
                "transaction_fee_lamports": 5000}) + "\n")
            run_audit(decisions, wallets, output, summary, trade_events_path=trades)
            row = json.loads(output.read_text().strip())
            self.assertEqual(row["decision_event_fee_diagnostics"]["reason_codes"],
                             ["exact_decision_trade_event_missing"])

if __name__ == "__main__":
    unittest.main()
