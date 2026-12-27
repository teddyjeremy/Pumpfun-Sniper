#!/usr/bin/env python3
"""Matched entry-timing experiment on the same exact linear reserve chains.

Research-only. Every variant uses the same mint universe, post-trigger entry quote,
event-specific fees, adverse slippage, and fixed +8%/-5% exits.
"""
import argparse
import importlib.util
import json
import statistics
from collections import defaultdict
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "strict_chain_curve_replay", Path(__file__).with_name("strict-chain-curve-replay.py"))
BASE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BASE)

VARIANTS = {
    "first_external_buy_wait2": (2, 1),
    "second_external_buy_wait2": (2, 2),
    "third_external_buy_wait2": (2, 3),
    "first_external_buy_wait4": (4, 1),
    "first_external_buy_wait6": (6, 1),
}


def _creator_map(rows):
    result = {}
    for row in rows:
        labels = row.get("classification") or []
        if row.get("is_create_transaction") or "create" in labels:
            mint = row.get("mint")
            creator = row.get("creator_arg") or row.get("creator")
            if mint and creator:
                result.setdefault(str(mint), str(creator))
    return result


def _external_buy(row, launch_creator):
    user = row.get("user")
    return bool(user and row.get("is_buy")
                and (not row.get("creator") or str(user) != str(row["creator"]))
                and (not launch_creator or str(user) != launch_creator))


def _stats(values):
    return {
        "n": len(values),
        "positive": sum(v > 0 for v in values),
        "non_positive": sum(v <= 0 for v in values),
        "mean_net_pct_resolved_only": statistics.mean(values) if values else None,
        "median_net_pct_resolved_only": statistics.median(values) if values else None,
    }


def _evaluate(mints, rows_by_mint, chain_by_line, creators, wait, ordinal,
              stake, network_fee, slippage, tp, sl):
    trades = []
    for mint in sorted(mints):
        rows = rows_by_mint.get(mint, [])
        early = [r for r in rows if r["_ms"] <= 2000]
        if not early:
            trades.append({"mint": mint, "status": "no_entry", "reason": "no_first2s_observation"})
            continue
        screen_slot = max(r["_slot"] for r in early)
        candidates = [r for r in rows if 2000 < r["_ms"] < 10000
                      and r["_slot"] >= screen_slot + wait
                      and _external_buy(r, creators.get(mint))]
        candidates.sort(key=lambda r: (r["_ms"], r["_slot"], r["_line"]))
        if len(candidates) < ordinal:
            trades.append({"mint": mint, "status": "no_entry",
                           "reason": "trigger_not_observed", "eligible_buys": len(candidates)})
            continue
        entry = candidates[ordinal - 1]
        info = chain_by_line.get(entry["_line"])
        base = {"mint": mint, "entry_line": entry["_line"], "entry_slot": entry["_slot"],
                "entry_ms": entry["_ms"], "screen_slot": screen_slot}
        if info is None:
            trades.append({**base, "status": "unresolved",
                           "reason": "entry_not_in_linear_exact_reserve_chain"})
            continue
        chain_id, pos, chain = info
        entry_fee = BASE.event_fee_bps(entry)
        if entry_fee is None:
            trades.append({**base, "status": "unresolved", "reason": "entry_fee_schedule_missing"})
            continue
        tokens = BASE.buy_tokens(stake, *map(int, entry["_post"]), entry_fee, slippage)
        if not tokens:
            trades.append({**base, "status": "unresolved", "reason": "entry_quote_failed"})
            continue
        states, exit_state = [], None
        for event in chain[pos + 1:]:
            if int(event["slot"]) <= entry["_slot"]:
                continue
            fee_bps = BASE.event_fee_bps(event)
            if fee_bps is None:
                continue
            proceeds = BASE.sell_lamports(tokens, *map(int, event["post_state"]),
                                          fee_bps, slippage)
            if proceeds is None:
                continue
            net = ((proceeds - 2 * network_fee) / stake - 1) * 100
            state = {"slot": int(event["slot"]), "elapsed_ms": event.get("elapsed_ms"),
                     "net_pct": net, "fee_bps": fee_bps}
            states.append(state)
            if net >= tp or net <= -sl:
                exit_state = state
                break
        common = {**base, "chain_id": chain_id, "entry_fee_bps": entry_fee,
                  "entry_tokens": tokens, "later_fee_complete_states": len(states)}
        if exit_state:
            trades.append({**common, "status": "resolved",
                           "exit": "TP" if exit_state["net_pct"] >= tp else "SL",
                           "exit_slot": exit_state["slot"], "exit_ms": exit_state["elapsed_ms"],
                           "exit_net_pct": exit_state["net_pct"]})
        else:
            trades.append({**common, "status": "unresolved",
                           "reason": "no_continuous_later_slot_TP_or_SL",
                           "last_continuous_mark_net_pct": states[-1]["net_pct"] if states else None})
    return trades


def run(trade_events, reserve_chains, stake_usd=1.0, sol_usd=58.0,
        network_fee_lamports=65000, slippage_bps=100, screen_mode="all",
        take_profit_pct=8.0, stop_loss_pct=5.0):
    rows = list(BASE.load_raw(trade_events, exit_horizon_ms=0))
    rows_by_mint = defaultdict(list)
    for row in rows:
        rows_by_mint[str(row["mint"])].append(row)
    mints, _ = BASE.screen_mints(rows, screen_mode)
    chain_by_line = BASE.load_chains(reserve_chains)
    creators = _creator_map(rows)
    stake = round(stake_usd / sol_usd * BASE.LAMPORTS)
    variants = {}
    summaries = {}
    for name, (wait, ordinal) in VARIANTS.items():
        trades = _evaluate(mints, rows_by_mint, chain_by_line, creators, wait, ordinal,
                           stake, network_fee_lamports, slippage_bps,
                           take_profit_pct, stop_loss_pct)
        variants[name] = trades
        resolved = [t for t in trades if t["status"] == "resolved"]
        values = [float(t["exit_net_pct"]) for t in resolved]
        summaries[name] = {
            "candidate_universe": len(mints),
            "no_entry": sum(t["status"] == "no_entry" for t in trades),
            "entry_attempts": sum("entry_slot" in t for t in trades),
            "resolved": len(resolved),
            "entered_unresolved": sum(t["status"] == "unresolved" and "entry_slot" in t for t in trades),
            "TP": sum(t.get("exit") == "TP" for t in resolved),
            "SL": sum(t.get("exit") == "SL" for t in resolved),
            "resolved_returns": _stats(values),
            "unresolved_reasons": {
                reason: sum(t.get("reason") == reason for t in trades)
                for reason in sorted({t.get("reason") for t in trades if t.get("reason")})
            },
        }
    baseline = {t["mint"]: t for t in variants["first_external_buy_wait2"]}
    paired = {}
    for name, trades in variants.items():
        if name == "first_external_buy_wait2":
            continue
        other = {t["mint"]: t for t in trades}
        pairs = [(baseline[m], other[m]) for m in sorted(baseline)
                 if baseline[m]["status"] == other[m]["status"] == "resolved"]
        deltas = [b["exit_net_pct"] - a["exit_net_pct"] for a, b in pairs]
        paired[name] = {
            "same_mints_resolved_under_both": len(pairs),
            "variant_minus_baseline_net_pct": _stats(deltas),
            "median_entry_slot_delta": statistics.median(
                b["entry_slot"] - a["entry_slot"] for a, b in pairs) if pairs else None,
        }
    return {
        "protocol": "matched_exact_chain_entry_timing_v1",
        "assumptions": {
            "screen_mode": screen_mode,
            "same_candidate_mint_universe": True,
            "entry_window_ms": "2000 < elapsed_ms < 10000",
            "variants_wait_slots_and_buy_ordinal": VARIANTS,
            "entry_quote": "hypothetical buy at selected trigger TradeEvent post-reserves",
            "exit": "first fee-complete later-slot state reaching +8% TP or -5% SL",
            "fees": "event-specific protocol plus creator basis points",
            "network_fee_lamports_per_side": network_fee_lamports,
            "adverse_slippage_bps_each_side": slippage_bps,
            "stake_usd": stake_usd, "sol_usd": sol_usd,
            "portfolio_capacity": "not applied; per-mint execution comparison only",
            "session6_used": False,
            "limitations": [
                "constant-product reserve approximation, not an SDK quote",
                "receipt elapsed_ms and slot eligibility do not establish exact within-slot execution time",
                "only same-component fee-complete later-slot states can resolve exits",
                "unresolved paths are not assigned returns; resolved-only statistics are not cohort expectancy",
                "no priority-fee variability, ATA/rent, inclusion latency, or wallet signing",
            ],
        },
        "candidate_count": len(mints), "summaries": summaries,
        "paired_vs_baseline": paired, "trades": variants,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trade-events", required=True)
    ap.add_argument("--reserve-chains", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--stake-usd", type=float, default=1.0)
    ap.add_argument("--sol-usd", type=float, default=58.0)
    ap.add_argument("--network-fee-lamports", type=int, default=65000)
    ap.add_argument("--slippage-bps", type=int, default=100)
    ap.add_argument("--screen-mode", choices=["all", "frozen"], default="all")
    args = ap.parse_args()
    result = run(args.trade_events, args.reserve_chains, args.stake_usd, args.sol_usd,
                 args.network_fee_lamports, args.slippage_bps, args.screen_mode)
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"candidate_count": result["candidate_count"],
                      "summaries": result["summaries"],
                      "paired_vs_baseline": result["paired_vs_baseline"]}, indent=2))


if __name__ == "__main__":
    main()
