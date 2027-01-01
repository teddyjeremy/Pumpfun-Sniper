#!/usr/bin/env python3
"""Translate official SDK quote observations into conservative gate evidence.

A current-state SDK quote is indicative quote math, not a fill, a post-buy
round-trip, or a transaction simulation. This adapter can attest that both
independent quote calculations exist at one bank context; it deliberately
leaves impact and net reward/risk UNKNOWN, so the production execution gate
cannot pass from this artifact alone.
"""
from __future__ import annotations
import argparse, json
from datetime import datetime, timezone
from pathlib import Path


def epoch(value):
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except ValueError:
        return None


def build_execution_record(quote, decision):
    observed_at = quote.get("observed_at")
    observed = epoch(observed_at)
    decision_at = epoch((decision or {}).get("decision_at"))
    slot = quote.get("snapshot_slot")
    decision_slot = (decision or {}).get("decision_slot")
    age_ms = (decision_at - observed) * 1000 if observed is not None and decision_at is not None else None
    asof = (age_ms is not None and age_ms >= 0
            and isinstance(slot, int) and isinstance(decision_slot, int)
            and slot <= decision_slot)
    buy = quote.get("buy")
    sell = quote.get("sell")
    valid_buy = isinstance(buy, dict) and buy.get("quote_input_lamports") and buy.get("expected_token_output_raw")
    valid_sell = isinstance(sell, dict) and sell.get("token_input_raw") and sell.get("expected_quote_output_lamports")
    valid_context = (quote.get("provider") == "@pump-fun/pump-sdk"
                     and quote.get("quote_source") == "official_sdk_quote_math"
                     and quote.get("context_consistency") == "single_bank_context_getMultipleAccountsInfoAndContext"
                     and quote.get("curve_complete") is False
                     and quote.get("mayhem_mode") is False
                     and quote.get("cashback_coin") is False)
    usable = asof and age_ms <= 1000 and valid_buy and valid_sell and valid_context
    return {
        "schema_version": "pumpfun-sdk-execution-evidence-v1",
        "mint": quote.get("mint"),
        "observed_at": observed_at,
        "observed_slot": slot if isinstance(slot, int) else None,
        "provider": quote.get("provider"),
        "provider_version": quote.get("provider_version"),
        "quote_source": quote.get("quote_source"),
        "buy_quote_status": "pass" if usable else "unknown",
        "sell_quote_status": "pass" if usable else "unknown",
        "quote_age_ms": age_ms if usable else None,
        "buy_price_impact_bps": None,
        "sell_price_impact_bps": None,
        "round_trip_impact_bps": None,
        "net_reward_risk": None,
        "execution_evidence_status": "indicative_quotes_only_not_execution_complete",
        "same_bank_context": quote.get("context_consistency"),
        "buy_quote": buy if usable else None,
        "sell_quote": sell if usable else None,
        "limitations": [
            "sell quote is an independent current-state quote for the buy-output token amount, not a post-buy curve state",
            "no transaction simulation, fill, inclusion probability, or realised slippage",
            "network, priority, ATA/rent and transaction failure costs are not included",
            "price impact and net reward/risk are not established by the two SDK quote values alone",
        ],
    }


def read(path):
    p = Path(path)
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()] if p.exists() else []


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--quotes", required=True)
    p.add_argument("--events", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    decisions = {r.get("mint"): r for r in read(a.events)
                 if r.get("type") == "launch_filter_decision"}
    rows = [build_execution_record(q, decisions.get(q.get("mint"))) for q in read(a.quotes)]
    Path(a.out).write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows), encoding="utf-8")
    print(json.dumps({
        "observations": len(rows),
        "asof_two_sided_indicative_quotes": sum(r["buy_quote_status"] == "pass" and r["sell_quote_status"] == "pass" for r in rows),
        "execution_complete": 0,
        "unknown_or_out_of_boundary": sum(r["buy_quote_status"] != "pass" for r in rows),
    }, indent=2))


if __name__ == "__main__":
    main()
