#!/usr/bin/env python3
"""Verify launch-creator identity mismatch sells against raw transaction signer evidence."""
import argparse
import json
from collections import Counter
from pathlib import Path


def read_jsonl(path):
    with Path(path).open() as handle:
        for line_number, line in enumerate(handle, 1):
            if line.strip():
                yield line_number, json.loads(line)


def build_launch_creator_map(trade_rows):
    create_rows = []
    for line, row in trade_rows:
        classification = row.get("classification") or []
        if row.get("is_create_transaction") or "create" in classification:
            if row.get("mint") and row.get("creator"):
                slot = row.get("slot")
                create_rows.append((
                    int(slot) if slot is not None else 2**63 - 1,
                    int(line), str(row["mint"]), str(row["creator"]),
                ))
    creators = {}
    for _, _, mint, creator in sorted(create_rows):
        creators.setdefault(mint, creator)
    return creators


def signer_evidence(tx, wallet):
    facts = tx.get("facts") or {}
    transaction = tx.get("transaction") or {}
    fee_payer = facts.get("fee_payer") or transaction.get("feePayer")
    signers = set()
    for instruction in tx.get("parsed_instructions") or []:
        decoded = instruction.get("decoded") or {}
        for account in decoded.get("accounts") or []:
            if account.get("isSigner") and account.get("pubkey"):
                signers.add(str(account["pubkey"]))
    for account in transaction.get("accountKeys") or []:
        if isinstance(account, dict) and account.get("signer") and account.get("pubkey"):
            signers.add(str(account["pubkey"]))
    return {
        "fee_payer": fee_payer,
        "wallet_is_fee_payer": bool(fee_payer and str(fee_payer) == str(wallet)),
        "wallet_is_explicit_signer": str(wallet) in signers,
        "signer_count": len(signers),
    }


def build_audit(trade_rows, transaction_rows):
    launch_creators = build_launch_creator_map(trade_rows)
    tx_by_signature = {
        row["signature"]: row for _, row in transaction_rows if row.get("signature")
    }
    mismatch_sells = []
    all_mismatch_events = 0
    for line, row in trade_rows:
        mint = row.get("mint")
        launch_creator = launch_creators.get(str(mint)) if mint else None
        user, row_creator = row.get("user"), row.get("creator")
        if not (launch_creator and user and str(user) == launch_creator
                and str(row_creator) != launch_creator):
            continue
        all_mismatch_events += 1
        if row.get("is_buy"):
            continue
        signature = row.get("signature")
        tx = tx_by_signature.get(signature) if signature else None
        evidence = signer_evidence(tx, user) if tx else None
        mismatch_sells.append({
            "input_line": int(line),
            "mint": str(mint),
            "slot": row.get("slot"),
            "signature": signature,
            "wallet": str(user),
            "launch_creator": launch_creator,
            "row_creator": str(row_creator) if row_creator else None,
            "sol_amount_lamports": int(row.get("sol_amount", 0) or 0),
            "raw_transaction_found": tx is not None,
            "signer_evidence": evidence,
        })

    matched = [row for row in mismatch_sells if row["raw_transaction_found"]]
    fee_payer = [row for row in matched if row["signer_evidence"]["wallet_is_fee_payer"]]
    explicit_signer = [row for row in matched if row["signer_evidence"]["wallet_is_explicit_signer"]]
    wallets = Counter(row["wallet"] for row in mismatch_sells)
    mints = {row["mint"] for row in mismatch_sells}
    return {
        "metadata": {
            "research_only": True,
            "identity_rule": "launch creator is the creator field on the earliest observed create TradeEvent; mismatch sell means user equals that launch creator while the current TradeEvent creator field differs",
            "signer_rule": "direct signer evidence is a fee-payer match or an explicit isSigner account in decoded transaction instructions",
            "limitations": [
                "raw transaction coverage is incomplete; missing raw transactions are not evidence of non-signing",
                "signer evidence proves the wallet signed that transaction, not beneficial ownership beyond the launch identity",
                "creator-field changes may reflect a legitimate creator update; the original launch creator and current row creator are kept as separate identities",
            ],
        },
        "summary": {
            "launch_creator_mismatch_events": all_mismatch_events,
            "launch_creator_mismatch_sell_events": len(mismatch_sells),
            "distinct_mints_with_mismatch_sells": len(mints),
            "distinct_launch_creator_wallets": len(wallets),
            "mismatch_sell_volume_lamports": sum(row["sol_amount_lamports"] for row in mismatch_sells),
            "raw_transactions_found": len(matched),
            "raw_transactions_missing": len(mismatch_sells) - len(matched),
            "matched_wallet_fee_payer_count": len(fee_payer),
            "matched_wallet_explicit_signer_count": len(explicit_signer),
            "matched_wallet_fee_payer_and_signer_count": sum(
                row["signer_evidence"]["wallet_is_fee_payer"]
                and row["signer_evidence"]["wallet_is_explicit_signer"] for row in matched),
        },
        "mismatch_sells": mismatch_sells,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--trade-events", required=True)
    parser.add_argument("--raw-transactions", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    trade_rows = list(read_jsonl(args.trade_events))
    transaction_rows = list(read_jsonl(args.raw_transactions))
    result = build_audit(trade_rows, transaction_rows)
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result["summary"], indent=2))


if __name__ == "__main__":
    main()
