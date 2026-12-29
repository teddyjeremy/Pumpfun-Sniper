"""Source-native, exact-event transaction-fee diagnostics.

Only the fee recorded on the exact archived decision-triggering trade transaction is exposed. It is not the strategy's hypothetical order fee.
This is not a quote, total execution-cost estimate, or authorization.
"""


def classify_decision_event_transaction_fee(decision, trade_event):
    base = {
        "schema_version": "pumpfun-decision-event-transaction-fee-diagnostic-v1",
        "decision_id": decision.get("decision_id") if isinstance(decision, dict) else None,
        "mint": decision.get("mint") if isinstance(decision, dict) else None,
        "status": "unknown",
        "reason_codes": [],
        "decision_event_transaction_fee_lamports": None,
        "strategy_order_transaction_fee_lamports": None,
        "round_trip_network_fee_lamports": None,
        "quote_impact_slippage_available": False,
        "execution_cost_evidence_complete": False,
    }
    if not isinstance(decision, dict) or not isinstance(trade_event, dict):
        return {**base, "reason_codes": ["exact_decision_trade_event_missing"]}
    identity = (
        ("mint", decision.get("mint"), trade_event.get("mint")),
        ("signature", decision.get("as_of_signature"), trade_event.get("signature")),
        ("instruction_index", decision.get("as_of_instruction_index"),
         trade_event.get("instruction_index")),
        ("inner_instruction_index", decision.get("as_of_inner_instruction_index"),
         trade_event.get("inner_instruction_index")),
    )
    for name, expected, actual in identity:
        if expected != actual:
            return {**base, "reason_codes": ["decision_trade_event_" + name + "_mismatch"]}
    decision_slot = decision.get("as_of_slot")
    event_slot = trade_event.get("slot")
    if type(decision_slot) is not int or decision_slot < 0:
        return {**base, "reason_codes": ["decision_slot_missing_or_invalid"]}
    if type(event_slot) is not int or event_slot < 0:
        return {**base, "reason_codes": ["decision_trade_event_slot_missing_or_invalid"]}
    if event_slot > decision_slot:
        return {**base, "status": "rejected_future_evidence",
                "reason_codes": ["decision_trade_event_event_after_decision"],
                "event_slot": event_slot}
    if event_slot != decision_slot:
        return {**base, "reason_codes": ["decision_trade_event_slot_not_exactly_bound"],
                "event_slot": event_slot}
    fee = trade_event.get("transaction_fee_lamports")
    if type(fee) is not int or fee < 0 or fee > (1 << 64) - 1:
        return {**base, "reason_codes": ["decision_event_transaction_fee_missing_or_invalid"],
                "event_slot": event_slot, "signature": trade_event.get("signature")}
    return {
        **base,
        "status": "decision_event_fee_available",
        "reason_codes": [],
        "decision_event_transaction_fee_lamports": fee,
        "event_slot": event_slot,
        "signature": trade_event["signature"],
        "instruction_index": trade_event["instruction_index"],
        "inner_instruction_index": trade_event.get("inner_instruction_index"),
        "source_field": "trade_event.transaction_fee_lamports",
        "source_schema": trade_event.get("schema_version"),
        "limitations": [
            "This is the observed fee on the decision-triggering market participant transaction, not a fee paid by the hypothetical strategy order.",
            "No hypothetical strategy-order fee, exit fee, priority-fee quote, protocol/creator fee, executable impact, slippage, latency adverse selection, or calibrated uncertainty is supplied.",
            "Historical transaction fee is an observed fee, not a guarantee of future fee conditions.",
        ],
    }
