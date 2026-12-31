"""Build source-attributed security records from captured live account snapshots.

The builder preserves the RPC context slot and the triggering/decision slots.
It does not configure freshness, liquidity-lock or sellability policy. A
historical record is diagnostic only and remains unknown without an approved
maximum-age policy.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from analysis.security_evidence_builder import build_security_evidence_records
from analysis.security_evidence_point_in_time import classify_security_evidence
from analysis.security_fixture_decoder import decode_snapshot


def adapt_raw_snapshot(raw: dict) -> dict:
    mint = raw.get("mint")
    accounts = []
    for row in raw.get("accounts", []):
        if not isinstance(row, dict):
            continue
        encoded = row.get("data_base64")
        if row.get("status") != "present" or not isinstance(encoded, str):
            continue
        accounts.append({
            "address": row.get("address"),
            "account": {
                "owner": row.get("owner"),
                "lamports": row.get("lamports"),
                "executable": row.get("executable"),
                "data": [encoded, "base64"],
            },
            "roles": [{"role": row.get("role", "unknown"), "mint": mint}],
        })
    return {
        "schema_version": "pumpfun-security-live-adapter-input-v1",
        "provider": "helius",
        "method": "getMultipleAccounts",
        "captured_at": raw.get("observed_at"),
        "capture_kind": raw.get("snapshot_kind"),
        "context": {"slot": raw.get("rpc_context_slot")},
        "selection": ([{
            "mint": mint,
            "launch_signature": raw.get("triggering_signature"),
        }] if isinstance(mint, str) and mint else []),
        "accounts": accounts,
    }


def build_records(snapshot: dict) -> list[dict]:
    adapted = adapt_raw_snapshot(snapshot)
    decoded = decode_snapshot(adapted)
    records = build_security_evidence_records(adapted, decoded)
    for record in records:
        record["source_snapshot_status"] = snapshot.get("status")
        record["source_snapshot_reason_codes"] = snapshot.get("reason_codes", [])
        record["source_snapshot_kind"] = snapshot.get("snapshot_kind")
        record["source_capture_id"] = snapshot.get("capture_id")
        record["source_triggering_slot"] = snapshot.get("triggering_slot")
        record["source_decision_slot"] = snapshot.get("decision_slot")
        record["source_rpc_context_slot"] = snapshot.get("rpc_context_slot")
        record["source_account_count"] = len(snapshot.get("accounts", []))
        record["source_present_account_count"] = sum(
            1 for row in snapshot.get("accounts", [])
            if isinstance(row, dict) and row.get("status") == "present"
        )
    return records


def build_file(source_path: Path, output_path: Path, summary_path: Path) -> dict:
    counts = Counter()
    check_counts = {}
    total = 0
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with source_path.open(encoding="utf-8") as source, output_path.open("w", encoding="utf-8") as target:
        for line_no, line in enumerate(source, 1):
            if not line.strip():
                continue
            snapshot = json.loads(line)
            if not isinstance(snapshot, dict):
                raise ValueError(f"{source_path}:{line_no}: expected object")
            for record in build_records(snapshot):
                target.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
                total += 1
                counts["source_snapshot_" + str(record.get("source_snapshot_status") or "unknown")] += 1
                counts["contract_" + str((record.get("contract_evaluation") or {}).get("status") or "unknown")] += 1
                counts["policy_" + str(record.get("policy_decision") or "unknown")] += 1
                counts["future_context_after_decision"] += int(
                    type(record.get("source_decision_slot")) is int
                    and type(record.get("observed_slot")) is int
                    and record["observed_slot"] > record["source_decision_slot"]
                )
                diagnostic = classify_security_evidence(
                    record, decision_id=f"snapshot:{line_no}", mint=record.get("mint"),
                    decision_slot=record.get("source_decision_slot"),
                )
                counts["point_in_time_" + diagnostic["status"]] += 1
                for name, check in record.get("checks", {}).items():
                    status = check.get("status", "unknown")
                    check_counts[name] = check_counts.get(name, Counter())
                    check_counts[name][status] += 1
    summary = {
        "schema_version": "pumpfun-live-security-evidence-build-summary-v1",
        "raw_snapshots_processed": sum(counts.values()) - sum(
            counts[k] for k in counts if k.startswith("contract_")
            or k.startswith("policy_") or k.startswith("point_in_time_")
            or k == "future_context_after_decision"
        ),
        "security_records_written": total,
        "counts": dict(sorted(counts.items())),
        "check_status_counts": {
            name: dict(sorted(values.items())) for name, values in sorted(check_counts.items())
        },
        "policy_authorizations": 0,
        "freshness_policy": "not_configured",
        "interpretation": (
            "Source-attributed account-state diagnostics only. Prior evidence is not accepted as fresh "
            "without an approved maximum-age policy; future-context evidence is rejected."
        ),
    }
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshots", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--summary", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(build_file(args.snapshots, args.output, args.summary), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
