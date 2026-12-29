"""Deterministic JSONL batch runner for the integrated research policy.

Input is one self-contained point-in-time decision envelope per line. Output is
one auditable decision envelope per input line plus a coverage/action summary.
No network calls, signing, execution, threshold fitting or automatic retraining.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from analysis.integrated_rule_strategy import (
    evaluate_integrated_entry, evaluate_integrated_exit,
)


def read_jsonl(path):
    with Path(path).open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_number}: invalid JSON: {exc}") from exc
            if not isinstance(row, dict):
                raise ValueError(f"{path}:{line_number}: each record must be an object")
            yield line_number, row


def evaluate_record(row):
    kind = row.get("decision_type", "entry")
    common = {
        "mint": row.get("mint"),
        "decision_as_of_ms": row.get("decision_as_of_ms"),
        "observed_slot": row.get("observed_slot"),
    }
    if kind == "entry":
        result = evaluate_integrated_entry(
            market_snapshot=row.get("market_snapshot"),
            wallet_intelligence_snapshot=row.get("wallet_intelligence_snapshot"),
            causal_z_features=row.get("causal_z_features"),
            entry_family_evidence=row.get("entry_family_evidence"),
            security_evidence=row.get("security_evidence"),
            execution_evidence=row.get("execution_evidence"),
            portfolio_evidence=row.get("portfolio_evidence"),
            utility_evidence=row.get("utility_evidence"),
            minimum_volume_usd=row.get("minimum_volume_usd"),
            minimum_holdout_mints=row.get("minimum_holdout_mints"),
            **common,
        )
    elif kind == "exit":
        result = evaluate_integrated_exit(
            position_open=row.get("position_open"),
            emergency_invalidation=row.get("emergency_invalidation", False),
            flow_exhaustion_evidence=row.get("flow_exhaustion_evidence"),
            exit_quote_evidence=row.get("exit_quote_evidence"),
            continuation_utility_evidence=row.get("continuation_utility_evidence"),
            position_id=row.get("position_id"),
            minimum_holdout_mints=row.get("minimum_holdout_mints"),
            **common,
        )
    else:
        result = {"action": "abstain", "reason_codes": ["decision_type_unknown"],
                  "policy_id": "pumpfun-integrated-rule-policy-v1"}
    return {
        "schema_version": "pumpfun-integrated-decision-output-v1",
        "decision_id": row.get("decision_id"),
        "mint": row.get("mint"),
        "decision_type": kind,
        "decision_as_of_ms": row.get("decision_as_of_ms"),
        "observed_slot": row.get("observed_slot"),
        "source_manifest_sha256": row.get("source_manifest_sha256"),
        "decision": result,
    }


def run_batch(input_path, output_path, summary_path):
    counts = Counter()
    reason_counts = Counter()
    total = 0
    with Path(output_path).open("w", encoding="utf-8") as out:
        for line_number, row in read_jsonl(input_path):
            result = evaluate_record(row)
            result["input_line"] = line_number
            out.write(json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n")
            total += 1
            action = result["decision"].get("action", "unknown")
            counts[action] += 1
            reason_counts.update(result["decision"].get("reason_codes", []))
    summary = {
        "schema_version": "pumpfun-integrated-batch-summary-v1",
        "input_path": str(input_path),
        "output_path": str(output_path),
        "total_records": total,
        "action_counts": dict(sorted(counts.items())),
        "top_reason_counts": dict(reason_counts.most_common(30)),
        "live_execution_enabled": False,
        "session6_accessed": False,
    }
    Path(summary_path).write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="JSONL integrated decision envelopes")
    parser.add_argument("--output", required=True, help="JSONL decision trace output")
    parser.add_argument("--summary", required=True, help="JSON summary output")
    args = parser.parse_args()
    summary = run_batch(args.input, args.output, args.summary)
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
