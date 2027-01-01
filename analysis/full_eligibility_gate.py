#!/usr/bin/env python3
"""Fail-closed eligibility gate for the end-to-end Pump.fun replay.

A mint is eligible only when every required discovery, age, market and security
check has point-in-time evidence. Missing evidence is UNKNOWN and blocks entry.
This module never infers safety, market cap, volume, or LP lock from price-path
rows. It consumes collector launch_filter_decision events plus explicit evidence
JSONL supplied by the collection/evidence pipeline.
"""
from __future__ import annotations
import argparse, json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

REQUIRED_SECURITY = (
    "mint_authority", "freeze_authority", "token_program", "token_extensions",
    "metadata_authority", "bonding_curve", "migration", "liquidity", "sellability",
)

def read_jsonl(path):
    if not path or not Path(path).exists():
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]

def parse_time(value):
    if not isinstance(value, str): return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None: dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except ValueError:
        return None

def latest_asof_by_mint(rows, decision_at, decision_slot=None):
    """Select only evidence observable no later than the actual decision boundary."""
    out = {}
    for row in rows:
        mint = row.get("mint")
        if not mint:
            continue
        stamp = parse_time(row.get("observed_at"))
        slot = row.get("observed_slot")
        # Evidence without a timestamp is not point-in-time evidence.
        if decision_at is None or stamp is None or stamp > decision_at:
            continue
        if decision_slot is not None:
            if not isinstance(slot, int) or slot > decision_slot:
                continue
        if mint not in out or stamp > parse_time(out[mint].get("observed_at")):
            out[mint] = row
    return out


def evaluate(launches, events, trade_events, market_rows, security_rows, policy,
             route_rows=None, creator_rows=None, execution_rows=None):
    decisions = {}
    for row in events:
        if row.get("type") == "launch_filter_decision" and row.get("mint"):
            decisions[row["mint"]] = row

    results = []
    for launch in launches:
        mint = launch.get("mint")
        if not mint:
            continue
        reasons = []
        if launch.get("mayhem_mode") is not False:
            reasons.append("mayhem_mode_not_verified_false")

        d = decisions.get(mint)
        if not d:
            reasons.append("first_2s_filter_decision_missing")
            decision_at = None
            decision_slot = None
        else:
            if d.get("passed") is not True:
                reasons.append("first_2s_filter_rejected")
            decision_at = parse_time(d.get("decision_at"))
            decision_slot = d.get("decision_slot")
            if decision_at is None:
                reasons.append("actual_decision_timestamp_missing")
            if not isinstance(decision_slot, int) or decision_slot < 0:
                reasons.append("actual_decision_slot_missing")

        stream_coverage = (d or {}).get("stream_coverage_status")
        if stream_coverage == "pass":
            stream_coverage_status = "PASS"
        elif stream_coverage == "fail":
            stream_coverage_status = "FAIL"
            reasons.append("stream_coverage_gap_or_provider_failure")
        else:
            stream_coverage_status = "UNKNOWN"
            reasons.append("stream_gap_free_coverage_not_proven")

        # The entry boundary is the recorded strategy decision, never the first
        # later trade in the archive. Require a launch block-time anchor and
        # the decision timestamp; notification receipt alone is not chain age.
        launch_block_time = launch.get("block_time")
        launch_epoch = None
        if isinstance(launch_block_time, (int, float)) and launch_block_time > 0:
            launch_epoch = float(launch_block_time)
        elif isinstance(launch_block_time, str):
            launch_epoch = parse_time(launch_block_time)
        # Parsed Streams may omit transaction blockTime. In that case accept
        # only a separately observed getBlockTime result that itself arrived
        # no later than the strategy decision and whose RPC context is not
        # ahead of the decision slot. Never backdate a later RPC response.
        if launch_epoch is None and decision_at is not None:
            launch_time_rows = [
                row for row in events
                if row.get("type") == "launch_block_time_observation"
                and row.get("mint") == mint
                and row.get("launch_block_time_seconds") is not None
            ]
            launch_time_asof = latest_asof_by_mint(launch_time_rows, decision_at, decision_slot).get(mint)
            if launch_time_asof:
                try:
                    value = float(launch_time_asof.get("launch_block_time_seconds"))
                    if value > 0:
                        launch_epoch = value
                except (TypeError, ValueError):
                    launch_epoch = None
        if decision_at is None or launch_epoch is None:
            reasons.append("launch_age_unverified")
        else:
            age = decision_at - launch_epoch
            if age < 0 or age > int(policy.get("max_launch_age_seconds", 300)):
                reasons.append("launch_age_outside_policy")

        market = latest_asof_by_mint(market_rows, decision_at, decision_slot).get(mint)
        if not market:
            reasons.append("market_cap_volume_point_in_time_evidence_missing")
        else:
            cap = market.get("market_cap_usd")
            vol = market.get("volume_30s_usd")
            min_cap = policy.get("min_market_cap_usd")
            max_cap = policy.get("max_market_cap_usd")
            min_vol = policy.get("min_volume_30s_usd")
            if any(v is None for v in (cap, vol, min_cap, max_cap, min_vol)):
                reasons.append("market_cap_or_volume_threshold_or_value_unknown")
            else:
                if not min_cap <= cap <= max_cap:
                    reasons.append("market_cap_outside_policy")
                if vol < min_vol:
                    reasons.append("volume_below_policy")
            if market.get("volume_window_seconds") != 30 or market.get("volume_unit") != "USD":
                reasons.append("rolling_volume_window_or_unit_unverified")

        security = latest_asof_by_mint(security_rows, decision_at, decision_slot).get(mint)
        if not security:
            reasons.append("security_point_in_time_evidence_missing")
        else:
            checks = security.get("checks") or {}
            for name in REQUIRED_SECURITY:
                check = checks.get(name)
                status = check.get("status") if isinstance(check, dict) else None
                if status == "pass":
                    continue
                if name == "liquidity" and status == "not_applicable":
                    migration = checks.get("migration") or {}
                    ev = migration.get("evidence") or {}
                    if migration.get("status") == "pass" and ev.get("state") == "not_migrated":
                        continue
                reasons.append("security_" + name + "_" + (status or "missing"))

        # These are independent production gates. The reserve-chain research
        # replay did not contain enough evidence to infer any of them.
        route = latest_asof_by_mint(route_rows or [], decision_at, decision_slot).get(mint)
        if not route:
            reasons.append("normal_curve_route_point_in_time_evidence_missing")
            route_status = "UNKNOWN"
        elif route.get("status") == "fail":
            reasons.append("normal_curve_route_not_verified")
            route_status = "FAIL"
        elif route.get("status") != "pass" or route.get("route_type") is None:
            reasons.append("normal_curve_route_not_verified")
            route_status = "UNKNOWN"
        elif route.get("route_type") != "normal_pumpfun_bonding_curve":
            reasons.append("normal_curve_route_not_verified")
            route_status = "FAIL"
        else:
            route_status = "PASS"

        creator = latest_asof_by_mint(creator_rows or [], decision_at, decision_slot).get(mint)
        if not creator:
            reasons.append("creator_distribution_point_in_time_evidence_missing")
            creator_status = "UNKNOWN"
        elif creator.get("distribution_status") == "pass":
            creator_status = "PASS"
        elif creator.get("distribution_status") == "fail":
            reasons.append("creator_distribution_veto")
            creator_status = "FAIL"
        else:
            reasons.append("creator_distribution_evidence_unknown")
            creator_status = "UNKNOWN"

        execution = latest_asof_by_mint(execution_rows or [], decision_at, decision_slot).get(mint)
        if not execution:
            reasons.append("fresh_exact_size_execution_quotes_missing")
            execution_status = "UNKNOWN"
        else:
            execution_reasons = []
            for side in ("buy", "sell"):
                quote_status = execution.get(side + "_quote_status")
                if quote_status != "pass":
                    execution_reasons.append(
                        side + "_quote_failed" if quote_status == "fail" else side + "_quote_status_unknown"
                    )
            quote_age = execution.get("quote_age_ms")
            if not isinstance(quote_age, (int, float)) or quote_age < 0:
                execution_reasons.append("quote_age_unknown")
            elif quote_age > 1000:
                execution_reasons.append("quote_stale")
            for key, limit in (("buy_price_impact_bps", 300), ("sell_price_impact_bps", 300),
                               ("round_trip_impact_bps", 600)):
                value = execution.get(key)
                if not isinstance(value, (int, float)) or value < 0:
                    execution_reasons.append(key + "_unknown")
                elif value > limit:
                    execution_reasons.append(key + "_over_limit")
            rr = execution.get("net_reward_risk")
            if not isinstance(rr, (int, float)) or rr < 0:
                execution_reasons.append("net_reward_risk_unknown")
            elif rr < 1.30:
                execution_reasons.append("net_reward_risk_below_1_30")
            if execution_reasons:
                reasons.extend("execution_" + item for item in execution_reasons)
                execution_status = "UNKNOWN" if any("unknown" in item for item in execution_reasons) else "FAIL"
            else:
                execution_status = "PASS"

        # Convert every gate into an auditable PASS/FAIL/UNKNOWN status.
        def status_for(prefix):
            matched = [reason for reason in reasons if reason.startswith(prefix)]
            if not matched:
                return "PASS"
            unknown_terms = ("missing", "unknown", "unverified", "not_verified")
            return "UNKNOWN" if any(any(term in reason for term in unknown_terms) for reason in matched) else "FAIL"

        market_reasons = [reason for reason in reasons if reason.startswith(
            ("market_cap_", "volume_", "rolling_volume_")
        )]
        if not market:
            market_status = "UNKNOWN"
        elif not market_reasons:
            market_status = "PASS"
        else:
            market_status = "UNKNOWN" if any(
                any(term in reason for term in ("missing", "unknown", "unverified"))
                for reason in market_reasons
            ) else "FAIL"

        gate_status = {
            "mayhem_mode": "PASS" if launch.get("mayhem_mode") is False else ("FAIL" if launch.get("mayhem_mode") is True else "UNKNOWN"),
            "first_stage_filter": status_for("first_2s_filter"),
            "decision_boundary": "PASS" if decision_at is not None and isinstance(decision_slot, int) else "UNKNOWN",
            "stream_coverage": stream_coverage_status,
            "launch_age": status_for("launch_age_"),
            "market_cap_and_rolling_volume": market_status,
            "security": status_for("security_"),
            "normal_pumpfun_curve_route": route_status,
            "creator_distribution": creator_status,
            "fresh_exact_size_execution": execution_status,
        }
        results.append({
            "mint": mint,
            "eligible": not reasons,
            "decision_at": d.get("decision_at") if d else None,
            "decision_slot": decision_slot,
            "gate_status": gate_status,
            "reasons": reasons,
        })

    counts = Counter(reason for row in results for reason in row["reasons"])
    return {
        "schema_version": "pumpfun-full-eligibility-gate-v2",
        "policy": policy,
        "age_basis": "launch block_time to recorded strategy decision_at; notification receipt is not accepted as chain launch time",
        "evidence_selection": "latest per-mint evidence with observed_at <= decision_at and observed_slot <= decision_slot; stream completeness must be independently proven",
        "launches_evaluated": len(results),
        "eligible_mints": sum(row["eligible"] for row in results),
        "blocked_mints": sum(not row["eligible"] for row in results),
        "block_reason_counts": dict(sorted(counts.items())),
        "results": results,
    }

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--launches", required=True)
    p.add_argument("--events", required=True)
    p.add_argument("--trade-events", required=True)
    p.add_argument("--market-evidence", required=True)
    p.add_argument("--security-evidence", required=True)
    p.add_argument("--route-evidence", required=False)
    p.add_argument("--creator-evidence", required=False)
    p.add_argument("--execution-evidence", required=False)
    p.add_argument("--policy", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--eligible-out", required=True)
    a = p.parse_args()
    policy = json.loads(Path(a.policy).read_text(encoding="utf-8"))
    result = evaluate(read_jsonl(a.launches), read_jsonl(a.events), read_jsonl(a.trade_events),
                      read_jsonl(a.market_evidence), read_jsonl(a.security_evidence), policy,
                      read_jsonl(a.route_evidence), read_jsonl(a.creator_evidence),
                      read_jsonl(a.execution_evidence))
    Path(a.out).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    eligible = [row["mint"] for row in result["results"] if row["eligible"]]
    Path(a.eligible_out).write_text("".join(mint + "\n" for mint in eligible), encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k != "results"}, indent=2))
if __name__ == "__main__": main()
