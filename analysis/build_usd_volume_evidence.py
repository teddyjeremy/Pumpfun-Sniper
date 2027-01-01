#!/usr/bin/env python3
"""Build point-in-time USD gross-volume evidence from Pump TradeEvents and Pyth.

This adapter never upgrades observed rows to complete coverage unless the
collector supplies an explicit provider-backed stream_coverage_status=pass.
The current collector emits unknown, so current real sessions remain blocked.
"""
from __future__ import annotations
import argparse, json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

WSOL = "So11111111111111111111111111111111111111112"


def epoch(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return None
        return dt.timestamp()
    except (ValueError, OverflowError):
        return None


def read_jsonl(path):
    p = Path(path)
    if not p.exists():
        return []
    rows = []
    for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{n}: invalid JSON: {exc}") from exc
    return rows


def build_volume_records(trades, oracle_rows, decisions):
    oracle = []
    for row in oracle_rows:
        if row.get("status") != "pass" or row.get("provider") != "pyth_hermes":
            continue
        published = epoch(row.get("observed_at"))
        received = epoch(row.get("received_at"))
        price = row.get("price_usd")
        if published is None or received is None or received < published:
            continue
        if not isinstance(price, (int, float)) or isinstance(price, bool) or price <= 0:
            continue
        oracle.append((published, received, float(price), row))
    oracle.sort(key=lambda x: (x[0], x[1]))

    by_mint = defaultdict(list)
    rejected = defaultdict(int)
    for row in trades:
        mint = row.get("mint")
        if not isinstance(mint, str) or not mint:
            continue
        if row.get("status") != "successful":
            rejected["failed_trade_event"] += 1
            continue
        if row.get("quote_mint") != WSOL:
            rejected["non_wsol_quote_asset_or_unknown"] += 1
            continue
        ts = epoch(row.get("timestamp"))
        slot = row.get("slot")
        try:
            lamports = int(row.get("sol_amount"))
        except (TypeError, ValueError):
            lamports = -1
        if ts is None or not isinstance(slot, int) or isinstance(slot, bool) or slot < 0 or lamports < 0:
            rejected["invalid_trade_event_timestamp_slot_or_sol_amount"] += 1
            continue
        by_mint[mint].append((ts, slot, lamports, row))

    out = []
    for decision in decisions:
        if decision.get("type") != "launch_filter_decision":
            continue
        mint = decision.get("mint")
        decision_at = epoch(decision.get("decision_at"))
        decision_slot = decision.get("decision_slot")
        coverage = decision.get("stream_coverage_status", "unknown")
        if not isinstance(mint, str) or not mint or decision_at is None or not isinstance(decision_slot, int):
            continue
        eligible_events = []
        for ts, slot, lamports, row in by_mint.get(mint, []):
            if slot > decision_slot or ts > decision_at or ts < decision_at - 30:
                continue
            eligible_events.append((ts, slot, lamports, row))
        eligible_events.sort(key=lambda x: (x[0], x[1], str(x[3].get("signature")), x[3].get("instruction_index") or -1))
        total_usd = 0.0
        joined = []
        missing_oracle = 0
        for ts, slot, lamports, row in eligible_events:
            # Use only an oracle observation already published by the event's
            # on-chain timestamp and received by the local decision boundary.
            candidates = [x for x in oracle if x[0] <= ts and x[1] <= decision_at and ts - x[0] <= 2.0]
            if not candidates:
                missing_oracle += 1
                continue
            pub, received, price, source = candidates[-1]
            sol = lamports / 1_000_000_000
            usd = sol * price
            total_usd += usd
            joined.append({
                "signature": row.get("signature"),
                "slot": slot,
                "instruction_index": row.get("instruction_index"),
                "event_timestamp": datetime.fromtimestamp(ts, timezone.utc).isoformat(),
                "sol_amount_lamports": str(lamports),
                "sol_usd_price": price,
                "sol_usd_publish_time": source.get("observed_at"),
                "sol_usd_received_at": source.get("received_at"),
                "volume_usd": usd,
            })
        # Observed count is not the expected count. A PASS requires external
        # provider/collector proof of gap-free event delivery, not local counts.
        complete = coverage == "pass" and missing_oracle == 0 and bool(eligible_events)
        latest_event_ts = max((x[0] for x in eligible_events), default=None)
        row = {
            "schema_version": "pumpfun-volume-usd-evidence-v1",
            "mint": mint,
            "decision_at": decision.get("decision_at"),
            "decision_slot": decision_slot,
            "window_seconds": 30,
            "window_start": datetime.fromtimestamp(decision_at - 30, timezone.utc).isoformat(),
            "window_end": datetime.fromtimestamp(decision_at, timezone.utc).isoformat(),
            "volume_30s_usd_observed": total_usd,
            "quote_asset": "native_SOL_wrapped_SOL_mint",
            "observed_trade_event_count": len(eligible_events),
            "oracle_joined_event_count": len(joined),
            "oracle_missing_event_count": missing_oracle,
            "sample_coverage": "complete" if complete else "unknown",
            "stream_coverage_status": coverage,
            "status": "pass" if complete else "unknown",
            "reason": None if complete else (
                "provider_backed_stream_completeness_not_proven" if coverage != "pass"
                else "one_or_more_trade_events_lack_causal_fresh_SOL_USD_observation"
                if missing_oracle else "no_trade_events_in_window"
            ),
            "source": "helius_parsed_stream_pumpfun_tradeevent_plus_pyth_hermes",
            "event_lineage": joined,
            "limitations": [
                "Gross native-SOL trade volume only; buy and sell sides both count.",
                "Every trade is converted using the latest Pyth observation published no later than that event and received by decision time, at most two seconds old.",
                "A provider-backed gap-free event watermark is required for complete coverage.",
                "This is not market cap, net inflow, executable liquidity, or token/USD price.",
                "No circulating-supply inference is made.",
            ],
        }
        out.append(row)
    return out, dict(rejected)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--trade-events", required=True)
    p.add_argument("--sol-usd", required=True)
    p.add_argument("--events", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--audit-out", required=True)
    a = p.parse_args()
    trades, oracle, events = read_jsonl(a.trade_events), read_jsonl(a.sol_usd), read_jsonl(a.events)
    rows, rejected = build_volume_records(trades, oracle, events)
    Path(a.out).write_text("".join(json.dumps(x, separators=(",", ":")) + "\n" for x in rows), encoding="utf-8")
    audit = {
        "schema_version": "pumpfun-volume-usd-audit-v1",
        "trade_event_rows": len(trades), "valid_pyth_observations": sum(x.get("status") == "pass" for x in oracle),
        "decision_rows": len(rows), "complete_volume_rows": sum(x["status"] == "pass" for x in rows),
        "unknown_volume_rows": sum(x["status"] != "pass" for x in rows),
        "rejected_trade_event_reasons": rejected,
        "policy": "causal <=2s Pyth SOL/USD join; 30s gross SOL volume; fail closed without provider-backed stream completeness",
    }
    Path(a.audit_out).write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in audit.items() if k != "rejected_trade_event_reasons"}, indent=2))


if __name__ == "__main__":
    main()
