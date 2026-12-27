import json
import tempfile
import unittest
from pathlib import Path

from analysis.parsed_stream_metadata_coverage_audit import audit


class ParsedStreamMetadataAuditTests(unittest.TestCase):
    def test_reports_transaction_index_and_raw_fee_join_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trades = root / "trade_events.jsonl"
            raw = root / "raw_transactions.jsonl"
            reserve = root / "reserve_summary.json"
            trade_rows = [
                {"signature": "sig-a", "slot": 10, "transaction_index": None,
                 "instruction_index": 2, "inner_instruction_index": 4,
                 "elapsed_ms": 100, "received_at": "t", "timestamp_basis": "local",
                 "fee_basis_points": 100, "creator_fee_basis_points": 50,
                 "transaction_fee_lamports": 5000, "transaction_fee_payer": "payer-a",
                 "transaction_compute_units_consumed": None, "block_time": None},
                {"signature": "sig-b", "slot": 10, "transaction_index": None,
                 "instruction_index": 3, "inner_instruction_index": 1,
                 "elapsed_ms": 200, "received_at": "t", "timestamp_basis": "local",
                 "fee_basis_points": 100, "creator_fee_basis_points": 50},
                {"signature": "sig-c", "slot": 11, "transaction_index": 7,
                 "instruction_index": 1, "inner_instruction_index": 0,
                 "elapsed_ms": 300, "received_at": "t", "timestamp_basis": "chain",
                 "fee_basis_points": 100, "creator_fee_basis_points": 50},
            ]
            trades.write_text("".join(json.dumps(x) + "\n" for x in trade_rows))
            raw_rows = [
                {"signature": "sig-a", "slot": 10, "block_time": None,
                 "facts": {"fee_lamports": 5000, "fee_payer": "payer-a",
                           "compute_units_consumed": None, "pre_balances": [], "post_balances": []}},
                {"signature": "sig-x", "slot": 10, "block_time": None,
                 "facts": {"fee_lamports": 6000, "fee_payer": "payer-x"}},
            ]
            raw.write_text("".join(json.dumps(x) + "\n" for x in raw_rows))
            reserve.write_text(json.dumps({"tolerance_sensitivity": [{
                "tolerance_base_units": 0, "same_slot_cross_signature_edges": 1,
                "receipt_time_inversions": 0
            }]}))
            result = audit(trades, raw, reserve)
            self.assertEqual(result["trade_events"]["rows"], 3)
            self.assertEqual(result["trade_events"]["coverage_pct"]["transaction_index"], 33.33)
            self.assertEqual(result["trade_events"]["coverage_pct"]["instruction_index"], 100.0)
            self.assertEqual(result["raw_transactions"]["coverage_pct"]["fee_lamports"], 100.0)
            self.assertEqual(result["raw_transactions"]["coverage_pct"]["block_time"], 0.0)
            self.assertEqual(result["trade_signature_join"]["matched_signatures"], 1)
            self.assertEqual(result["trade_signature_join"]["coverage_pct"], 33.33)
            self.assertEqual(result["trade_signature_join"]["matched_with_fee"], 1)
            signature_coverage = result["trade_events"]["signature_level_metadata"]
            self.assertEqual(signature_coverage["unique_signatures"], 3)
            self.assertEqual(signature_coverage["non_null_any"]["transaction_fee_lamports"], 1)
            self.assertEqual(signature_coverage["non_null_all"]["transaction_fee_lamports"], 1)
            self.assertEqual(signature_coverage["conflicting_values"]["transaction_fee_lamports"], 0)
            self.assertEqual(result["reserve_chain_zero_tolerance"]["same_slot_cross_signature_edges"], 1)


if __name__ == "__main__":
    unittest.main()
