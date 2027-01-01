#!/usr/bin/env python3
"""Derive normal Pump.fun bonding-curve route evidence from pinned security records.

This adapter does not infer route eligibility from price or reserves. It requires
both a verified Pump-owned/PDA-matched curve and a verified pre-migration state.
A migrated or completed-but-unlinked curve is not a normal bonding-curve route.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def derive_route_record(security: dict, launch: dict | None = None) -> dict:
    if not isinstance(security, dict) or not security.get("mint"):
        raise ValueError("security_record_mint_missing")
    checks = security.get("checks") or {}
    curve = checks.get("bonding_curve") or {}
    migration = checks.get("migration") or {}
    curve_status = curve.get("status")
    migration_status = migration.get("status")
    migration_state = (migration.get("evidence") or {}).get("state")

    status = "unknown"
    route_type = None
    reason = "curve_or_migration_evidence_unknown"
    if curve_status == "fail":
        status, reason = "fail", "bonding_curve_security_check_failed"
    elif curve_status == "pass" and migration_status == "pass" and migration_state == "not_migrated":
        if launch and (not launch.get("bonding_curve") or not launch.get("associated_bonding_curve")):
            status, reason = "unknown", "launch_curve_addresses_missing"
        else:
            status, route_type, reason = "pass", "normal_pumpfun_bonding_curve", "verified_pump_curve_pre_migration"
    elif migration_state == "migrated":
        status, reason = "fail", "curve_is_migrated_not_normal_bonding_curve_route"
    elif migration_status == "fail":
        status, reason = "fail", "migration_security_check_failed"

    return {
        "schema_version": "pumpfun-route-evidence-v1",
        "mint": security["mint"],
        "observed_at": security.get("observed_at"),
        "observed_slot": security.get("observed_slot"),
        "status": status,
        "route_type": route_type,
        "reason": reason,
        "source": {
            "security_policy_version": security.get("policy_version"),
            "bonding_curve_check": curve_status,
            "migration_check": migration_status,
            "migration_state": migration_state,
        },
    }


def read_jsonl(path: str) -> list[dict]:
    p = Path(path)
    if not p.exists():
        return []
    with p.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--security", required=True)
    parser.add_argument("--launches", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    launches = {row.get("mint"): row for row in read_jsonl(args.launches) if row.get("mint")}
    records = [
        derive_route_record(row, launches.get(row.get("mint")))
        for row in read_jsonl(args.security)
    ]
    Path(args.out).write_text(
        "".join(json.dumps(row, separators=(",", ":")) + "\n" for row in records),
        encoding="utf-8",
    )
    print(json.dumps({
        "route_records": len(records),
        "pass": sum(row["status"] == "pass" for row in records),
        "fail": sum(row["status"] == "fail" for row in records),
        "unknown": sum(row["status"] == "unknown" for row in records),
    }, indent=2))


if __name__ == "__main__":
    main()
