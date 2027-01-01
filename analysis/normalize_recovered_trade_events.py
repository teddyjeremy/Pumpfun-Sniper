#!/usr/bin/env python3
"""Normalize recovered Parsed Events TradeEvent rows without inventing receipt time."""
import argparse
import json
from pathlib import Path


def read_jsonl(path):
    p = Path(path)
    if not p.exists():
        return []
    rows = []
    for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{n}: invalid JSON: {exc}") from exc
    return rows


def build_recovered_trade_events(recovered, launches, events):
    launch_by_mint = {}
    for row in launches:
        mint = row.get("mint")
        if mint:
            launch_by_mint[mint] = row
    launch_time_by_mint = {}
    for row in events:
        if row.get("type") == "launch_block_time_observation" and row.get("mint"):
            launch_time_by_mint[row["mint"]] = row

    output = []
    unmatched = 0
    ambiguous_same_slot = 0
    for recovered_row in recovered:
        parsed = recovered_row.get("parsed") or {}
        signature = recovered_row.get("signature") or parsed.get("signature")
        slot = parsed.get("slot")
        tx_index = parsed.get("transactionIndex")
        block_time = parsed.get("blockTime")
        if not isinstance(slot, int) or isinstance(slot, bool) or not signature:
            continue
        for ix in parsed.get("instructions") or []:
            if ix.get("programId") != "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P":
                continue
            if ix.get("instructionName") != "TradeEvent":
                continue
            args = (ix.get("decoded") or {}).get("args") or {}
            mint = args.get("mint")
            if not mint:
                continue
            launch = launch_by_mint.get(mint)
            if launch is None:
                unmatched += 1
                launch_status = "unknown_launch_not_in_live_launch_ledger"
            else:
                launch_slot = launch.get("slot")
                if isinstance(launch_slot, int) and slot < launch_slot:
                    launch_status = "invalid_trade_before_launch_slot"
                elif isinstance(launch_slot, int) and slot == launch_slot:
                    launch_index = launch.get("transaction_index")
                    if isinstance(tx_index, int) and isinstance(launch_index, int):
                        launch_status = "after_launch_same_slot" if tx_index > launch_index else "not_after_launch_same_slot"
                    else:
                        launch_status = "unknown_same_slot_transaction_order"
                        ambiguous_same_slot += 1
                else:
                    launch_status = "after_launch_slot" if isinstance(launch_slot, int) else "unknown_launch_slot"
            launch_time = launch_time_by_mint.get(mint, {})
            launch_block_time = launch_time.get("launch_block_time_seconds")
            elapsed = None
            if isinstance(block_time, (int, float)) and isinstance(launch_block_time, (int, float)):
                elapsed = (block_time - launch_block_time) * 1000
            status = "successful" if parsed.get("transactionStatus") == "OK" else "failed_or_unknown"
            output.append({
                "schema_version": "pumpfun-recovered-trade-event-v1",
                "mint": mint,
                "signature": signature,
                "slot": slot,
                "transaction_index": tx_index if isinstance(tx_index, int) else None,
                "instruction_index": ix.get("instructionIndex"),
                "inner_instruction_index": ix.get("innerInstructionIndex"),
                "block_time": block_time,
                "elapsed_ms_from_launch_block_time": elapsed,
                "received_at": None,
                "timestamp_basis": "helius_parsed_events_chain_block_time_and_pump_tradeevent_timestamp",
                "recovered": True,
                "recovery_source": recovered_row.get("recovery_source"),
                "gap_ids": recovered_row.get("gap_ids", []),
                "matched_programs": recovered_row.get("matched_programs", []),
                "launch_relative_order_status": launch_status,
                "launch_signature": launch.get("signature") if launch else None,
                "launch_slot": launch.get("slot") if launch else None,
                "launch_block_time_seconds": launch_block_time,
                "status": status,
                "classification": ["trade_event"],
                "instruction_name": ix.get("instructionName"),
                "program_id": ix.get("programId"),
                "user": args.get("user"),
                "quote_mint": args.get("quote_mint"),
                "virtual_quote_reserves": args.get("virtual_quote_reserves"),
                "real_quote_reserves": args.get("real_quote_reserves"),
                "creator": args.get("creator"),
                "trade_event_creator": args.get("creator"),
                "trade_event_creator_semantics": "creator value emitted on this recovered trade; not canonical original deployer or proof of beneficial ownership",
                "is_buy": args.get("is_buy"),
                "mayhem_mode": args.get("mayhem_mode"),
                "sol_amount": args.get("sol_amount"),
                "token_amount": args.get("token_amount"),
                "quote_amount": args.get("quote_amount"),
                "virtual_sol_reserves": args.get("virtual_sol_reserves"),
                "virtual_token_reserves": args.get("virtual_token_reserves"),
                "real_sol_reserves": args.get("real_sol_reserves"),
                "real_token_reserves": args.get("real_token_reserves"),
                "fee": args.get("fee"),
                "fee_basis_points": args.get("fee_basis_points"),
                "creator_fee": args.get("creator_fee"),
                "creator_fee_basis_points": args.get("creator_fee_basis_points"),
                "buyback_fee": args.get("buyback_fee"),
                "buyback_fee_basis_points": args.get("buyback_fee_basis_points"),
                "cashback": args.get("cashback"),
                "cashback_fee_basis_points": args.get("cashback_fee_basis_points"),
                "holder_rewards": args.get("holder_rewards"),
                "holder_rewards_bps": args.get("holder_rewards_bps"),
                "block0_fee": args.get("block0_fee"),
                "quote_transfer_fee": args.get("quote_transfer_fee"),
                "event_timestamp": args.get("timestamp"),
                "transaction_fee_lamports": parsed.get("fee"),
                "transaction_fee_payer": parsed.get("feePayer"),
                "transaction_status": parsed.get("transactionStatus"),
                "transaction_error": parsed.get("error"),
                "decision_time_usable": False,
                "limitations": [
                    "Recovered history has no local live notification receipt timestamp.",
                    "Same-slot order relative to launch is unknown unless both transaction indexes are available.",
                    "This tape is not merged into the live decision-time eligibility ledger.",
                ],
            })
    return output, {
        "schema_version": "pumpfun-recovered-trade-event-audit-v1",
        "recovered_transactions_seen": len(recovered),
        "recovered_trade_events": len(output),
        "trade_events_without_live_launch_ledger": unmatched,
        "same_slot_launch_order_ambiguous": ambiguous_same_slot,
        "decision_time_usable_rows": 0,
        "status": "diagnostic_only_not_production_eligibility",
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--recovered", required=True)
    p.add_argument("--launches", required=True)
    p.add_argument("--events", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--audit-out", required=True)
    args = p.parse_args()
    rows, audit = build_recovered_trade_events(
        read_jsonl(args.recovered), read_jsonl(args.launches), read_jsonl(args.events))
    Path(args.out).write_text("".join(json.dumps(x, separators=(",", ":")) + "\\n" for x in rows), encoding="utf-8")
    Path(args.audit_out).write_text(json.dumps(audit, indent=2) + "\\n", encoding="utf-8")
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()
