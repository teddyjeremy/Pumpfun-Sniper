#!/usr/bin/env python3
"""Reproduce the first-10s creator-flow cohort audit.

Usage: python analysis/creator-flow-cohort-audit.py PATH_TO_SESSION_DIRECTORY
"""
import argparse, json, collections, statistics
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("session_dir", type=Path)
root = p.parse_args().session_dir

def load(name):
    with (root / name).open() as f:
        return [json.loads(line) for line in f if line.strip()]

launches, trades, events = load("launches.jsonl"), load("trade_events.jsonl"), load("events.jsonl")
mayhem = {e["mint"] for e in events if e.get("type") == "mayhem_launch_excluded"}
by = collections.defaultdict(list)
for t in trades:
    if t.get("mayhem_mode") is False and t.get("status") == "successful":
        by[t["mint"]].append(t)

normal = []
for launch in launches:
    mint, ts = launch["mint"], by[launch["mint"]]
    if mint in mayhem:
        continue
    if launch.get("create_instruction_name") == "create_v2":
        creates = [t for t in ts if t.get("is_create_transaction")]
        if creates and all(t.get("mayhem_mode") is False for t in creates):
            normal.append(launch)
    elif ts and any(t.get("mayhem_mode") is False for t in ts):
        normal.append(launch)

def elapsed(t): return int(t.get("elapsed_ms") or 0) / 1000
def sol(t): return int(t.get("sol_amount") or 0) / 1e9
def price(t):
    vs, vt = int(t.get("virtual_sol_reserves") or 0), int(t.get("virtual_token_reserves") or 0)
    return vs / vt if vs > 0 and vt > 0 else None

rows, ratios = [], []
for launch in normal:
    mint = launch["mint"]
    creator = launch.get("creator") or launch.get("create_user")
    ts = sorted(by[mint], key=lambda t: (elapsed(t), int(t.get("instruction_index") or 0), int(t.get("inner_instruction_index") or 0)))
    window = [t for t in ts if 0 <= elapsed(t) <= 10]
    c2 = [t for t in window if t.get("user") == creator and elapsed(t) <= 2]
    c10 = [t for t in window if t.get("user") == creator]
    ext2 = [t for t in window if t.get("user") != creator and elapsed(t) <= 2]
    buys = [t for t in ext2 if t.get("is_buy") is True]
    entry = next((t for t in window if elapsed(t) >= 2 and t.get("user") != creator and t.get("is_buy") is True and price(t)), None)
    forward = None
    if entry:
        later = [t for t in window if elapsed(t) > elapsed(entry) and price(t)]
        if later:
            forward = (price(later[-1]) / price(entry) - 1) * 100
    rows.append({
        "mint": mint,
        "creator_sell_2s": any(t.get("is_buy") is False for t in c2),
        "creator_sell_10s": any(t.get("is_buy") is False for t in c10),
        "external_buy_sol_2s": sum(sol(t) for t in buys),
        "entry_and_later_mark": forward is not None,
        "forward_mark_return_pct": forward,
    })
    for t in c10:
        if t.get("is_buy") is False:
            reserve = int(t.get("virtual_sol_reserves") or 0) / 1e9
            if reserve > 0:
                ratios.append(sol(t) / reserve * 100)

print("Covered normal launches:", len(normal))
print("Creator sell in first 2s:", sum(r["creator_sell_2s"] for r in rows))
print("Creator sell in first 10s:", sum(r["creator_sell_10s"] for r in rows))
print("Creator sells with reserve denominator:", len(ratios))
if ratios:
    print("Creator sell/reserve median %.3f%%; p90 %.3f%%" % (
        statistics.median(ratios), sorted(ratios)[int(.9 * (len(ratios)-1))]))

for flag in (True, False):
    vals = [r["forward_mark_return_pct"] for r in rows
            if r["creator_sell_2s"] == flag and r["entry_and_later_mark"]]
    if vals:
        print("creator_sell_2s=%s n=%d median=%.2f%% mean=%.2f%% positive=%.1f%%" % (
            flag, len(vals), statistics.median(vals), statistics.mean(vals),
            sum(v > 0 for v in vals) / len(vals) * 100))

print("Coarse external-buy-volume strata (descriptive only):")
bands = (("<1 SOL", lambda v: v < 1), ("1-3 SOL", lambda v: 1 <= v < 3),
         ("3-6 SOL", lambda v: 3 <= v < 6), (">=6 SOL", lambda v: v >= 6))
for label, predicate in bands:
    for flag in (True, False):
        vals = [r["forward_mark_return_pct"] for r in rows
                if r["creator_sell_2s"] == flag and r["entry_and_later_mark"]
                and predicate(r["external_buy_sol_2s"])]
        if vals:
            print("%s creator_sell=%s n=%d median=%.2f%% mean=%.2f%% positive=%.1f%%" % (
                label, flag, len(vals), statistics.median(vals), statistics.mean(vals),
                sum(v > 0 for v in vals) / len(vals) * 100))
