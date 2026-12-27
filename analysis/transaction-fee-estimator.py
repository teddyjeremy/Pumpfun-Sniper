#!/usr/bin/env python3
"""Causal, signature-deduplicated transaction-fee observations for replay research.

The estimator never uses a fee from the current slot or a later slot to price an
event. Transaction fees repeated across TradeEvents are counted once per signature.
Conflicting fee values invalidate that signature rather than choosing one.
"""
from collections import defaultdict
import math


def _percentile_nearest_rank(values, percentile):
    if not values:
        return None
    ordered = sorted(int(value) for value in values)
    rank = max(1, math.ceil(float(percentile) / 100.0 * len(ordered)))
    return ordered[rank - 1]


def build_fee_index(events):
    """Return signature records and diagnostics, deduplicating repeated rows."""
    grouped = defaultdict(list)
    missing_signature = 0
    invalid_fee = 0
    for event in events:
        signature = event.get("signature")
        if not signature:
            missing_signature += 1
            continue
        raw_fee = event.get("transaction_fee_lamports")
        if raw_fee is None:
            continue
        try:
            fee = int(raw_fee)
            slot = int(event["slot"])
            if fee < 0:
                raise ValueError
        except (KeyError, TypeError, ValueError):
            invalid_fee += 1
            continue
        grouped[str(signature)].append((slot, fee))

    records = {}
    conflicts = []
    for signature, observations in grouped.items():
        fees = {fee for _, fee in observations}
        slots = {slot for slot, _ in observations}
        if len(fees) != 1 or len(slots) != 1:
            conflicts.append(signature)
            continue
        records[signature] = {"slot": next(iter(slots)), "fee_lamports": next(iter(fees))}
    return records, {
        "trade_event_rows": len(events),
        "unique_signatures_with_fee": len(records),
        "conflicting_signatures": len(conflicts),
        "conflicting_signature_ids": sorted(conflicts),
        "missing_signature_rows": missing_signature,
        "invalid_fee_rows": invalid_fee,
        "deduplication_rule": "one transaction fee per unique signature; conflicting signature records are excluded",
    }


def estimate_prior_slot_fee(records, current_slot, lookback_slots=32,
                            minimum_samples=5, percentile=90):
    """Estimate fee from unique signatures in the latest prior slots only."""
    if lookback_slots < 1 or minimum_samples < 1:
        raise ValueError("lookback_slots and minimum_samples must be positive")
    if percentile not in (50, 90):
        raise ValueError("percentile must be 50 or 90")
    prior_slots = sorted({row["slot"] for row in records.values()
                          if row["slot"] < int(current_slot)})
    selected_slots = set(prior_slots[-lookback_slots:])
    fees = [row["fee_lamports"] for row in records.values()
            if row["slot"] in selected_slots and row["slot"] < int(current_slot)]
    if len(fees) < minimum_samples:
        return {
            "fee_lamports": None, "sample_count": len(fees),
            "slots_used": len(selected_slots), "percentile": percentile,
            "reason": "insufficient_prior_slot_fee_samples",
        }
    return {
        "fee_lamports": _percentile_nearest_rank(fees, percentile),
        "sample_count": len(fees), "slots_used": len(selected_slots),
        "percentile": percentile, "reason": None,
    }


def fee_for_event(event, records, lookback_slots=32, minimum_samples=5,
                  percentile=90):
    """Prefer the event's exact transaction fee; otherwise use prior-slot estimate."""
    signature = event.get("signature")
    if signature and str(signature) in records:
        row = records[str(signature)]
        if int(event.get("slot", -1)) == row["slot"]:
            return {
                "fee_lamports": row["fee_lamports"], "source": "exact_signature",
                "sample_count": None, "percentile": None, "reason": None,
            }
    estimate = estimate_prior_slot_fee(
        records, int(event["slot"]), lookback_slots, minimum_samples, percentile)
    return {
        **estimate,
        "source": "prior_slot_p50" if percentile == 50 else "prior_slot_p90",
    }

def round_trip_net_pct(proceeds_lamports, stake_lamports,
                       entry_fee_lamports, exit_fee_lamports):
    """Net return after separately charging entry and exit transaction fees."""
    stake = int(stake_lamports)
    entry_fee = int(entry_fee_lamports)
    exit_fee = int(exit_fee_lamports)
    proceeds = int(proceeds_lamports)
    if stake <= 0:
        raise ValueError("stake_lamports must be positive")
    if min(proceeds, entry_fee, exit_fee) < 0:
        raise ValueError("proceeds and transaction fees must be non-negative")
    return ((proceeds - entry_fee - exit_fee) / stake - 1.0) * 100.0


def round_trip_fee_share_pct(stake_lamports, entry_fee_lamports,
                             expected_exit_fee_lamports):
    """Expected round-trip transaction-fee burden as a share of entry stake."""
    stake = int(stake_lamports)
    entry_fee = int(entry_fee_lamports)
    exit_fee = int(expected_exit_fee_lamports)
    if stake <= 0:
        raise ValueError("stake_lamports must be positive")
    if min(entry_fee, exit_fee) < 0:
        raise ValueError("transaction fees must be non-negative")
    return (entry_fee + exit_fee) / stake * 100.0

