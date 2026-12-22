#!/usr/bin/env python3
"""Reconcile Pump.fun TradeEvent fees and raw Solana transaction fees in first-10s windows."""
import argparse, json, statistics
from collections import defaultdict

LAMPORTS = 1_000_000_000

def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]

def summarize(events, name):
    rows = [e for e in events if e.get("mayhem_mode") is False
            and e.get("status", "successful") == "successful"
            and e.get("elapsed_ms") is not None and 0 <= e["elapsed_ms"] <= 10_000
            and int(e.get("sol_amount") or 0) > 0
            and e.get("user") != e.get("creator")]
    out = {"session": name, "external_trade_events": len(rows), "fee_groups": {}}
    for bps in sorted({str(e.get("fee_basis_points")) for e in rows}):
        group = [e for e in rows if str(e.get("fee_basis_points")) == bps]
        volume = sum(int(e.get("sol_amount") or 0) for e in group)
        protocol = sum(int(e.get("fee") or 0) for e in group)
        creator = sum(int(e.get("creator_fee") or 0) for e in group)
        buyback = sum(int(e.get("buyback_fee") or 0) for e in group)
        block0 = sum(int(e.get("block0_fee") or 0) for e in group)
        out["fee_groups"][bps] = {
            "events": len(group), "buys": sum(bool(e.get("is_buy")) for e in group),
            "sells": sum(not bool(e.get("is_buy")) for e in group),
            "volume_sol": volume / LAMPORTS,
            "protocol_fee_sol": protocol / LAMPORTS,
            "creator_fee_sol": creator / LAMPORTS,
            "buyback_fee_sol_subset": buyback / LAMPORTS,
            "block0_fee_sol_if_present": block0 / LAMPORTS,
            "protocol_pct": 100 * protocol / volume if volume else None,
            "creator_pct": 100 * creator / volume if volume else None,
            "protocol_plus_creator_pct": 100 * (protocol + creator) / volume if volume else None,
            "buyback_pct_of_protocol_fee": 100 * buyback / protocol if protocol else None,
        }
    return out

def d21_events(path):
    rows = []
    for tx in read_jsonl(path):
        if tx.get("status") != "successful" or tx.get("elapsed_ms") is None or not 0 <= tx["elapsed_ms"] <= 10_000:
            continue
        for ix in tx.get("trade_instructions") or []:
            a = (ix.get("decoded") or {}).get("args") or {}
            if a.get("mayhem_mode") is not False:
                continue
            rows.append({
                "mint": a.get("mint", tx.get("mint")), "signature": tx.get("signature"),
                "slot": tx.get("slot"), "elapsed_ms": tx.get("elapsed_ms"),
                "status": tx.get("status"), "mayhem_mode": False,
                "user": a.get("user"), "creator": a.get("creator"), "is_buy": a.get("is_buy"),
                "sol_amount": a.get("sol_amount"), "fee": a.get("fee"),
                "creator_fee": a.get("creator_fee"), "buyback_fee": a.get("buyback_fee"),
                "block0_fee": a.get("block0_fee"), "fee_basis_points": a.get("fee_basis_points"),
            })
    return rows

def network_summary(trade_events, raw_path):
    by_sig = defaultdict(list)
    for e in trade_events:
        if e.get("mayhem_mode") is False and e.get("status") == "successful" and e.get("elapsed_ms") is not None and 0 <= e["elapsed_ms"] <= 10_000:
            by_sig[e.get("signature")].append(e)
    raw = {r.get("signature"): r for r in read_jsonl(raw_path)}
    samples = []
    for sig, es in by_sig.items():
        r = raw.get(sig)
        if not r:
            continue
        ext = [e for e in es if e.get("user") != e.get("creator")]
        users = {e.get("user") for e in ext if e.get("user")}
        if not users:
            continue
        tx = r.get("transaction") or {}
        samples.append({"users": len(users), "fee": int(tx.get("fee") or 0),
                        "payer_is_external_buyer": tx.get("feePayer") in users})
    result = {"matched_external_trade_transactions": len(samples)}
    for label, group in [("single_external_user", [x for x in samples if x["users"] == 1]),
                         ("multi_external_user", [x for x in samples if x["users"] >= 2])]:
        fees = [x["fee"] for x in group]
        result[label] = {
            "transactions": len(group),
            "median_network_fee_sol": statistics.median(fees) / LAMPORTS if fees else None,
            "mean_network_fee_sol": statistics.mean(fees) / LAMPORTS if fees else None,
            "fee_payer_was_external_buyer": sum(x["payer_is_external_buyer"] for x in group),
        }
    return result

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dec21-tape", required=True)
    p.add_argument("--dec22-trades", required=True)
    p.add_argument("--dec22-raw", required=True)
    p.add_argument("--out")
    a = p.parse_args()
    d21 = summarize(d21_events(a.dec21_tape), "2026-12-21")
    d22_rows = read_jsonl(a.dec22_trades)
    d22 = summarize(d22_rows, "2026-12-22")
    result = {"dec21": d21, "dec22": d22,
              "dec22_raw_network_fees": network_summary(d22_rows, a.dec22_raw),
              "notes": [
                  "buyback_fee is a share/subset of protocol fee in these records; do not add it again.",
                  "95 bps corresponds to 0.95% protocol plus 0.30% creator in these samples.",
                  "195 bps corresponds to 1.95% protocol plus 0.30% creator; Dec21 exposes a 1.00% block0_fee component within protocol fee.",
                  "Network fees are transaction-level and paid by feePayer."
              ]}
    text = json.dumps(result, indent=2)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    print(text)

if __name__ == "__main__":
    main()
