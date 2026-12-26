#!/usr/bin/env python3
"""Audit metadata completeness in archived Pump.fun TradeEvent tapes."""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

PUMP_PROGRAM_ID = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
COVERAGE_FIELDS = (
    "fee_basis_points", "creator_fee_basis_points", "buyback_fee_basis_points",
    "quote_transfer_fee", "trade_instruction_name", "instruction_name",
    "quote_mint", "virtual_quote_reserves", "real_quote_reserves",
    "transaction_index", "block0_fee", "cashback", "holder_rewards",
)


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if line.strip():
                yield line_number, json.loads(line)


def as_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def audit_session(name, directory):
    directory = Path(directory)
    trade_path = directory / "trade_events.jsonl"
    raw_path = directory / "raw_transactions.jsonl"
    rows = [row for _, row in read_jsonl(trade_path)]
    by_signature = defaultdict(list)
    by_mint = defaultdict(lambda: {"rows": 0, "quote_only": 0, "valid_sol": 0})
    fee_pairs = Counter()
    instruction_names = Counter()
    coverage = Counter()
    quote_transfer_fee_nonzero = 0
    quote_only_rows = 0
    transaction_index_non_null = 0

    for row in rows:
        signature = row.get("signature")
        if signature:
            by_signature[signature].append(row)
        mint = row.get("mint")
        if mint:
            by_mint[mint]["rows"] += 1
        for field in COVERAGE_FIELDS:
            if row.get(field) is not None:
                coverage[field] += 1
        if row.get("transaction_index") is not None:
            transaction_index_non_null += 1
        instruction_names[row.get("instruction_name") or "<missing>"] += 1
        protocol_fee = as_int(row.get("fee_basis_points"))
        creator_fee = as_int(row.get("creator_fee_basis_points"))
        if protocol_fee is not None and creator_fee is not None:
            fee_pairs[(protocol_fee, creator_fee)] += 1
        transfer_fee = as_int(row.get("quote_transfer_fee")) or 0
        if transfer_fee:
            quote_transfer_fee_nonzero += 1

        sol = as_int(row.get("sol_amount"))
        quote = as_int(row.get("quote_amount"))
        virtual_sol = as_int(row.get("virtual_sol_reserves"))
        virtual_token = as_int(row.get("virtual_token_reserves"))
        if sol == 0 and (quote or 0) > 0 and virtual_sol == 0:
            quote_only_rows += 1
            if mint:
                by_mint[mint]["quote_only"] += 1
        elif sol is not None and sol > 0 and virtual_sol and virtual_token and virtual_sol > 0 and virtual_token > 0:
            if mint:
                by_mint[mint]["valid_sol"] += 1

    quote_only_mints = {
        mint for mint, counts in by_mint.items() if counts["quote_only"] > 0
    }
    quote_only_mints_without_sol = sum(
        1 for mint in quote_only_mints if by_mint[mint]["valid_sol"] == 0
    )

    raw_transaction_count = 0
    raw_signatures = set()
    matched_signatures = set()
    matched_trade_event_rows = 0
    raw_trade_event_instructions = 0
    raw_instruction_variants = Counter()
    if raw_path.exists():
        for _, raw in read_jsonl(raw_path):
            raw_transaction_count += 1
            signature = raw.get("signature")
            if signature:
                raw_signatures.add(signature)
                if signature in by_signature:
                    matched_signatures.add(signature)
                    matched_trade_event_rows += len(by_signature[signature])
            for instruction in raw.get("parsed_instructions") or []:
                if instruction.get("programId") != PUMP_PROGRAM_ID:
                    continue
                instruction_name = instruction.get("instructionName") or "<missing>"
                if instruction_name == "TradeEvent":
                    raw_trade_event_instructions += 1
                else:
                    raw_instruction_variants[instruction_name] += 1

    fee_pair_distribution = {
        f"{protocol}+{creator}={protocol + creator}": count
        for (protocol, creator), count in sorted(fee_pairs.items())
    }
    fee_total_distribution = Counter()
    for (protocol, creator), count in fee_pairs.items():
        fee_total_distribution[protocol + creator] += count

    return {
        "session": name,
        "trade_event_rows": len(rows),
        "unique_trade_signatures": len(by_signature),
        "unique_mints": len(by_mint),
        "non_null_field_counts": dict(coverage),
        "field_coverage_pct": {
            field: round(100 * coverage[field] / len(rows), 2) if rows else 0
            for field in COVERAGE_FIELDS
        },
        "transaction_index_non_null": transaction_index_non_null,
        "instruction_name_values": dict(instruction_names),
        "protocol_creator_fee_pair_counts": fee_pair_distribution,
        "combined_fee_bps_counts": dict(sorted(fee_total_distribution.items())),
        "quote_transfer_fee_nonzero_rows": quote_transfer_fee_nonzero,
        "quote_only_candidate_rows": quote_only_rows,
        "quote_only_candidate_mints": len(quote_only_mints),
        "quote_only_mints_without_valid_sol_transition": quote_only_mints_without_sol,
        "raw_transaction_rows": raw_transaction_count,
        "raw_signatures_matching_trade_tape": len(matched_signatures),
        "matched_trade_event_rows_in_raw_subset": matched_trade_event_rows,
        "raw_subset_trade_event_row_coverage_pct": round(
            100 * matched_trade_event_rows / len(rows), 2
        ) if rows else 0,
        "raw_trade_event_instruction_count": raw_trade_event_instructions,
        "raw_pump_instruction_variant_counts_selected_subset": dict(raw_instruction_variants),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--session", action="append", required=True, metavar="NAME=DIR",
        help="Session directory containing trade_events.jsonl and optionally raw_transactions.jsonl; repeat per session.",
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    results = []
    for item in args.session:
        if "=" not in item:
            parser.error(f"invalid --session {item!r}; expected NAME=DIR")
        name, directory = item.split("=", 1)
        results.append(audit_session(name, directory))
    payload = {"sessions": results}
    rendered = json.dumps(payload, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
