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

def latest_by_mint(rows):
    out = {}
    for row in rows:
        mint = row.get("mint")
        if not mint: continue
        stamp = parse_time(row.get("observed_at"))
        if mint not in out or (stamp or float("-inf")) > (parse_time(out[mint].get("observed_at")) or float("-inf")):
            out[mint] = row
    return out

def evaluate(launches, events, trade_events, market_rows, security_rows, policy):
    decisions = {}
    for row in events:
        if row.get("type") == "launch_filter_decision" and row.get("mint"):
            decisions[row["mint"]] = row
    market = latest_by_mint(market_rows)
    security = latest_by_mint(security_rows)
    first_trade_time = {}
    for row in trade_events:
        mint = row.get("mint")
        stamp = parse_time(row.get("received_at") or row.get("notification_received_at"))
        if mint and stamp is not None and (mint not in first_trade_time or stamp < first_trade_time[mint]):
            first_trade_time[mint] = stamp
    results = []
    for launch in launches:
        mint = launch.get("mint")
        if not mint: continue
        reasons = []
        if launch.get("mayhem_mode") is not False: reasons.append("mayhem_mode_not_verified_false")
        d = decisions.get(mint)
        if not d: reasons.append("first_2s_filter_decision_missing")
        elif d.get("passed") is not True: reasons.append("first_2s_filter_rejected")
        # Launch and first-trade receipt times are provisional age proxies; they are
        # not exact chain execution timestamps.
        launch_time = parse_time(launch.get("notification_received_at") or launch.get("block_time") or launch.get("created_at"))
        entry_time = first_trade_time.get(mint)
        if launch_time is None or entry_time is None:
            reasons.append("launch_age_unverified")
        elif entry_time - launch_time < 0 or entry_time - launch_time > int(policy.get("max_launch_age_seconds", 300)):
            reasons.append("launch_age_outside_policy")
        m = market.get(mint)
        if not m: reasons.append("market_cap_volume_evidence_missing")
        else:
            cap = m.get("market_cap_usd")
            vol = m.get("volume_30s_usd")
            min_cap = policy.get("min_market_cap_usd")
            max_cap = policy.get("max_market_cap_usd")
            min_vol = policy.get("min_volume_30s_usd")
            if any(v is None for v in (cap, vol, min_cap, max_cap, min_vol)):
                reasons.append("market_cap_or_volume_threshold_or_value_unknown")
            else:
                if not min_cap <= cap <= max_cap: reasons.append("market_cap_outside_policy")
                if vol < min_vol: reasons.append("volume_below_policy")
        s = security.get(mint)
        if not s: reasons.append("security_evidence_missing")
        else:
            checks = s.get("checks") or {}
            for name in REQUIRED_SECURITY:
                check = checks.get(name)
                status = check.get("status") if isinstance(check, dict) else None
                if status == "pass": continue
                if name == "liquidity" and status == "not_applicable":
                    migration = checks.get("migration") or {}
                    ev = migration.get("evidence") or {}
                    if migration.get("status") == "pass" and ev.get("state") == "not_migrated":
                        continue
                reasons.append("security_" + name + "_" + (status or "missing"))
        results.append({"mint": mint, "eligible": not reasons, "reasons": reasons})
    counts = Counter(reason for row in results for reason in row["reasons"])
    return {
        "schema_version": "pumpfun-full-eligibility-gate-v1",
        "policy": policy,
        "age_basis": "local notification receipt timestamps; provisional proxy, not chain execution time",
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
    p.add_argument("--policy", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--eligible-out", required=True)
    a = p.parse_args()
    policy = json.loads(Path(a.policy).read_text(encoding="utf-8"))
    result = evaluate(read_jsonl(a.launches), read_jsonl(a.events), read_jsonl(a.trade_events),
                      read_jsonl(a.market_evidence), read_jsonl(a.security_evidence), policy)
    Path(a.out).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    eligible = [row["mint"] for row in result["results"] if row["eligible"]]
    Path(a.eligible_out).write_text("".join(mint + "\n" for mint in eligible), encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k != "results"}, indent=2))
if __name__ == "__main__": main()
