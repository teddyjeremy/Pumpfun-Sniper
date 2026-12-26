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


def as_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def classify_transfer_order(transfer_slot, first_trade_slot):
    if transfer_slot is None or first_trade_slot is None:
        return "unknown_order"
    if transfer_slot < first_trade_slot:
        return "strictly_pre_first_observed_trade"
    if transfer_slot == first_trade_slot:
        return "same_slot_order_ambiguous"
    return "after_first_observed_trade"


def decoded_account(ix, role):
    for account in (ix.get("decoded") or {}).get("accounts") or []:
        if account.get("name") == role:
            return account.get("pubkey")
    return None


def instruction_position(ix):
    outer = as_int(ix.get("instructionIndex"))
    inner = as_int(ix.get("innerInstructionIndex"))
    return (outer if outer is not None else -1, inner if inner is not None else -1)


def buy_before_token_transfer(parsed_instructions, transfer):
    """Confirm same-tx buy_v3 precedes the exact wallet-to-wallet transfer_checked."""
    amount = str(transfer.get("rawTokenAmount"))
    transfer_ix = None
    for ix in parsed_instructions or []:
        if ix.get("instructionName") != "transfer_checked":
            continue
        args = (ix.get("decoded") or {}).get("args") or {}
        if str(args.get("amount")) != amount:
            continue
        if decoded_account(ix, "source_account") != transfer.get("fromTokenAccount"):
            continue
        if decoded_account(ix, "destination_account") != transfer.get("toTokenAccount"):
            continue
        if decoded_account(ix, "mint") != transfer.get("mint"):
            continue
        transfer_ix = ix
        break
    if transfer_ix is None:
        return {"matched_transfer_instruction": False,
                "transfer_instruction_index": None,
                "buy_instruction_index": None,
                "same_transaction_buy_before_transfer": None}
    transfer_pos = instruction_position(transfer_ix)
    candidates = []
    for ix in parsed_instructions or []:
        if ix.get("instructionName") not in {"buy", "buy_v3", "buy_exact_sol_in"}:
            continue
        if decoded_account(ix, "base_mint") not in {None, transfer.get("mint")}:
            continue
        if decoded_account(ix, "user") not in {None, transfer.get("fromUserAccount")}:
            continue
        pos = instruction_position(ix)
        if pos < transfer_pos:
            candidates.append(pos)
    buy_pos = max(candidates) if candidates else None
    return {
        "matched_transfer_instruction": True,
        "transfer_instruction_index": transfer_pos[1],
        "buy_instruction_index": buy_pos[1] if buy_pos else None,
        "same_transaction_buy_before_transfer": buy_pos is not None,
    }


def aggregate_edges(rows, keys):
    grouped = defaultdict(list)
    for row in rows:
        grouped[tuple(row.get(k) for k in keys)].append(row)
    output = []
    for key, arr in grouped.items():
        slots = [r["slot"] for r in arr if r.get("slot") is not None]
        signatures = sorted({r["signature"] for r in arr if r.get("signature")})
        output.append({
            **dict(zip(keys, key)),
            "transfer_count": len(arr),
            "distinct_signatures": len(signatures),
            "total_lamports": sum(r.get("amount_lamports", 0) for r in arr),
            "first_slot": min(slots) if slots else None,
            "last_slot": max(slots) if slots else None,
            "signatures_sample": "|".join(signatures[:10]),
        })
    return output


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

    session_data = []
    wallet_trade = defaultdict(list)
    wallet_mint_trade = defaultdict(list)
    trade_signatures = defaultdict(list)
    declared_creator_observations = defaultdict(list)
    trade_creator_observations = defaultdict(list)
    all_trade_rows = 0
    all_launch_rows = 0

    for session_dir in session_dirs:
        session = os.path.basename(session_dir.rstrip("/"))
        launches = read_jsonl(os.path.join(session_dir, "launches.jsonl"))
        trades = read_jsonl(os.path.join(session_dir, "trade_events.jsonl"))
        raw_rows = read_jsonl(os.path.join(session_dir, "raw_transactions.jsonl"))
        all_launch_rows += len(launches)
        for launch in launches:
            mint = launch.get("mint")
            creator = launch.get("creator_arg") or launch.get("creator")
            slot = as_int(launch.get("slot"))
            if mint and creator:
                declared_creator_observations[(session, mint)].append({
                    "creator": creator, "slot": slot, "source": "declared_create_creator_arg"
                })
        for row in trades:
            all_trade_rows += 1
            if row.get("status") != "successful":
                continue
            wallet, mint = row.get("user"), row.get("mint")
            if not wallet or not mint:
                continue
            item = {
                "session": session, "wallet": wallet, "mint": mint,
                "slot": as_int(row.get("slot")), "received_at": row.get("received_at"),
                "signature": row.get("signature"), "is_buy": bool(row.get("is_buy")),
                "sol_amount": as_int(row.get("sol_amount")) or 0,
                "creator": row.get("creator"),
            }
            wallet_trade[(session, wallet)].append(item)
            wallet_mint_trade[(session, wallet, mint)].append(item)
            if item["signature"]:
                trade_signatures[(session, item["signature"])].append(item)
            if row.get("creator"):
                trade_creator_observations[(session, mint)].append({
                    "creator": row["creator"], "slot": item["slot"],
                    "source": "trade_event_creator"
                })
        session_data.append((session, raw_rows))

    wallet_first_trade = {}
    wallet_mint_first_trade = {}
    wallet_mints_by_wallet = defaultdict(list)
    for key, rows in wallet_trade.items():
        slots = [r["slot"] for r in rows if r["slot"] is not None]
        wallet_first_trade[key] = min(slots) if slots else None
    for key, rows in wallet_mint_trade.items():
        slots = [r["slot"] for r in rows if r["slot"] is not None]
        wallet_mint_first_trade[key] = min(slots) if slots else None
        wallet_mints_by_wallet[(key[0], key[1])].append(key[2])

    transfer_rows = []
    token_transfer_rows = []
    fee_payer_rows = []
    creator_funding_rows = []
    raw_signature_set = set()
    raw_transactions = 0
    raw_fee_payers = set()
    native_edge_count = 0
    token_edge_count = 0
    matched_raw_trade_signatures = set()

    for session, raw_rows in session_data:
        for raw in raw_rows:
            raw_transactions += 1
            tx = raw.get("transaction") or {}
            signature = raw.get("signature") or tx.get("signature")
            if not signature:
                continue
            raw_signature_set.add((session, signature))
            status = raw.get("transaction_status") or tx.get("status")
            if status != "successful":
                continue
            slot = as_int(raw.get("slot") or tx.get("slot"))
            fee_payer = tx.get("feePayer") or raw.get("facts", {}).get("fee_payer")
            if fee_payer:
                raw_fee_payers.add(fee_payer)
            matching_trades = trade_signatures.get((session, signature), [])
            if matching_trades:
                matched_raw_trade_signatures.add((session, signature))
            if matching_trades and fee_payer:
                for trade in matching_trades:
                    if fee_payer != trade["wallet"]:
                        fee_payer_rows.append({
                            "session": session, "fee_payer": fee_payer,
                            "trader_wallet": trade["wallet"], "mint": trade["mint"],
                            "slot": slot, "signature": signature,
                        })

            for transfer_index, transfer in enumerate(tx.get("nativeTransfers") or []):
                native_edge_count += 1
                sender = transfer.get("fromUserAccount")
                recipient = transfer.get("toUserAccount")
                amount = as_int(transfer.get("amount"))
                if not sender or not recipient or amount is None:
                    continue
                order = classify_transfer_order(slot, wallet_first_trade.get((session, recipient)))
                transfer_rows.append({
                    "session": session, "sender": sender, "recipient": recipient,
                    "slot": slot, "signature": signature, "transfer_index": transfer_index,
                    "amount_lamports": amount, "order_vs_first_trade": order,
                })

                # Attribute a creator-to-trader transfer only when the sender was
                # already declared or observed as a creator before the transfer.
                for mint in wallet_mints_by_wallet.get((session, recipient), []):
                    first_mint_trade = wallet_mint_first_trade.get((session, recipient, mint))
                    if slot is None or first_mint_trade is None or slot >= first_mint_trade:
                        continue
                    creator_sources = []
                    for obs in declared_creator_observations.get((session, mint), []):
                        if obs["creator"] == sender and obs["slot"] is not None and obs["slot"] <= slot:
                            creator_sources.append(obs["source"])
                    for obs in trade_creator_observations.get((session, mint), []):
                        if obs["creator"] == sender and obs["slot"] is not None and obs["slot"] < slot:
                            creator_sources.append(obs["source"])
                    if creator_sources:
                        creator_funding_rows.append({
                            "session": session, "mint": mint, "creator_wallet": sender,
                            "trader_wallet": recipient, "slot": slot, "signature": signature,
                            "amount_lamports": amount,
                            "creator_evidence_sources": "|".join(sorted(set(creator_sources))),
                        })
            parsed_instructions = raw.get("parsed_instructions") or []
            for transfer_index, transfer in enumerate(tx.get("tokenTransfers") or []):
                token_edge_count += 1
                sender = transfer.get("fromUserAccount")
                recipient = transfer.get("toUserAccount")
                mint = transfer.get("mint")
                if not sender or not recipient:
                    continue
                if (session, sender) not in wallet_first_trade and (session, recipient) not in wallet_first_trade:
                    continue
                token_transfer_rows.append({
                    "session": session, "sender": sender, "recipient": recipient,
                    "mint": mint, "slot": slot, "signature": signature,
                    "transfer_index": transfer_index,
                    "raw_token_amount": (transfer.get("rawTokenAmount") or {}).get("tokenAmount")
                        if isinstance(transfer.get("rawTokenAmount"), dict) else transfer.get("rawTokenAmount"),
                    "decimals": transfer.get("decimals"),
                    "token_standard": transfer.get("tokenStandard"),
                    "order_vs_recipient_first_trade": classify_transfer_order(
                        slot, wallet_first_trade.get((session, recipient))),
                    **buy_before_token_transfer(parsed_instructions, transfer),
                })

    pretrade_rows = [r for r in transfer_rows
                     if r["order_vs_first_trade"] == "strictly_pre_first_observed_trade"]
    same_slot_rows = [r for r in transfer_rows
                      if r["order_vs_first_trade"] == "same_slot_order_ambiguous"]
    posttrade_rows = [r for r in transfer_rows
                      if r["order_vs_first_trade"] == "after_first_observed_trade"]
    pretrade_edges = aggregate_edges(pretrade_rows, ["session", "sender", "recipient"])
    same_slot_edges = aggregate_edges(same_slot_rows, ["session", "sender", "recipient"])
    posttrade_edges = aggregate_edges(posttrade_rows, ["session", "sender", "recipient"])
    creator_edges = aggregate_edges(creator_funding_rows,
                                    ["session", "mint", "creator_wallet", "trader_wallet",
                                     "creator_evidence_sources"])
    fee_edges = aggregate_edges(fee_payer_rows,
                                ["session", "fee_payer", "trader_wallet", "mint"])
    for edge in fee_edges:
        edge.pop("total_lamports", None)

    handoff_groups = defaultdict(list)
    for transfer in token_transfer_rows:
        if transfer["sender"] == transfer["recipient"]:
            continue
        if transfer["order_vs_recipient_first_trade"] != "strictly_pre_first_observed_trade":
            continue
        session, sender, recipient, mint = (transfer["session"], transfer["sender"],
                                            transfer["recipient"], transfer.get("mint"))
        if not mint or (session, sender, mint) not in wallet_mint_trade or (session, recipient, mint) not in wallet_mint_trade:
            continue
        handoff_groups[(session, sender, recipient, mint)].append(transfer)

    handoff_patterns = []
    for (session, sender, recipient, mint), transfers in handoff_groups.items():
        sender_trades = wallet_mint_trade[(session, sender, mint)]
        recipient_trades = wallet_mint_trade[(session, recipient, mint)]
        recipient_first = min(recipient_trades, key=lambda r: (
            r["slot"] if r["slot"] is not None else 2**63,
            r.get("received_at") or "", r.get("signature") or ""))
        transfer_slots = [r["slot"] for r in transfers if r.get("slot") is not None]
        last_transfer_slot = max(transfer_slots) if transfer_slots else None
        sender_before_or_same = [r for r in sender_trades
                                 if r["slot"] is not None and last_transfer_slot is not None
                                 and r["slot"] <= last_transfer_slot]
        decimals = max((as_int(r.get("decimals")) or 0 for r in transfers), default=0)
        raw_total = sum(as_int(r.get("raw_token_amount")) or 0 for r in transfers)
        handoff_patterns.append({
            "session": session, "sender_wallet": sender, "recipient_wallet": recipient,
            "mint": mint, "transfer_count": len(transfers),
            "total_raw_token_amount": raw_total, "decimals": decimals,
            "total_token_amount": raw_total / (10 ** decimals) if decimals else None,
            "first_transfer_slot": min(transfer_slots) if transfer_slots else None,
            "last_transfer_slot": last_transfer_slot,
            "recipient_first_trade_slot": recipient_first["slot"],
            "recipient_first_trade_action": "buy" if recipient_first["is_buy"] else "sell",
            "recipient_first_trade_lag_slots": (
                recipient_first["slot"] - last_transfer_slot
                if recipient_first["slot"] is not None and last_transfer_slot is not None else None),
            "sender_trade_count_before_or_same_slot": len(sender_before_or_same),
            "sender_buy_count_before_or_same_slot": sum(r["is_buy"] for r in sender_before_or_same),
            "sender_sell_count_before_or_same_slot": sum(not r["is_buy"] for r in sender_before_or_same),
            "sender_buy_sol_before_or_same_slot": sum(
                r["sol_amount"] for r in sender_before_or_same if r["is_buy"]) / 1_000_000_000,
            "sender_same_slot_order_ambiguous": any(
                r["slot"] == last_transfer_slot for r in sender_before_or_same),
            "same_transaction_buy_before_transfer_count": sum(
                r.get("same_transaction_buy_before_transfer") is True for r in transfers),
            "same_transaction_transfer_instruction_matched_count": sum(
                r.get("matched_transfer_instruction") is True for r in transfers),
            "interpretation": "observed token handoff before recipient's first observed trade; not proof of common ownership or intent",
        })

    wallet_profiles = []
    for (session, wallet), rows in wallet_trade.items():
        buys = [r for r in rows if r["is_buy"]]
        sells = [r for r in rows if not r["is_buy"]]
        slots = [r["slot"] for r in rows if r["slot"] is not None]
        wallet_profiles.append({
            "session": session, "wallet": wallet,
            "mint_count": len({r["mint"] for r in rows}),
            "trade_event_count": len(rows), "buy_count": len(buys), "sell_count": len(sells),
            "buy_sol": sum(r["sol_amount"] for r in buys) / 1_000_000_000,
            "sell_sol": sum(r["sol_amount"] for r in sells) / 1_000_000_000,
            "net_buy_sol": (sum(r["sol_amount"] for r in buys) -
                            sum(r["sol_amount"] for r in sells)) / 1_000_000_000,
            "first_trade_slot": min(slots) if slots else None,
            "last_trade_slot": max(slots) if slots else None,
        })

    unique_trade_signatures = {key for key in trade_signatures}
    summary = {
        "sessions": len(session_dirs), "launch_records": all_launch_rows,
        "successful_trade_event_rows": sum(len(rows) for rows in wallet_trade.values()),
        "unique_trade_wallets": len(wallet_trade),
        "unique_trade_mints": len(wallet_mint_trade),
        "unique_trade_signatures": len(unique_trade_signatures),
        "raw_transaction_details": raw_transactions,
        "unique_raw_signatures": len(raw_signature_set),
        "matched_raw_trade_signatures": len(matched_raw_trade_signatures),
        "raw_signature_coverage_pct": (100 * len(matched_raw_trade_signatures) /
                                       len(unique_trade_signatures) if unique_trade_signatures else 0),
        "distinct_raw_fee_payers": len(raw_fee_payers),
        "native_transfer_edges": native_edge_count,
        "token_transfer_edges": token_edge_count,
        "token_transfer_edges_involving_known_traders": len(token_transfer_rows),
        "token_transfer_same_slot_ambiguous": sum(
            r["order_vs_recipient_first_trade"] == "same_slot_order_ambiguous" for r in token_transfer_rows),
        "wallet_to_wallet_pretrade_token_handoff_patterns": len(handoff_patterns),
        "wallet_to_wallet_pretrade_handoff_recipient_first_sell": sum(
            r["recipient_first_trade_action"] == "sell" for r in handoff_patterns),
        "pre_first_observed_trade_native_transfer_events": len(pretrade_rows),
        "aggregated_pretrade_direct_transfer_edges": len(pretrade_edges),
        "same_slot_ambiguous_native_transfer_events": len(same_slot_rows),
        "aggregated_same_slot_ambiguous_edges": len(same_slot_edges),
        "post_first_observed_trade_native_transfer_events": len(posttrade_rows),
        "creator_to_trader_pretrade_transfer_events": len(creator_funding_rows),
        "aggregated_creator_to_trader_pretrade_edges": len(creator_edges),
        "fee_payer_mismatch_events": len(fee_payer_rows),
        "aggregated_fee_payer_relationships": len(fee_edges),
        "warnings": [
            "A direct transfer is a flow edge, not proof of funding purpose, common ownership or control.",
            "Fee payer mismatch can indicate a relayer or service; it is not automatically funding.",
            "Only successful raw transaction details are used for transfer edges.",
            "Transfers in the same slot as first observed trade are ambiguous without transaction_index.",
            "No edge in the raw subset is not evidence that no transfer occurred; raw signature coverage is partial.",
            "Creator-to-trader edges use only creator addresses declared or observed before the transfer slot.",
            "Receipt timestamps are not used to order transfers; slot is used conservatively."
        ]
    }

    write_csv(os.path.join(args.output_dir, "wallet_trade_profiles.csv"), wallet_profiles,
              ["session","wallet","mint_count","trade_event_count","buy_count","sell_count",
               "buy_sol","sell_sol","net_buy_sol","first_trade_slot","last_trade_slot"])
    write_csv(os.path.join(args.output_dir, "pretrade_native_transfer_edges.csv"), pretrade_edges,
              ["session","sender","recipient","transfer_count","distinct_signatures",
               "total_lamports","first_slot","last_slot","signatures_sample"])
    write_csv(os.path.join(args.output_dir, "same_slot_native_transfer_ambiguities.csv"), same_slot_edges,
              ["session","sender","recipient","transfer_count","distinct_signatures",
               "total_lamports","first_slot","last_slot","signatures_sample"])
    write_csv(os.path.join(args.output_dir, "posttrade_native_transfer_edges.csv"), posttrade_edges,
              ["session","sender","recipient","transfer_count","distinct_signatures",
               "total_lamports","first_slot","last_slot","signatures_sample"])
    write_csv(os.path.join(args.output_dir, "creator_to_trader_pretrade_transfer_edges.csv"), creator_edges,
              ["session","mint","creator_wallet","trader_wallet","creator_evidence_sources",
               "transfer_count","distinct_signatures","total_lamports","first_slot","last_slot","signatures_sample"])
    write_csv(os.path.join(args.output_dir, "wallet_token_transfer_edges.csv"), token_transfer_rows,
              ["session","sender","recipient","mint","slot","signature","transfer_index",
               "raw_token_amount","decimals","token_standard","order_vs_recipient_first_trade"])
    write_csv(os.path.join(args.output_dir, "wallet_token_handoff_patterns.csv"), handoff_patterns,
              ["session","sender_wallet","recipient_wallet","mint","transfer_count",
               "total_raw_token_amount","decimals","total_token_amount","first_transfer_slot",
               "last_transfer_slot","recipient_first_trade_slot","recipient_first_trade_action",
               "recipient_first_trade_lag_slots","sender_trade_count_before_or_same_slot",
               "sender_buy_count_before_or_same_slot","sender_sell_count_before_or_same_slot",
               "sender_buy_sol_before_or_same_slot","sender_same_slot_order_ambiguous",
               "same_transaction_buy_before_transfer_count",
               "same_transaction_transfer_instruction_matched_count","interpretation"])
    write_csv(os.path.join(args.output_dir, "fee_payer_relationships.csv"), fee_edges,
              ["session","fee_payer","trader_wallet","mint","transfer_count","distinct_signatures",
               "first_slot","last_slot","signatures_sample"])
    with open(os.path.join(args.output_dir, "wallet_relationship_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
