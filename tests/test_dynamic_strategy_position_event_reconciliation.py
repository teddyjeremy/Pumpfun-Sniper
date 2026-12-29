import unittest
from unittest.mock import patch

from analysis import dynamic_strategy_position_event_evidence as evidence_contract
from analysis.dynamic_strategy_position_event_reconciliation import reconcile_position_accounting_evidence

from analysis.dynamic_strategy_position_event_reconciliation import (
    reconcile_position_event_stream,
)


class PositionEventReconciliationTests(unittest.TestCase):
    def event(self, event_id, event_type, *, slot, tx=0, instruction=0,
              inner=0, event_index=0, token=100, quote=50):
        return {
            "position_id": "position-a",
            "provider_id": "accounting-fixture",
            "provider_version": "1",
            "event_id": event_id,
            "event_type": event_type,
            "signature": "signature-" + event_id,
            "slot": slot,
            "transaction_index": tx,
            "instruction_index": instruction,
            "inner_instruction_index": inner,
            "event_index": event_index,
            "token_amount_raw": token,
            "quote_amount_raw": quote,
        }

    def test_partial_fills_and_partial_closes_reconcile_cumulatively(self):
        events = [
            self.event("fill-2", "fill", slot=10, tx=1, token=70, quote=35),
            self.event("close-1", "close", slot=11, tx=0, token=40, quote=18),
            self.event("fill-1", "fill", slot=10, tx=0, token=100, quote=50),
            self.event("close-2", "close", slot=12, tx=0, token=130, quote=58),
        ]
        result = reconcile_position_event_stream(events, position_id="position-a")
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["filled_token_amount_raw"], 170)
        self.assertEqual(result["closed_token_amount_raw"], 170)
        self.assertEqual(result["remaining_token_amount_raw"], 0)
        self.assertEqual(result["quote_spent_raw"], 85)
        self.assertEqual(result["quote_received_raw"], 76)
        self.assertEqual(result["position_status"], "closed")

    def test_partial_close_keeps_remaining_exposure_open(self):
        events = [
            self.event("fill", "fill", slot=10, token=1000, quote=500),
            self.event("close", "close", slot=11, token=250, quote=120),
        ]
        result = reconcile_position_event_stream(events, position_id="position-a")
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["remaining_token_amount_raw"], 750)
        self.assertEqual(result["position_status"], "open")

    def test_input_arrival_order_does_not_override_execution_order(self):
        close = self.event("close", "close", slot=11, token=100, quote=45)
        fill = self.event("fill", "fill", slot=10, token=100, quote=50)
        result = reconcile_position_event_stream([close, fill], position_id="position-a")
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["remaining_token_amount_raw"], 0)

    def test_close_before_any_fill_is_rejected(self):
        events = [
            self.event("close-first", "close", slot=10, token=1, quote=1),
            self.event("fill-later", "fill", slot=11, token=100, quote=50),
        ]
        result = reconcile_position_event_stream(events, position_id="position-a")
        self.assertEqual(result["reason"], "close_exceeds_confirmed_exposure")

    def test_duplicate_event_id_is_rejected(self):
        first = self.event("same", "fill", slot=10)
        second = self.event("same", "close", slot=11, token=1, quote=1)
        result = reconcile_position_event_stream([first, second], position_id="position-a")
        self.assertEqual(result["reason"], "duplicate_event_id")

    def test_duplicate_execution_coordinate_is_rejected(self):
        first = self.event("one", "fill", slot=10)
        second = self.event("two", "fill", slot=10)
        result = reconcile_position_event_stream([first, second], position_id="position-a")
        self.assertEqual(result["reason"], "ambiguous_execution_order")

    def test_missing_execution_coordinate_abstains(self):
        event = self.event("one", "fill", slot=10)
        del event["transaction_index"]
        result = reconcile_position_event_stream([event], position_id="position-a")
        self.assertEqual(result["reason"], "event_coordinate_or_amount_invalid")

    def test_wrong_position_and_invalid_integer_types_abstain(self):
        wrong = self.event("one", "fill", slot=10)
        wrong["position_id"] = "position-b"
        result = reconcile_position_event_stream([wrong], position_id="position-a")
        self.assertEqual(result["reason"], "event_position_mismatch")
        bad = self.event("two", "fill", slot=10)
        bad["event_index"] = True
        result = reconcile_position_event_stream([bad], position_id="position-a")
        self.assertEqual(result["reason"], "event_coordinate_or_amount_invalid")


    def accounting_evidence(self, event_id, event_type, *, slot, token=100, quote=50, now=200):
        return {
            "schema_version": "pumpfun-position-accounting-event-v1",
            "event_type": event_type,
            "status": "confirmed",
            "commitment": "finalized",
            "provider_id": "accounting-fixture",
            "provider_version": "1",
            "validation_id": "accounting-validation",
            "validation_report_sha256": "e" * 64,
            "event_id": event_id,
            "signature": "signature-" + event_id,
            "position_id": "position-a",
            "mint": "mint-a",
            "quote_mint": "So111",
            "token_owner": "11111111111111111111111111111111",
            "token_program_id": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
            "route_program_ids": ["Router111", "Pool111"],
            "slot": slot,
            "transaction_index": 0,
            "instruction_index": 0,
            "inner_instruction_index": 0,
            "event_index": 0,
            "observed_at_ms": now - 1,
            "expires_at_ms": now + 100,
            "token_amount_raw": token,
            "quote_amount_raw": quote,
        }

    def approved_accounting_provider(self):
        return patch.dict(evidence_contract.APPROVED_POSITION_EVENT_PROVIDERS, {
            ("accounting-fixture", "1"): {
                "validation_id": "accounting-validation",
                "validation_report_sha256": "e" * 64,
            }
        })

    def test_evidence_wrapper_validates_then_reconciles_partial_events(self):
        expected = {"position_id": "position-a", "mint": "mint-a",
                    "quote_mint": "So111",
                    "token_owner": "11111111111111111111111111111111",
                    "token_program_id": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
                    "route_program_ids": ["Router111", "Pool111"]}
        events = [
            self.accounting_evidence("fill-a", "fill", slot=10, token=100, quote=50),
            self.accounting_evidence("close-a", "close", slot=11, token=40, quote=18),
        ]
        with self.approved_accounting_provider():
            result = reconcile_position_accounting_evidence(
                events, expected_position=expected, now_ms=200,
            )
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["validated_event_count"], 2)
        self.assertEqual(result["remaining_token_amount_raw"], 60)
        self.assertEqual(result["position_status"], "open")

    def test_evidence_wrapper_aborts_entire_batch_on_unapproved_event(self):
        expected = {"position_id": "position-a", "mint": "mint-a",
                    "quote_mint": "So111",
                    "token_owner": "11111111111111111111111111111111",
                    "token_program_id": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
                    "route_program_ids": ["Router111", "Pool111"]}
        events = [
            self.accounting_evidence("fill-a", "fill", slot=10),
            self.accounting_evidence("close-a", "close", slot=11, token=20),
        ]
        result = reconcile_position_accounting_evidence(
            events, expected_position=expected, now_ms=200,
        )
        self.assertEqual(result["status"], "abstain")
        self.assertEqual(result["reason"], "accounting_event_validation_failed")
        self.assertEqual(result["event_reason"], "accounting_event_provider_not_approved")

    def test_evidence_wrapper_rejects_noncanonical_coordinate_type(self):
        expected = {"position_id": "position-a", "mint": "mint-a",
                    "quote_mint": "So111",
                    "token_owner": "11111111111111111111111111111111",
                    "token_program_id": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
                    "route_program_ids": ["Router111", "Pool111"]}
        event = self.accounting_evidence("fill-a", "fill", slot=10)
        event["transaction_index"] = True
        with self.approved_accounting_provider():
            result = reconcile_position_accounting_evidence(
                [event], expected_position=expected, now_ms=200,
            )
        self.assertEqual(result["status"], "abstain")
        self.assertEqual(result["event_reason"], "accounting_event_numeric_binding_invalid")


    def test_evidence_wrapper_rejects_nonfinalized_commitment(self):
        expected = {"position_id": "position-a", "mint": "mint-a",
                    "quote_mint": "So111",
                    "token_owner": "11111111111111111111111111111111",
                    "token_program_id": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
                    "route_program_ids": ["Router111", "Pool111"]}
        event = self.accounting_evidence("fill-a", "fill", slot=10)
        event["commitment"] = "confirmed"
        with self.approved_accounting_provider():
            result = reconcile_position_accounting_evidence(
                [event], expected_position=expected, now_ms=200,
            )
        self.assertEqual(result["status"], "abstain")
        self.assertEqual(result["event_reason"], "accounting_event_not_finalized")

    def test_empty_stream_abstains(self):
        result = reconcile_position_event_stream([], position_id="position-a")
        self.assertEqual(result["reason"], "events_missing")


if __name__ == "__main__":
    unittest.main()
