#!/usr/bin/env python3
"""Conservative point-in-time creator-distribution evidence adapter.

Only direct source-attributed creator sells or positive direct creator token
outflows are veto evidence. No absence is a PASS: source coverage and
beneficial ownership are incomplete, so non-veto cases remain UNKNOWN.
"""
from __future__ import annotations
import argparse, json
from datetime import datetime, timezone
from pathlib import Path

PUMP_PROGRAM = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"


def epoch(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except ValueError:
        return None


def amount_positive(value):
    try:
        return float(value) > 0
    except (TypeError, ValueError):
        return False


def _raw_token_transfers(raw_tx):
    facts = raw_tx.get("facts") or {}
    return facts.get("token_transfers") or facts.get("tokenTransfers") or []


def _recovered_creator_events(recovered, mint, creator, decision_at, decision_slot, curve_accounts):
    evidence = []
    if not creator or decision_at is None or not isinstance(decision_slot, int):
        return evidence
    for item in recovered:
        parsed = item.get("parsed") or {}
        slot = parsed.get("slot")
        block_time = epoch(parsed.get("blockTime"))
        if (parsed.get("transactionStatus") != "OK" or not isinstance(slot, int)
                or slot >= decision_slot or block_time is None or block_time > decision_at):
            continue
        signature = item.get("signature") or parsed.get("signature")
        for transfer in parsed.get("tokenTransfers") or []:
            if transfer.get("mint") != mint or transfer.get("fromUserAccount") != creator:
                continue
            recipient = transfer.get("toUserAccount")
            if recipient in curve_accounts or not amount_positive(
                transfer.get("rawTokenAmount", transfer.get("tokenAmount"))
            ):
                continue
            evidence.append({
                "evidence_kind": "recovered_direct_creator_token_outflow",
                "signature": signature, "slot": slot,
                "transaction_index": parsed.get("transactionIndex"),
                "observed_at": datetime.fromtimestamp(block_time, timezone.utc).isoformat(),
                "creator_wallet": creator, "recipient_wallet": recipient,
                "mint": mint,
                "token_amount_raw": transfer.get("rawTokenAmount"),
                "token_amount_ui": transfer.get("tokenAmount"),
                "recovery_source": item.get("recovery_source"),
                "gap_ids": item.get("gap_ids", []),
                "asof_basis": "strictly_lower_slot_than_decision_and_chain_block_time_not_after_decision",
            })
        for ix in parsed.get("instructions") or []:
            if ix.get("programId") != PUMP_PROGRAM or ix.get("instructionName") != "TradeEvent":
                continue
            args = (ix.get("decoded") or {}).get("args") or {}
            if args.get("mint") != mint or args.get("user") != creator or args.get("is_buy") is not False:
                continue
            evidence.append({
                "evidence_kind": "recovered_direct_creator_tradeevent_sell",
                "signature": signature, "slot": slot,
                "transaction_index": parsed.get("transactionIndex"),
                "instruction_index": ix.get("instructionIndex"),
                "inner_instruction_index": ix.get("innerInstructionIndex"),
                "observed_at": datetime.fromtimestamp(block_time, timezone.utc).isoformat(),
                "creator_wallet": creator,
                "token_amount_raw": args.get("token_amount"),
                "sol_amount_raw": args.get("sol_amount"),
                "recovery_source": item.get("recovery_source"),
                "gap_ids": item.get("gap_ids", []),
                "asof_basis": "strictly_lower_slot_than_decision_and_chain_block_time_not_after_decision",
            })
    return evidence


def build_creator_record(launch, decision, trades, raw_transactions=None, recovered_transactions=None):
    mint = launch["mint"]
    decision_at = epoch((decision or {}).get("decision_at"))
    decision_slot = (decision or {}).get("decision_slot")
    creator = launch.get("creator_arg") or launch.get("creator")
    curve_accounts = {launch.get("bonding_curve"), launch.get("associated_bonding_curve")}
    curve_accounts.discard(None)
    evidence = []

    # Direct creator sell in the live TradeEvent tape.
    for trade in trades:
        if trade.get("mint") != mint or trade.get("status") != "successful":
            continue
        stamp = epoch(trade.get("received_at"))
        slot = trade.get("slot")
        if decision_at is None or stamp is None or stamp > decision_at:
            continue
        if isinstance(decision_slot, int) and (not isinstance(slot, int) or slot > decision_slot):
            continue
        if creator and trade.get("user") == creator and trade.get("is_buy") is False:
            evidence.append({
                "evidence_kind": "live_direct_creator_tradeevent_sell",
                "signature": trade.get("signature"), "slot": slot,
                "observed_at": trade.get("received_at"),
                "creator_wallet": creator, "trade_event_creator": trade.get("creator"),
                "token_amount_raw": trade.get("token_amount"),
                "sol_amount_raw": trade.get("sol_amount"),
                "asof_basis": "live_notification_receipt_at_or_before_decision",
            })

    # Direct token transfers from the immutable launch creator. These are
    # positive distribution observations, not a complete ownership graph.
    for raw_tx in raw_transactions or []:
        if raw_tx.get("transaction_status") != "successful":
            continue
        stamp = epoch(raw_tx.get("notification_received_at"))
        slot = raw_tx.get("slot")
        if decision_at is None or stamp is None or stamp > decision_at:
            continue
        if isinstance(decision_slot, int) and (not isinstance(slot, int) or slot > decision_slot):
            continue
        for transfer in _raw_token_transfers(raw_tx):
            if transfer.get("mint") != mint or transfer.get("fromUserAccount") != creator:
                continue
            recipient = transfer.get("toUserAccount")
            if recipient in curve_accounts:
                continue
            amount = transfer.get("rawTokenAmount", transfer.get("tokenAmount"))
            if not amount_positive(amount):
                continue
            evidence.append({
                "evidence_kind": "live_direct_creator_token_outflow",
                "signature": raw_tx.get("signature"), "slot": slot,
                "observed_at": raw_tx.get("notification_received_at"),
                "creator_wallet": creator, "recipient_wallet": recipient,
                "token_amount_raw": transfer.get("rawTokenAmount"),
                "token_amount_ui": transfer.get("tokenAmount"),
                "asof_basis": "live_notification_receipt_at_or_before_decision",
            })

    evidence.extend(_recovered_creator_events(
        recovered_transactions or [], mint, creator, decision_at, decision_slot, curve_accounts
    ))
    if evidence:
        latest = max(evidence, key=lambda x: (
            x["slot"] if isinstance(x.get("slot"), int) else -1,
            epoch(x.get("observed_at")) or 0
        ))
        return {
            "schema_version": "pumpfun-creator-distribution-evidence-v2",
            "mint": mint, "observed_at": latest["observed_at"],
            "observed_slot": latest["slot"], "distribution_status": "fail",
            "reason": "direct_creator_sell_or_token_outflow_observed_before_decision",
            "creator_identity_source": "launch_create_instruction_creator_argument",
            "evidence": evidence,
            "coverage": "positive_veto_evidence_only",
            "limitations": [
                "Direct creator outflow is a conservative exclusion signal, not proof of malicious intent.",
                "The adapter does not infer beneficial ownership from funding or wallet correlation.",
                "No observed outflow is not proof of no creator distribution.",
            ],
        }
    return {
        "schema_version": "pumpfun-creator-distribution-evidence-v2",
        "mint": mint,
        "observed_at": (decision or {}).get("decision_at"),
        "observed_slot": decision_slot if isinstance(decision_slot, int) else None,
        "distribution_status": "unknown",
        "reason": "no_direct_creator_outflow_observed; complete_transfer_and_beneficial_ownership_coverage_not_proven",
        "creator_identity_source": "launch_create_instruction_creator_argument" if creator else "missing",
        "coverage": "incomplete_tradeevent_and_transfer_stream_cannot_certify_no_distribution",
        "evidence": [],
        "limitations": [
            "The collector does not have a complete historical token-account ownership graph.",
            "No observed outflow is not proof of no creator distribution.",
        ],
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--launches", required=True)
    p.add_argument("--events", required=True)
    p.add_argument("--trade-events", required=True)
    p.add_argument("--raw-transactions")
    p.add_argument("--recovered-parsed")
    p.add_argument("--out", required=True)
    a = p.parse_args()

    def read(file):
        pth = Path(file) if file else None
        return [json.loads(x) for x in pth.read_text(encoding="utf-8").splitlines() if x.strip()] if pth and pth.exists() else []

    launches, events, trades = read(a.launches), read(a.events), read(a.trade_events)
    raw_transactions, recovered = read(a.raw_transactions), read(a.recovered_parsed)
    decisions = {r.get("mint"): r for r in events if r.get("type") == "launch_filter_decision"}
    rows = [build_creator_record(
        launch, decisions.get(launch.get("mint")), trades, raw_transactions, recovered
    ) for launch in launches if launch.get("mint")]
    Path(a.out).write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows), encoding="utf-8")
    print(json.dumps({
        "records": len(rows),
        "fail_direct_creator_distribution": sum(r["distribution_status"] == "fail" for r in rows),
        "unknown_incomplete_coverage": sum(r["distribution_status"] == "unknown" for r in rows),
        "pass": 0,
    }, indent=2))


if __name__ == "__main__":
    main()
