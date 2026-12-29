import unittest

from analysis.pump_sdk_quote_reconciliation_readiness_audit import (
    NATIVE_SOL_QUOTE_MINT, audit_quote_readiness,
)


class PumpSdkQuoteReadinessAuditTests(unittest.TestCase):
    def setUp(self):
        self.event = {
            "signature": "sig-1", "mint": "mint-1", "slot": 100,
            "quote_mint": NATIVE_SOL_QUOTE_MINT,
            "instruction_index": 2, "inner_instruction_index": 4,
            "sol_amount": "1000", "token_amount": "5000",
            "is_buy": True, "fee": "10", "creator_fee": "3",
            "fee_basis_points": "95", "creator_fee_basis_points": "30",
        }
        self.raw = {
            "signature": "sig-1", "slot": 100,
            "parsed_instructions": [{
                "programId": "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P",
                "instructionName": "TradeEvent",
                "instructionIndex": 2, "innerInstructionIndex": 4,
                "decoded": {"args": {
                    "mint": "mint-1", "sol_amount": "1000",
                    "token_amount": "5000", "is_buy": True,
                    "fee": "10", "creator_fee": "3",
                }},
            }],
            "transaction": {"blockTime": None, "transactionIndex": None},
        }

    def test_exact_signature_and_event_instruction_lineage(self):
        result = audit_quote_readiness([self.event], [self.raw])
        self.assertEqual(result["raw_matched_trade_signatures"], 1)
        self.assertEqual(result["exact_trade_event_instruction_matches"], 1)
        self.assertEqual(result["exact_core_event_payload_matches"], 1)

    def test_rejects_mismatched_trade_event_payload(self):
        bad = {**self.raw, "parsed_instructions": [{
            **self.raw["parsed_instructions"][0],
            "decoded": {"args": {
                **self.raw["parsed_instructions"][0]["decoded"]["args"],
                "sol_amount": "999",
            }},
        }]}
        result = audit_quote_readiness([self.event], [bad])
        self.assertEqual(result["exact_trade_event_instruction_matches"], 1)
        self.assertEqual(result["exact_core_event_payload_matches"], 0)

    def test_reports_native_sol_quote_mint_separately(self):
        result = audit_quote_readiness([self.event], [self.raw])
        self.assertEqual(result["native_sol_system_program_quote_mint_rows"], 1)
        self.assertEqual(result["native_sol_system_program_quote_mint_pct"], 100.0)

    def test_does_not_invent_missing_transaction_metadata(self):
        result = audit_quote_readiness([self.event], [self.raw])
        self.assertEqual(result["raw_transaction_metadata_non_null_rows"]["block_time"], 0)
        self.assertEqual(result["raw_transaction_metadata_non_null_rows"]["compute_units_consumed"], 0)


if __name__ == "__main__":
    unittest.main()
