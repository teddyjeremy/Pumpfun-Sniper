import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "analysis" / "archived_tradeevent_metadata_audit.py"
spec = importlib.util.spec_from_file_location("archived_tradeevent_metadata_audit", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

PUMP = mod.PUMP_PROGRAM_ID


class ArchivedTradeEventMetadataAuditTests(unittest.TestCase):
    def test_field_coverage_quote_only_and_raw_instruction_matching(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            rows = [
                {
                    "mint": "MintSol", "signature": "sig-sol", "sol_amount": "100",
                    "quote_amount": "0", "virtual_sol_reserves": "1100",
                    "virtual_token_reserves": "9000", "fee_basis_points": "95",
                    "creator_fee_basis_points": "30", "instruction_name": "TradeEvent",
                    "transaction_index": None,
                },
                {
                    "mint": "MintQuote", "signature": "sig-quote", "sol_amount": "0",
                    "quote_amount": "500", "virtual_sol_reserves": "0",
                    "virtual_token_reserves": "0", "fee_basis_points": "95",
                    "creator_fee_basis_points": "30", "instruction_name": "TradeEvent",
                    "transaction_index": None,
                },
            ]
            (base / "trade_events.jsonl").write_text(
                "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
            )
            raw = {
                "signature": "sig-sol",
                "parsed_instructions": [
                    {"programId": PUMP, "instructionName": "buy_v3"},
                    {"programId": PUMP, "instructionName": "TradeEvent"},
                ],
            }
            (base / "raw_transactions.jsonl").write_text(
                json.dumps(raw) + "\n", encoding="utf-8"
            )
            result = mod.audit_session("fixture", base)
            self.assertEqual(result["trade_event_rows"], 2)
            self.assertEqual(result["field_coverage_pct"]["fee_basis_points"], 100.0)
            self.assertEqual(result["transaction_index_non_null"], 0)
            self.assertEqual(result["quote_only_candidate_rows"], 1)
            self.assertEqual(result["quote_only_mints_without_valid_sol_transition"], 1)
            self.assertEqual(result["matched_trade_event_rows_in_raw_subset"], 1)
            self.assertEqual(result["raw_pump_instruction_variant_counts_selected_subset"], {"buy_v3": 1})


if __name__ == "__main__":
    unittest.main()
