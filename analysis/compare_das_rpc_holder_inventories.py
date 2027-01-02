"""Compare Helius DAS mint inventory with getProgramAccounts snapshots.

DAS last_indexed_slot is an index watermark, not assumed to be an atomic RPC bank.
Only compare exact balances when it equals the coherent RPC snapshot context slot.
"""
import argparse
import base64
import json
from pathlib import Path


def read_jsonl(path):
    rows = []
    if not path or not Path(path).exists():
        return rows
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def base58_encode(raw):
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    value = int.from_bytes(raw, "big")
    encoded = ""
    while value:
        value, remainder = divmod(value, 58)
        encoded = alphabet[remainder] + encoded
    leading_zeroes = len(raw) - len(raw.lstrip(b"\\x00"))
    return "1" * leading_zeroes + encoded


def rpc_balances(snapshot):
    if not isinstance(snapshot.get("accounts"), list):
        raise ValueError("rpc_snapshot_accounts_missing")
    programs = snapshot.get("programs")
    if not isinstance(programs, dict) or set(programs) != {"spl_token", "token_2022"}:
        raise ValueError("rpc_snapshot_program_metadata_missing")
    slot = snapshot.get("rpc_context_slot")
    if not isinstance(slot, int) or snapshot.get("context_slots_match") is not True:
        raise ValueError("rpc_snapshot_not_coherent")
    expected = {}
    for name, info in programs.items():
        if info.get("rpc_method") != "getProgramAccounts" or info.get("context_slot") != slot:
            raise ValueError("rpc_program_context_mismatch")
        count = info.get("returned_account_count")
        if not isinstance(count, int) or count < 0:
            raise ValueError("rpc_program_count_invalid")
        expected[name] = count
    counts = {"spl_token": 0, "token_2022": 0}
    balances = {}
    for row in snapshot["accounts"]:
        program = row.get("token_program")
        if program not in counts:
            raise ValueError("rpc_unknown_token_program")
        counts[program] += 1
        address = row.get("address")
        if not isinstance(address, str) or not address or address in balances:
            raise ValueError("rpc_duplicate_or_missing_account")
        raw = base64.b64decode(row.get("data_base64", ""), validate=True)
        if len(raw) < 72 or len(raw) != row.get("data_length"):
            raise ValueError("rpc_account_data_invalid")
        balances[address] = {"amount": int.from_bytes(raw[64:72], "little"), "owner": base58_encode(raw[32:64])}
    if counts != expected:
        raise ValueError("rpc_program_count_mismatch")
    return slot, balances


def compare_inventory(das_audit, das_accounts, rpc_snapshot):
    base = {
        "schema_version": "das-rpc-holder-inventory-comparison-v1",
        "mint": das_audit.get("mint"),
        "das_last_indexed_slot": das_audit.get("last_indexed_slot"),
        "rpc_context_slot": rpc_snapshot.get("rpc_context_slot"),
        "das_reported_total": das_audit.get("total_reported"),
        "das_returned_count": das_audit.get("returned_account_count"),
        "rpc_returned_count": len(rpc_snapshot.get("accounts", [])) if isinstance(rpc_snapshot.get("accounts"), list) else None,
        "provider_enumeration_completeness": "unknown",
        "beneficial_ownership_status": "unknown",
        "circulating_supply_status": "unknown",
    }
    if das_audit.get("indexed_view_status") != "all_reported_pages_reconciled_through_last_indexed_slot":
        return {**base, "comparison_status": "unknown_das_inventory_incomplete"}
    if not isinstance(das_accounts, list) or len(das_accounts) != das_audit.get("returned_account_count"):
        return {**base, "comparison_status": "unknown_das_account_rows_missing"}
    das = {}
    for row in das_accounts:
        address, amount, owner = row.get("address"), row.get("amount_raw"), row.get("owner")
        if not isinstance(address, str) or not address or address in das or not isinstance(amount, str) or not amount.isdigit() or not isinstance(owner, str) or not owner:
            return {**base, "comparison_status": "unknown_das_account_rows_invalid"}
        das[address] = {"amount": int(amount), "owner": owner}
    try:
        rpc_slot, rpc = rpc_balances(rpc_snapshot)
    except (ValueError, TypeError, KeyError):
        return {**base, "comparison_status": "unknown_rpc_snapshot_invalid"}
    das_slot = das_audit.get("last_indexed_slot")
    only_das = sorted(set(das) - set(rpc))
    only_rpc = sorted(set(rpc) - set(das))
    result = {
        **base,
        "das_account_count": len(das),
        "rpc_account_count": len(rpc),
        "das_only_account_count": len(only_das),
        "rpc_only_account_count": len(only_rpc),
        "das_only_addresses_sample": only_das[:20],
        "rpc_only_addresses_sample": only_rpc[:20],
    }
    if das_slot != rpc_slot:
        return {**result, "comparison_status": "not_slot_aligned_diagnostic_only",
                "balance_comparison_performed": False,
                "note": "Different DAS index watermark and RPC bank slot; address differences are not treated as state mismatches."}
    mismatches = [
        {"address": address, "das_amount_raw": str(das[address]["amount"]), "rpc_amount_raw": str(rpc[address]["amount"]),\n         "das_owner": das[address]["owner"], "rpc_owner": rpc[address]["owner"]}
        for address in sorted(set(das) & set(rpc)) if das[address] != rpc[address]
    ]
    return {
        **result,
        "balance_comparison_performed": True,
        "balance_mismatch_count": len(mismatches),
        "balance_mismatch_sample": mismatches[:20],
        "comparison_status": "match" if not only_das and not only_rpc and not mismatches else "mismatch",
        "note": "Slot-aligned comparison against provider-returned inventories; this still does not prove either provider enumeration is complete."
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--das-audits", required=True)
    parser.add_argument("--das-accounts", required=True)
    parser.add_argument("--rpc-snapshots", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    audits = read_jsonl(args.das_audits)
    accounts = read_jsonl(args.das_accounts)
    snapshots = {row.get("mint"): row for row in read_jsonl(args.rpc_snapshots)}
    grouped = {}
    for row in accounts:
        grouped.setdefault(row.get("mint"), []).append(row)
    with open(args.out, "w", encoding="utf-8") as handle:
        for audit in audits:
            mint = audit.get("mint")
            snapshot = snapshots.get(mint, {})
            result = compare_inventory(audit, grouped.get(mint, []), snapshot)
            handle.write(json.dumps(result, sort_keys=True) + "\\n")


if __name__ == "__main__":
    main()
