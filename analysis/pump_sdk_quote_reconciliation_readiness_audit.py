#!/usr/bin/env python3
"""Audit whether an archived Pump stream can support historical SDK quote reconciliation.

This is a coverage/lineage audit only. It does not calculate quotes, infer
missing state, or treat TradeEvent amounts as a simulation or fill guarantee.
"""
import argparse
import json
from collections import Counter
from pathlib import Path

PUMP_PROGRAM_ID = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
NATIVE_SOL_QUOTE_MINT = "11111111111111111111111111111111"
CORE_EVENT_FIELDS = ("mint", "sol_amount", "token_amount", "is_buy", "fee", "creator_fee")


def read_jsonl(path):
    with open(path, encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            if line.strip():
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError(f"jsonl_row_not_object:{path}:{line_number}")
                yield row


def _canonical(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return None
    return str(value)


def _non_null(*values):
    return any(value is not None for value in values)


def audit_quote_readiness(trade_events, raw_transactions):
    raw_by_signature = {}
    duplicate_raw_signatures = 0
    for row in raw_transactions:
        signature = row.get("signature")
        if not isinstance(signature, str) or not signature:
            continue
        if signature in raw_by_signature:
            duplicate_raw_signatures += 1
        else:
            raw_by_signature[signature] = row

    event_signatures = {
        row.get("signature") for row in trade_events
        if isinstance(row.get("signature"), str) and row.get("signature")
    }
    quote_mints = Counter(
        row.get("quote_mint") or "<missing>" for row in trade_events
    )
    fee_pairs = Counter((
        row.get("fee_basis_points") or "<missing>",
        row.get("creator_fee_basis_points") or "<missing>",
    ) for row in trade_events)

    matched_signatures = event_signatures.intersection(raw_by_signature)
    matched_event_rows = 0
    exact_event_instruction_matches = 0
    exact_core_payload_matches = 0
    ambiguous_event_instruction_matches = 0

    for event in trade_events:
        signature = event.get("signature")
        transaction = raw_by_signature.get(signature)
        if transaction is None:
            continue
        matched_event_rows += 1
        outer_index = event.get("instruction_index")
        inner_index = event.get("inner_instruction_index")
        if type(outer_index) is not int or type(inner_index) is not int:
            continue
        candidates = [
            instruction for instruction in transaction.get("parsed_instructions", [])
            if instruction.get("programId") == PUMP_PROGRAM_ID
            and instruction.get("instructionName") == "TradeEvent"
            and instruction.get("instructionIndex") == outer_index
            and instruction.get("innerInstructionIndex") == inner_index
        ]
        if len(candidates) != 1:
            if len(candidates) > 1:
                ambiguous_event_instruction_matches += 1
            continue
        exact_event_instruction_matches += 1
        decoded = candidates[0].get("decoded") or {}
        args = decoded.get("args") or {}
        if all(_canonical(args.get(field)) == _canonical(event.get(field))
               for field in CORE_EVENT_FIELDS):
            exact_core_payload_matches += 1

    raw_metadata_fields = {
        "block_time": lambda row: row.get("block_time") if row.get("block_time") is not None
            else (row.get("transaction") or {}).get("blockTime"),
        "transaction_index": lambda row: row.get("transaction_index") if row.get("transaction_index") is not None
            else (row.get("transaction") or {}).get("transactionIndex"),
        "compute_units_consumed": lambda row: row.get("transaction_compute_units_consumed")
            if row.get("transaction_compute_units_consumed") is not None
            else (row.get("transaction") or {}).get("computeUnitsConsumed"),
        "pre_balances": lambda row: (row.get("transaction") or {}).get("preBalances"),
        "post_balances": lambda row: (row.get("transaction") or {}).get("postBalances"),
    }
    raw_metadata_coverage = {
        name: sum(_non_null(extractor(row)) for row in raw_transactions)
        for name, extractor in raw_metadata_fields.items()
    }

    event_count = len(trade_events)
    unique_event_signatures = len(event_signatures)
    raw_count = len(raw_transactions)
    native_sol_events = quote_mints[NATIVE_SOL_QUOTE_MINT]
    return {
        "schema_version": "pumpfun-sdk-quote-reconciliation-readiness-v1",
        "trade_event_rows": event_count,
        "unique_trade_event_signatures": unique_event_signatures,
        "raw_transaction_rows": raw_count,
        "unique_raw_transaction_signatures": len(raw_by_signature),
        "duplicate_raw_signature_rows": duplicate_raw_signatures,
        "raw_matched_trade_signatures": len(matched_signatures),
        "trade_signatures_without_raw_transaction": len(event_signatures - set(raw_by_signature)),
        "raw_signatures_without_trade_event": len(set(raw_by_signature) - event_signatures),
        "raw_signature_join_coverage_pct": round(
            100 * len(matched_signatures) / unique_event_signatures, 4
        ) if unique_event_signatures else None,
        "event_rows_in_raw_matched_signatures": matched_event_rows,
        "exact_trade_event_instruction_matches": exact_event_instruction_matches,
        "exact_core_event_payload_matches": exact_core_payload_matches,
        "ambiguous_trade_event_instruction_matches": ambiguous_event_instruction_matches,
        "quote_mint_counts": dict(quote_mints),
        "native_sol_system_program_quote_mint_rows": native_sol_events,
        "native_sol_system_program_quote_mint_pct": round(
            100 * native_sol_events / event_count, 4
        ) if event_count else None,
        "fee_basis_point_pairs": [
            {"fee_bps": fee, "creator_fee_bps": creator, "rows": count}
            for (fee, creator), count in fee_pairs.most_common()
        ],
        "raw_transaction_metadata_non_null_rows": raw_metadata_coverage,
        "limitations": [
            "A signature join is not a complete instruction-level join.",
            "TradeEvent payload equality verifies archive lineage, not an independent simulation or wallet fill.",
            "The archive does not include historical mint/curve/Global/FeeConfig account bytes at a shared slot.",
            "The archive has incomplete raw transaction coverage and missing block time, transaction index, compute units and pre/post balances.",
            "Participant transaction fees are not a strategy-specific priority-fee estimate.",
            "Non-native-SOL quote mints must not be mixed into SOL-denominated quote reconciliation.",
        ],
        "next_required_collection": [
            "For selected candidate snapshots, persist mint, bonding curve, Global and FeeConfig owner plus raw account bytes from one confirmed context slot and blockhash.",
            "Persist exact instruction name, decoded arguments, instruction indexes and inner indexes.",
            "Persist transaction fee, compute units, compute-budget instructions, pre/post wallet lamports and pre/post token balances.",
            "Keep native-SOL and other quote-mint cohorts separate.",
            "Keep quote-vs-transaction reconciliation separate from entry/exit profitability and strategy authorization.",
        ],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("trade_events", type=Path)
    parser.add_argument("raw_transactions", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = audit_quote_readiness(
        list(read_jsonl(args.trade_events)),
        list(read_jsonl(args.raw_transactions)),
    )
    output = json.dumps(result, indent=2) + "\n"
    if args.out:
        args.out.write_text(output, encoding="utf-8")
    print(output, end="")


if __name__ == "__main__":
    main()
