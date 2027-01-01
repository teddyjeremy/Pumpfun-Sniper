#!/usr/bin/env python3
"""Convert collector raw account snapshots into fail-closed security evidence.

The collector snapshot is a transport record, not a security decision. This
adapter only reshapes it for the pinned decoder/builder and preserves its
actual RPC context slot and observation time. It never upgrades later RPC state
to the earlier strategy decision boundary.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from analysis.security_evidence_builder import build_security_evidence_records


def collector_snapshot_to_decoder_input(snapshot: dict) -> dict:
    if not isinstance(snapshot, dict):
        raise ValueError("collector_snapshot_must_be_object")
    mint = snapshot.get("mint")
    accounts = snapshot.get("accounts")
    if not isinstance(mint, str) or not isinstance(accounts, list):
        raise ValueError("collector_snapshot_mint_or_accounts_missing")

    decoded_accounts = []
    for row in accounts:
        if not isinstance(row, dict):
            continue
        role = row.get("role") or "unknown"
        account = None
        if row.get("status") == "present":
            account = {
                "owner": row.get("owner"),
                "lamports": row.get("lamports"),
                "executable": row.get("executable"),
                "space": row.get("data_length"),
                "data": [row.get("data_base64"), "base64"],
            }
        decoded_accounts.append({
            "address": row.get("address"),
            "account": account,
            "roles": [{"role": role, "mint": mint}],
        })

    context_slot = snapshot.get("rpc_context_slot")
    observed_at = snapshot.get("observed_at")
    return {
        "capture_kind": "collector_rpc_context_snapshot_not_historical_decision_state",
        "provider": "Helius Mainnet RPC",
        "method": "getMultipleAccounts",
        "captured_at": observed_at,
        "context": {"slot": context_slot},
        "selection": [{
            "mint": mint,
            "launch_signature": snapshot.get("triggering_signature"),
        }],
        "accounts": decoded_accounts,
    }


def build_records(snapshots: list[dict], decoded_rows: list[dict] | None = None) -> list[dict]:
    records = []
    decoded_by_key = {
        (row.get("mint"), row.get("triggering_signature"), row.get("rpc_context_slot")): row
        for row in (decoded_rows or [])
        if isinstance(row, dict)
    }
    for snapshot in snapshots:
        if not isinstance(snapshot, dict):
            continue
        mint = snapshot.get("mint")
        key = (mint, snapshot.get("triggering_signature"), snapshot.get("rpc_context_slot"))
        decoded_row = decoded_by_key.get(key)
        try:
            if decoded_row is None:
                adapted = collector_snapshot_to_decoder_input(snapshot)
                records.extend(build_security_evidence_records(adapted))
                continue
            context_slot = decoded_row.get("rpc_context_slot")
            captured_at = decoded_row.get("observed_at")
            decoded = {
                "items": [{
                    **item,
                    "mint": mint,
                    "context_slot": context_slot,
                    "captured_at": captured_at,
                } for item in decoded_row.get("items", [])],
            }
            raw = {
                "capture_kind": "collector_rpc_context_snapshot_not_historical_decision_state",
                "provider": "Helius Mainnet RPC",
                "method": "getMultipleAccounts",
                "captured_at": captured_at,
                "context": {"slot": context_slot},
                "selection": [{
                    "mint": mint,
                    "launch_signature": snapshot.get("triggering_signature"),
                }],
            }
            records.extend(build_security_evidence_records(raw, decoded))
        except (TypeError, ValueError, KeyError) as exc:
            if not mint:
                continue
            records.append({
                "schema_version": "pumpfun-security-evidence-v1",
                "mint": mint,
                "launch_signature": snapshot.get("triggering_signature"),
                "observed_at": snapshot.get("observed_at"),
                "observed_slot": snapshot.get("rpc_context_slot"),
                "policy_version": "pumpfun-security-policy-v1",
                "checks": {},
                "policy_decision": "abstain",
                "adapter_error": str(exc),
            })
    return records


def read_jsonl(path: str) -> list[dict]:
    p = Path(path)
    if not p.exists():
        return []
    with p.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshots", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--decoded", required=False)
    args = parser.parse_args()
    decoded_rows = read_jsonl(args.decoded) if args.decoded else None
    records = build_records(read_jsonl(args.snapshots), decoded_rows)
    Path(args.out).write_text(
        "".join(json.dumps(row, separators=(",", ":")) + "\n" for row in records),
        encoding="utf-8",
    )
    print(json.dumps({
        "snapshots": len(read_jsonl(args.snapshots)),
        "decoded_snapshots": len(decoded_rows or []),
        "security_records": len(records),
        "eligible_for_strategy_screen": sum(
            row.get("contract_evaluation", {}).get("status") == "eligible_for_strategy_screen"
            for row in records
        ),
        "abstain_or_reject": sum(
            row.get("contract_evaluation", {}).get("status") != "eligible_for_strategy_screen"
            for row in records
        ),
        "note": "RPC context later than the strategy decision remains excluded by the downstream point-in-time gate.",
    }, indent=2))


if __name__ == "__main__":
    main()
