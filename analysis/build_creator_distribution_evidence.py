#!/usr/bin/env python3
"""Conservative point-in-time creator-distribution evidence adapter.

A direct successful TradeEvent sell by the immutable create-argument creator
wallet is a high-confidence veto. Absence of that event is NOT a pass: the
collector does not prove complete token-transfer/beneficial-ownership coverage.
All non-veto cases remain UNKNOWN and fail closed.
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


def build_creator_record(launch, decision, trades):
    mint = launch["mint"]
    decision_at = epoch((decision or {}).get("decision_at"))
    decision_slot = (decision or {}).get("decision_slot")
    creator = launch.get("creator_arg") or launch.get("creator")
    evidence = []
    for trade in trades:
        if trade.get("mint") != mint or trade.get("status") != "successful":
            continue
        stamp = epoch(trade.get("received_at"))
        slot = trade.get("slot")
        if decision_at is None or stamp is None or stamp > decision_at:
            continue
        if isinstance(decision_slot, int) and (not isinstance(slot, int) or slot > decision_slot):
            continue
        # Do not use mutable TradeEvent.creator as a substitute for the
        # immutable create argument, and do not infer ownership from funding.
        if creator and trade.get("user") == creator and trade.get("is_buy") is False:
            evidence.append({
                "signature": trade.get("signature"), "slot": slot,
                "observed_at": trade.get("received_at"),
                "creator_wallet": creator, "trade_event_creator": trade.get("creator"),
                "token_amount_raw": trade.get("token_amount"),
                "sol_amount_raw": trade.get("sol_amount"),
            })
    if evidence:
        latest = max(evidence, key=lambda x: (x["slot"] if isinstance(x["slot"], int) else -1,
                                               epoch(x["observed_at"]) or 0))
        return {
            "schema_version": "pumpfun-creator-distribution-evidence-v1",
            "mint": mint, "observed_at": latest["observed_at"],
            "observed_slot": latest["slot"], "distribution_status": "fail",
            "reason": "direct_successful_creator_wallet_sell_observed_before_decision",
            "creator_identity_source": "launch_create_instruction_creator_argument",
            "evidence": evidence,
            "coverage": "positive_veto_evidence_only",
        }
    return {
        "schema_version": "pumpfun-creator-distribution-evidence-v1",
        "mint": mint,
        "observed_at": (decision or {}).get("decision_at"),
        "observed_slot": decision_slot if isinstance(decision_slot, int) else None,
        "distribution_status": "unknown",
        "reason": "no_direct_creator_sell_observed; transfer_and_beneficial_ownership_coverage_not_proven",
        "creator_identity_source": "launch_create_instruction_creator_argument" if creator else "missing",
        "coverage": "incomplete_tradeevent_stream_cannot_certify_no_distribution",
        "evidence": [],
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--launches", required=True)
    p.add_argument("--events", required=True)
    p.add_argument("--trade-events", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    def read(path):
        pth = Path(path)
        return [json.loads(x) for x in pth.read_text(encoding="utf-8").splitlines() if x.strip()] if pth.exists() else []
    launches, events, trades = read(a.launches), read(a.events), read(a.trade_events)
    decisions = {r.get("mint"): r for r in events if r.get("type") == "launch_filter_decision"}
    rows = [build_creator_record(l, decisions.get(l.get("mint")), trades)
            for l in launches if l.get("mint")]
    Path(a.out).write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows), encoding="utf-8")
    print(json.dumps({"records": len(rows),
                      "fail_direct_creator_sell": sum(r["distribution_status"] == "fail" for r in rows),
                      "unknown_incomplete_coverage": sum(r["distribution_status"] == "unknown" for r in rows),
                      "pass": 0}, indent=2))


if __name__ == "__main__":
    main()
