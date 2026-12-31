"""Prior-only transaction-fee environment diagnostics for archive readiness.

Observed fees belong to historical market-participant transactions. These
statistics are context only, not a quote for a hypothetical strategy order.
They never satisfy execution-cost evidence or authorize an entry.
"""
import math
from bisect import bisect_left
from collections import defaultdict


def _exact_nonnegative_int(value):
    return type(value) is int and value >= 0


def _nearest_rank(values, percentile):
    ordered = sorted(values)
    if not ordered:
        return None
    rank = max(1, math.ceil(percentile / 100.0 * len(ordered)))
    return ordered[rank - 1]


def build_fee_environment_index(events):
    """Deduplicate transaction-level fees by signature; exclude conflicts."""
    grouped = defaultdict(list)
    missing_signature_rows = 0
    missing_fee_rows = 0
    invalid_rows = 0
    event_rows = 0
    for event in events:
        event_rows += 1
        if not isinstance(event, dict) or not isinstance(event.get("signature"), str) or not event["signature"]:
            missing_signature_rows += 1
            continue
        if "transaction_fee_lamports" not in event or event["transaction_fee_lamports"] is None:
            missing_fee_rows += 1
            continue
        fee = event["transaction_fee_lamports"]
        slot = event.get("slot")
        if not _exact_nonnegative_int(fee) or not _exact_nonnegative_int(slot):
            invalid_rows += 1
            continue
        grouped[event["signature"]].append((slot, fee))

    records = {}
    conflicting_signatures = 0
    for signature, observations in grouped.items():
        fees = {fee for _, fee in observations}
        slots = {slot for slot, _ in observations}
        if len(fees) != 1 or len(slots) != 1:
            conflicting_signatures += 1
            continue
        records[signature] = {
            "slot": next(iter(slots)),
            "fee_lamports": next(iter(fees)),
        }
    return records, {
        "event_rows": event_rows,
        "unique_signatures_with_valid_fee": len(records),
        "signatures_with_conflicting_fee_or_slot": conflicting_signatures,
        "rows_missing_signature": missing_signature_rows,
        "rows_missing_fee": missing_fee_rows,
        "rows_with_invalid_fee_or_slot": invalid_rows,
        "deduplication": "one transaction-level fee per signature; conflicting signatures excluded",
    }


def build_fee_environment_slot_index(records):
    """Build one reusable slot index for many chronological decision lookups.

    The returned index is O(number of unique fee-bearing slots) to build.
    A decision then reads at most the configured number of prior slots rather
    than rescanning every transaction signature.
    """
    by_slot = defaultdict(list)
    for row in records.values():
        by_slot[row["slot"]].append(row["fee_lamports"])
    slots = sorted(by_slot)
    return {"slots": slots, "fees_by_slot": dict(by_slot)}


def classify_prior_fee_environment(decision, records, lookback_slots=32,
                                   minimum_samples=5, slot_index=None):
    """Return prior-slot p50/p90 only; same-slot and future evidence are excluded."""
    base = {
        "schema_version": "pumpfun-prior-slot-fee-environment-v1",
        "status": "unknown",
        "reason_codes": [],
        "lookback_distinct_slots": lookback_slots,
        "minimum_samples": minimum_samples,
        "prior_fee_sample_count": 0,
        "prior_slots_used": 0,
        "prior_transaction_fee_p50_lamports": None,
        "prior_transaction_fee_p90_lamports": None,
        "round_trip_p50_fee_share_bps_at_decision_stake": None,
        "round_trip_p90_fee_share_bps_at_decision_stake": None,
        "strategy_order_fee_estimate": False,
        "execution_cost_evidence_complete": False,
        "entry_authorization": False,
    }
    if not isinstance(decision, dict):
        return {**base, "reason_codes": ["decision_missing_or_invalid"]}
    slot = decision.get("as_of_slot")
    stake = decision.get("stake_lamports")
    if not _exact_nonnegative_int(slot):
        return {**base, "reason_codes": ["decision_slot_missing_or_invalid"]}
    if type(stake) is not int or stake <= 0:
        return {**base, "reason_codes": ["decision_stake_missing_or_invalid"]}
    if type(lookback_slots) is not int or lookback_slots < 1:
        raise ValueError("lookback_slots must be a positive integer")
    if type(minimum_samples) is not int or minimum_samples < 1:
        raise ValueError("minimum_samples must be a positive integer")

    if slot_index is not None:
        slots = slot_index["slots"]
        end = bisect_left(slots, slot)  # strictly prior; same-slot is excluded
        selected_slots = slots[max(0, end - lookback_slots):end]
        fees = [fee for prior_slot in selected_slots
                for fee in slot_index["fees_by_slot"][prior_slot]]
    else:
        # Small-call compatibility path. Batch audits should pass a prebuilt
        # slot_index so this scan is never repeated for every decision.
        by_slot = defaultdict(list)
        for row in records.values():
            if row["slot"] < slot:
                by_slot[row["slot"]].append(row["fee_lamports"])
        selected_slots = sorted(by_slot)[-lookback_slots:]
        fees = [fee for prior_slot in selected_slots for fee in by_slot[prior_slot]]
    result = {
        **base,
        "prior_fee_sample_count": len(fees),
        "prior_slots_used": len(selected_slots),
        "decision_slot": slot,
        "decision_stake_lamports": stake,
        "source": "unique_trade_event_signatures_in_strictly_prior_slots",
    }
    if len(fees) < minimum_samples:
        return {**result, "reason_codes": ["insufficient_prior_slot_fee_samples"]}
    p50 = _nearest_rank(fees, 50)
    p90 = _nearest_rank(fees, 90)
    return {
        **result,
        "status": "prior_fee_environment_available",
        "prior_transaction_fee_p50_lamports": p50,
        "prior_transaction_fee_p90_lamports": p90,
        "round_trip_p50_fee_share_bps_at_decision_stake": (2 * p50 / stake) * 10_000,
        "round_trip_p90_fee_share_bps_at_decision_stake": (2 * p90 / stake) * 10_000,
        "reason_codes": [],
        "limitations": [
            "Fees are observed on other market-participant transactions, not the hypothetical strategy order.",
            "Transaction complexity, route, compute budget, priority-fee bid, and account creation may differ from the strategy order.",
            "Two-sided fee shares are a sensitivity proxy using the same prior-slot percentile twice, not a calibrated execution quote.",
            "This diagnostic does not include protocol/creator fees, curve impact, slippage, latency, or failed execution.",
        ],
    }
