import unittest

from analysis.dynamic_strategy_execution_source_adapter import classify_decision_event_transaction_fee


DECISION = {
    "decision_id": "d1", "mint": "Mint111111111111111111111111111111111",
    "as_of_signature": "sig1", "as_of_instruction_index": 2,
    "as_of_inner_instruction_index": 0, "as_of_slot": 100,
}
EVENT = {
    "mint": DECISION["mint"], "signature": "sig1",
    "instruction_index": 2, "inner_instruction_index": 0,
    "slot": 100, "transaction_fee_lamports": 5000,
    "schema_version": "pumpfun-trade-event-v1",
}


class EntryTransactionFeeSourceTests(unittest.TestCase):
    def test_exact_event_fee_is_available_without_claiming_round_trip_cost(self):
        result = classify_decision_event_transaction_fee(DECISION, EVENT)
        self.assertEqual(result["status"], "decision_event_fee_available")
        self.assertEqual(result["decision_event_transaction_fee_lamports"], 5000)
        self.assertIsNone(result["round_trip_network_fee_lamports"])
        self.assertFalse(result["execution_cost_evidence_complete"])

    def test_missing_fee_remains_unknown(self):
        event = dict(EVENT)
        event.pop("transaction_fee_lamports")
        result = classify_decision_event_transaction_fee(DECISION, event)
        self.assertEqual(result["reason_codes"],
                         ["decision_event_transaction_fee_missing_or_invalid"])

    def test_future_event_is_rejected(self):
        event = {**EVENT, "slot": 101}
        result = classify_decision_event_transaction_fee(DECISION, event)
        self.assertEqual(result["status"], "rejected_future_evidence")

    def test_identity_mismatch_is_rejected(self):
        event = {**EVENT, "signature": "other"}
        result = classify_decision_event_transaction_fee(DECISION, event)
        self.assertEqual(result["reason_codes"],
                         ["decision_trade_event_signature_mismatch"])

    def test_non_integer_fee_is_not_coerced(self):
        event = {**EVENT, "transaction_fee_lamports": "5000"}
        result = classify_decision_event_transaction_fee(DECISION, event)
        self.assertEqual(result["reason_codes"],
                         ["decision_event_transaction_fee_missing_or_invalid"])

    def test_event_slot_must_exactly_match_decision(self):
        event = {**EVENT, "slot": 99}
        result = classify_decision_event_transaction_fee(DECISION, event)
        self.assertEqual(result["reason_codes"],
                         ["decision_trade_event_slot_not_exactly_bound"])


if __name__ == "__main__":
    unittest.main()
