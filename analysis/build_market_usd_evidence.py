#!/usr/bin/env python3
"""Validate externally sourced point-in-time USD market evidence.

This adapter never converts native-SOL volume using a current price, never
uses virtual-reserve ratios as market cap, and never treats total supply as
circulating supply. Only explicit source records with complete provenance are
forwarded to the production gate.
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
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except ValueError:
        return None


def validate_market_record(row):
    required_text = ("mint", "observed_at", "price_source", "supply_source", "sol_usd_source")
    if any(not isinstance(row.get(k), str) or not row[k].strip() for k in required_text):
        return None, "market_usd_source_or_timestamp_missing"
    if parse_time(row.get("observed_at")) is None:
        return None, "market_usd_timestamp_invalid"
    slot = row.get("observed_slot")
    if not isinstance(slot, int) or slot < 0:
        return None, "market_usd_observed_slot_missing"
    cap, volume = row.get("market_cap_usd"), row.get("volume_30s_usd")
    if not isinstance(cap, (int, float)) or cap <= 0:
        return None, "point_in_time_market_cap_usd_missing_or_invalid"
    if not isinstance(volume, (int, float)) or volume < 0:
        return None, "point_in_time_volume_30s_usd_missing_or_invalid"
    if row.get("volume_window_seconds") != 30 or row.get("volume_unit") != "USD":
        return None, "rolling_volume_window_or_unit_unverified"
    if row.get("sample_coverage") != "complete":
        return None, "usd_volume_sample_coverage_incomplete"
    if row.get("supply_basis") != "circulating_supply":
        return None, "circulating_supply_basis_unverified"
    if row.get("sol_usd_timestamp") is None or parse_time(row.get("sol_usd_timestamp")) is None:
        return None, "contemporaneous_sol_usd_timestamp_missing"
    if row.get("price_timestamp") is None or parse_time(row.get("price_timestamp")) is None:
        return None, "token_price_timestamp_missing"
    if row.get("supply_observed_at") is None or parse_time(row.get("supply_observed_at")) is None:
        return None, "circulating_supply_timestamp_missing"
    normalized = {
        "schema_version": "pumpfun-market-usd-evidence-v1",
        "mint": row["mint"],
        "observed_at": row["observed_at"],
        "observed_slot": slot,
        "market_cap_usd": float(cap),
        "volume_30s_usd": float(volume),
        "volume_window_seconds": 30,
        "volume_unit": "USD",
        "supply_basis": "circulating_supply",
        "price_source": row["price_source"],
        "price_timestamp": row["price_timestamp"],
        "supply_source": row["supply_source"],
        "supply_observed_at": row["supply_observed_at"],
        "sol_usd_source": row["sol_usd_source"],
        "sol_usd_timestamp": row["sol_usd_timestamp"],
        "sample_coverage": "complete",
        "source_record_id": row.get("source_record_id"),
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
        "schema_version": "pumpfun-market-usd-evidence-audit-v1",
        "source_file": str(source),
        "source_rows": len(rows),
        "accepted_rows": len(accepted),
        "rejected_rows": len(rejected),
        "rejection_reasons": rejected,
        "policy": "no reserve-proxy market cap and no native-SOL-to-USD conversion without timestamped SOL/USD samples",
    }, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"source_rows": len(rows), "accepted_rows": len(accepted),
                      "rejected_rows": len(rejected)}, indent=2))


if __name__ == "__main__":
    main()
