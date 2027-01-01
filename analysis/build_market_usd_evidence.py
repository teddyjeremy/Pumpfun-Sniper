#!/usr/bin/env python3
"""Validate source-attributed point-in-time USD market evidence.

No reserve proxy, stale conversion, total-supply substitution, or incomplete
volume window is accepted. The upstream collector must provide the raw source
lineage and sample-coverage proof; this module only validates it.
"""
from __future__ import annotations
import argparse, json
from datetime import datetime, timezone
from pathlib import Path


def parse_time(value):
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return None
        return dt.timestamp()
    except (ValueError, OverflowError):
        return None


def validate_market_record(row):
    required_text = ("mint", "observed_at", "price_source", "supply_source",
                     "sol_usd_source", "volume_source", "source_record_id")
    if any(not isinstance(row.get(k), str) or not row[k].strip() for k in required_text):
        return None, "market_usd_source_or_timestamp_missing"
    observed = parse_time(row.get("observed_at"))
    if observed is None:
        return None, "market_usd_timestamp_invalid"
    slot = row.get("observed_slot")
    if not isinstance(slot, int) or isinstance(slot, bool) or slot < 0:
        return None, "market_usd_observed_slot_missing"
    cap, volume = row.get("market_cap_usd"), row.get("volume_30s_usd")
    if not isinstance(cap, (int, float)) or isinstance(cap, bool) or cap <= 0:
        return None, "point_in_time_market_cap_usd_missing_or_invalid"
    if not isinstance(volume, (int, float)) or isinstance(volume, bool) or volume < 0:
        return None, "point_in_time_volume_30s_usd_missing_or_invalid"
    if row.get("volume_window_seconds") != 30 or row.get("volume_unit") != "USD":
        return None, "rolling_volume_window_or_unit_unverified"
    if row.get("sample_coverage") != "complete":
        return None, "usd_volume_sample_coverage_incomplete"
    sample_count, expected_count = row.get("volume_sample_count"), row.get("volume_expected_sample_count")
    if (not isinstance(sample_count, int) or isinstance(sample_count, bool) or sample_count <= 0
            or not isinstance(expected_count, int) or isinstance(expected_count, bool)
            or expected_count <= 0 or sample_count != expected_count):
        return None, "usd_volume_sample_count_mismatch"
    if row.get("supply_basis") != "circulating_supply":
        return None, "circulating_supply_basis_unverified"

    timestamps = {}
    for field, error in (
        ("sol_usd_timestamp", "contemporaneous_sol_usd_timestamp_missing"),
        ("price_timestamp", "token_price_timestamp_missing"),
        ("supply_observed_at", "circulating_supply_timestamp_missing"),
        ("volume_window_start", "usd_volume_window_start_missing"),
        ("volume_window_end", "usd_volume_window_end_missing"),
    ):
        value = parse_time(row.get(field))
        if value is None:
            return None, error
        timestamps[field] = value

    # Token and SOL/USD marks must be contemporaneous with the market
    # observation. Supply must be observed no later than the mark and be fresh.
    if abs(timestamps["sol_usd_timestamp"] - observed) > 2:
        return None, "sol_usd_observation_stale_or_misaligned"
    if abs(timestamps["price_timestamp"] - observed) > 2:
        return None, "token_price_observation_stale_or_misaligned"
    if timestamps["supply_observed_at"] > observed or observed - timestamps["supply_observed_at"] > 30:
        return None, "circulating_supply_observation_stale_or_future"
    if abs(timestamps["volume_window_end"] - observed) > 2:
        return None, "usd_volume_window_end_misaligned"
    if abs((timestamps["volume_window_end"] - timestamps["volume_window_start"]) - 30) > 0.001:
        return None, "usd_volume_window_duration_invalid"

    normalized = {
        "schema_version": "pumpfun-market-usd-evidence-v2",
        "mint": row["mint"], "observed_at": row["observed_at"], "observed_slot": slot,
        "market_cap_usd": float(cap), "volume_30s_usd": float(volume),
        "volume_window_seconds": 30, "volume_unit": "USD",
        "supply_basis": "circulating_supply",
        "price_source": row["price_source"], "price_timestamp": row["price_timestamp"],
        "supply_source": row["supply_source"], "supply_observed_at": row["supply_observed_at"],
        "sol_usd_source": row["sol_usd_source"], "sol_usd_timestamp": row["sol_usd_timestamp"],
        "volume_source": row["volume_source"], "volume_window_start": row["volume_window_start"],
        "volume_window_end": row["volume_window_end"],
        "volume_sample_count": sample_count, "volume_expected_sample_count": expected_count,
        "sample_coverage": "complete", "source_record_id": row["source_record_id"],
        "evidence_class": "source_attributed_point_in_time_usd",
    }
    return normalized, None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--audit-out", required=True)
    a = p.parse_args()
    source = Path(a.source)
    rows = ([json.loads(line) for line in source.read_text(encoding="utf-8").splitlines() if line.strip()]
            if source.exists() else [])
    accepted, rejected = [], []
    for row in rows:
        normalized, reason = validate_market_record(row)
        if normalized:
            accepted.append(normalized)
        else:
            rejected.append({"mint": row.get("mint"), "reason": reason})
    Path(a.out).write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in accepted), encoding="utf-8")
    Path(a.audit_out).write_text(json.dumps({
        "schema_version": "pumpfun-market-usd-evidence-audit-v2",
        "source_file": str(source), "source_rows": len(rows),
        "accepted_rows": len(accepted), "rejected_rows": len(rejected),
        "rejection_reasons": rejected,
        "policy": "source-attributed circulating supply; token and SOL/USD marks within 2 seconds; exact complete 30-second USD volume window; no reserve proxies",
    }, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"source_rows": len(rows), "accepted_rows": len(accepted),
                      "rejected_rows": len(rejected)}, indent=2))


if __name__ == "__main__":
    main()
