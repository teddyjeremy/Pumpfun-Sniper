#!/usr/bin/env python3
"""Build conservative wallet funding and participation relationships.

Direct transfers and fee-payer mismatches are evidence of transaction flows,
not proof of common ownership. Same-slot transfers are ambiguous without
transaction_index. Coverage is limited to the archived raw-transaction subset.
"""
import argparse
import csv
import glob
import json
import os
from collections import defaultdict


def read_jsonl(path):
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return rows


def classify_transfer_order(transfer_slot, first_trade_slot):
    if transfer_slot is None or first_trade_slot is None:
        return "unknown_order"
    if transfer_slot < first_trade_slot:
        return "strictly_pre_first_observed_trade"
    if transfer_slot == first_trade_slot:
        return "same_slot_order_ambiguous"
    return "after_first_observed_trade"


def write_csv(path, rows, fields):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input-root", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args()
    os.makedirs(args.output_dir, exist_ok=True)
    session_dirs = sorted(d for d in glob.glob(os.path.join(args.input_root, "*"))
                          if os.path.isdir(d) and os.path.exists(os.path.join(d, "trade_events.jsonl")))
    if not session_dirs and os.path.exists(os.path.join(args.input_root, "trade_events.jsonl")):
        session_dirs = [args.input_root]
    if not session_dirs:
        raise SystemExit("No session directories with trade_events.jsonl found")

    wallet_trade = defaultdict(list)
    wallet_mint_trade = defaultdict(list)
    raw_signatures = set()
    trade_signatures = {}
    declared_creators = defaultdict(set)
    observed_creators = defaultdict(set)
    all_trades = 0
    all_launches = 0
    raw_transactions = 0
    native_edge_count = 0
    token_edge_count = 0
    raw_fee_payers = set()

    for session_dir in session_dirs:
        session = os.path.basename(session_dir.rstrip("/"))
        launches = read_jsonl(os.path.join(session_dir, "launches.jsonl"))
        trades = read_jsonl(os.path.join(session_dir, "trade_events.jsonl"))
        raw_rows = read_jsonl(os.path.join(session_dir, "raw_transactions.jsonl"))
        all_launches += len(launches)
        for launch in launches:
            mint = launch.get("mint")
            creator = launch.get("creator_arg") or launch.get("creator")
            if mint and creator:
                declared_creators[(session, mint)].add(creator)
        for row in trades:
            all_trades += 1
            wallet, mint = row.get("user"), row.get("mint")
            if not wallet or not mint:
                continue
            try:
                slot = int(row.get("slot"))
            except (TypeError, ValueError):
                slot = None
            item = {
                "session": session, "wallet": wallet, "mint": mint,
                "slot": slot, "received_at": row.get("received_at"),
                "signature": row.get("signature"), "is_buy": bool(row.get("is_buy")),
                "sol_amount": int(row.get("sol_amount") or 0),
                "creator": row.get("creator"),
            }
            wallet_trade[(session, wallet)].append(item)
            wallet_mint_trade[(session, wallet, mint)].append(item)
            if row.get("creator"):
                observed_creators[(session, mint)].add(row["creator"])
            if row.get("signature"):
                trade_signatures.setdefault((session, row["signature"]), []).append(item)

        for raw in raw_rows:
            raw_transactions += 1
            tx = raw.get("transaction") or {}
            signature = raw.get("signature") or tx.get("signature")
            if not signature:
                continue
            raw_signatures.add((session, signature))
            try:
                slot = int(raw.get("slot") or tx.get("slot"))
            except (TypeError, ValueError):
                slot = None
            fee_payer = tx.get("feePayer") or raw.get("facts", {}).get("fee_payer")
            if fee_payer:
                raw_fee_payers.add(fee_payer)
            matching_trades = trade_signatures.get((session, signature), [])
            if matching_trades and fee_payer:
                for trade in matching_trades:
                    if fee_payer != trade["wallet"]:
                        # Fee payer is recorded as a separate role, not assumed to fund/own the trader.
                        fee_payer_edges[(session, fee_payer, trade["wallet"])].append({
                            "slot": slot, "signature": signature, "mint": trade["mint"]
                        }) if "fee_payer_edges" in locals() else None
            for transfer in tx.get("nativeTransfers") or []:
                native_edge_count += 1
                sender = transfer.get("fromUserAccount")
                recipient = transfer.get("toUserAccount")
                amount = transfer.get("amount")
                if not sender or not recipient or not isinstance(amount, (int, float)):
                    continue
                recipient_first = wallet_first_trade.get((session, recipient))
                order = classify_transfer_order(slot, recipient_first)
                transfer_rows.append({
                    "session": session, "sender": sender, "recipient": recipient,
                    "slot": slot, "signature": signature, "amount_lamports": int(amount),
                    "order_vs_first_trade": order,
                })
            token_edge_count += len(tx.get("tokenTransfers") or [])

    # Initialize aggregation maps after ingestion; build transfer rows from the collected list.
