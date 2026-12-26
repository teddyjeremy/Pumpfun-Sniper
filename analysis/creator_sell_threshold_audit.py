#!/usr/bin/env python3
"""Point-in-time creator-sell threshold audit on exact linear reserve chains."""
from __future__ import annotations
import argparse, json, statistics
from pathlib import Path

LAMPORTS = 1_000_000_000
SLIPPAGE_BPS = 100
NETWORK_FEE_LAMPORTS = 65_000


def read_jsonl(path):
    with Path(path).open() as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def fee(amount: int, bps: int) -> int:
    return (amount * bps + 9_999) // 10_000 if bps else 0


def buy_tokens(spend: int, x: int, y: int, fee_bps: int) -> int | None:
    net = spend * 10_000 // (10_000 + fee_bps)
    if net <= 1 or x <= 0 or y <= 0:
        return None
    tokens = (net - 1) * y // (x + net - 1)
    tokens = tokens * (10_000 - SLIPPAGE_BPS) // 10_000
    return tokens or None


def sell_lamports(tokens: int, x: int, y: int, fee_bps: int) -> int | None:
    if tokens <= 0 or x <= 0 or y <= 0:
        return None
    gross = tokens * x // (y + tokens)
    net = gross - fee(gross, fee_bps)
    return net * (10_000 - SLIPPAGE_BPS) // 10_000


def analyze_session(name, replay_path, chains_path, launches_path):
    replay = json.loads(Path(replay_path).read_text())
    trades = replay["policies"]["adaptive_combined_v3"]["trades"]
    chains = {}
    for component in read_jsonl(chains_path):
        chains.setdefault(component["mint"], []).append(component)
    launches = {r["mint"]: r for r in read_jsonl(launches_path)}
    rows, exclusions = [], {"non_entered": 0, "missing_chain": 0, "nonlinear_chain": 0,
                            "unconfirmed_creator_identity": 0, "entry_not_found": 0,
                            "missing_entry_fee_or_state": 0, "ambiguous_same_slot_v3_exit": 0}
    for trade in trades:
        if trade.get("status") not in ("resolved", "unresolved"):
            exclusions["non_entered"] += 1
            continue
        mint = trade["mint"]
        components = chains.get(mint, [])
        launch = launches.get(mint)
        if not components:
            exclusions["missing_chain"] += 1
            continue
        linear_components = [c for c in components if c.get("status") == "linear"]
        if not linear_components:
            exclusions["nonlinear_chain"] += 1
            continue
        if not launch or not launch.get("creator") or launch.get("creator") != launch.get("create_user"):
            exclusions["unconfirmed_creator_identity"] += 1
            continue
        located = None
        for component in linear_components:
            events0 = component.get("events", [])
            idx0 = next((i for i, e in enumerate(events0)
                         if e.get("input_line") == trade.get("entry_source_line")), None)
            if idx0 is not None:
                located = (component, idx0)
                break
        if located is None:
            matches = [(c, i) for c in linear_components for i, e in enumerate(c.get("events", []))
                       if int(e.get("slot", -1)) == int(trade.get("entry_slot", -2))
                       and e.get("user") == trade.get("entry_wallet") and e.get("is_buy") is True]
            if len(matches) == 1:
                located = matches[0]
        if located is None:
            exclusions["entry_not_found"] += 1
            continue
        chain, entry_idx = located
        events = chain.get("events", [])
        entry = events[entry_idx]
        if not entry.get("pre_state") or entry.get("fee_basis_points") is None or entry.get("creator_fee_basis_points") is None:
            exclusions["missing_entry_fee_or_state"] += 1
            continue
        v3_exit_slot = trade.get("exit_slot")
        if v3_exit_slot is not None and any(
            e.get("user") == launch["creator"] and e.get("is_buy") is False
            and int(e["slot"]) == int(v3_exit_slot) for e in events[entry_idx + 1:]
        ):
            exclusions["ambiguous_same_slot_v3_exit"] += 1
        x0, y0 = map(int, entry["pre_state"])
        stake = int(trade["stake_lamports"])
        entry_fee_bps = int(entry["fee_basis_points"]) + int(entry["creator_fee_basis_points"])
        tokens = buy_tokens(stake, x0, y0, entry_fee_bps)
        if not tokens:
            exclusions["missing_entry_fee_or_state"] += 1
            continue
        creator = launch["creator"]
        first = None
        for i in range(entry_idx + 1, len(events)):
            event = events[i]
            if event.get("user") != creator or event.get("is_buy") is not False:
                continue
            slot = int(event["slot"])
            if v3_exit_slot is not None and slot >= int(v3_exit_slot):
                continue
            first = (i, event)
            break
        if first is None:
            continue
        idx, trigger = first
        slot = int(trigger["slot"])
        same_slot_sells = [e for e in events if int(e["slot"]) == slot and e.get("is_buy") is False]
        creator_sol = int(trigger.get("sol_amount") or 0)
        total_sell_sol = sum(int(e.get("sol_amount") or 0) for e in same_slot_sells)
        pre, post = trigger.get("pre_state"), trigger.get("post_state")
        reserve_sol = int(pre[0]) if pre else None
        reserve_tokens = int(pre[1]) if pre else None
        price_move = None
        if pre and post and int(pre[1]) and int(post[1]):
            price_move = ((int(post[0]) / int(post[1])) / (int(pre[0]) / int(pre[1])) - 1) * 100
        next_state = next((e for e in events[idx + 1:]
                           if int(e["slot"]) > slot and e.get("post_state")
                           and e.get("fee_basis_points") is not None
                           and e.get("creator_fee_basis_points") is not None), None)
        creator_exit_pct = None
        if next_state:
            x, y = map(int, next_state["post_state"])
            exit_fee_bps = int(next_state["fee_basis_points"]) + int(next_state["creator_fee_basis_points"])
            proceeds = sell_lamports(tokens, x, y, exit_fee_bps)
            if proceeds is not None:
                creator_exit_pct = ((proceeds - 2 * NETWORK_FEE_LAMPORTS) / stake - 1) * 100
        rows.append({
            "session": name, "mint": mint, "baseline_status": trade["status"],
            "baseline_v3_pct": trade.get("exit_net_pct"), "baseline_v3_exit_slot": v3_exit_slot,
            "creator_sell_slot": slot, "creator_sell_sol": creator_sol / LAMPORTS,
            "virtual_sol_reserve_before": reserve_sol / LAMPORTS if reserve_sol else None,
            "creator_sell_sol_reserve_fraction": creator_sol / reserve_sol if reserve_sol else None,
            "creator_sell_token_reserve_fraction": int(trigger.get("token_amount") or 0) / reserve_tokens if reserve_tokens else None,
            "creator_share_same_slot_sell_sol": creator_sol / total_sell_sol if total_sell_sol else None,
            "same_slot_sell_sol": total_sell_sol / LAMPORTS,
            "creator_sell_event_price_move_pct": price_move,
            "next_later_slot_fill": next_state is not None,
            "creator_exit_net_pct": creator_exit_pct,
            "baseline_reason": trade.get("reason"),
        })
    return rows, exclusions


def summarize(rows):
    thresholds = [
        ("any creator sell", lambda r: True),
        ("sell >= 0.5% virtual SOL reserve", lambda r: (r["creator_sell_sol_reserve_fraction"] or 0) >= .005),
        ("sell >= 1% virtual SOL reserve", lambda r: (r["creator_sell_sol_reserve_fraction"] or 0) >= .01),
        ("sell >= 2% virtual SOL reserve", lambda r: (r["creator_sell_sol_reserve_fraction"] or 0) >= .02),
        ("sell >= 5% virtual SOL reserve", lambda r: (r["creator_sell_sol_reserve_fraction"] or 0) >= .05),
        ("creator >= 50% of same-slot sell SOL", lambda r: (r["creator_share_same_slot_sell_sol"] or 0) >= .5),
        ("creator >= 80% of same-slot sell SOL", lambda r: (r["creator_share_same_slot_sell_sol"] or 0) >= .8),
        ("creator tokens >= 1% virtual token reserve", lambda r: (r["creator_sell_token_reserve_fraction"] or 0) >= .01),
        ("creator tokens >= 5% virtual token reserve", lambda r: (r["creator_sell_token_reserve_fraction"] or 0) >= .05),
    ]
    out = []
    for label, predicate in thresholds:
        selected = [r for r in rows if predicate(r)]
        paired = [r for r in selected if r["baseline_v3_pct"] is not None and r["creator_exit_net_pct"] is not None]
        deltas = [r["creator_exit_net_pct"] - r["baseline_v3_pct"] for r in paired]
        out.append({"threshold": label, "triggered_positions": len(selected),
                    "paired_resolved_with_fill": len(paired),
                    "unresolved_or_no_later_fill": len(selected) - len(paired),
                    "mean_delta_pp": statistics.mean(deltas) if deltas else None,
                    "median_delta_pp": statistics.median(deltas) if deltas else None,
                    "better": sum(x > .01 for x in deltas), "worse": sum(x < -.01 for x in deltas),
                    "unchanged": sum(abs(x) <= .01 for x in deltas)})
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--session", action="append", nargs=4,
                   metavar=("NAME", "REPLAY_JSON", "CHAINS_JSONL", "LAUNCHES_JSONL"), required=True)
    p.add_argument("--output", required=True)
    a = p.parse_args()
    all_rows, all_exclusions = [], {}
    for name, replay, chains, launches in a.session:
        rows, exclusions = analyze_session(name, replay, chains, launches)
        all_rows.extend(rows)
        all_exclusions[name] = exclusions
    result = {
        "method": {
            "identity": "launch creator == create_user; creator sell user must match that identity",
            "entry": "same entry candidate and position stake as adaptive_combined_v3 portfolio replay",
            "chain": "strictly linear reserve component only; all components per mint retained",
            "trigger": "first creator sell strictly after entry and strictly before baseline v3 exit slot; unresolved baseline positions have no exit cutoff",
            "same_slot": "creator sell in same slot as v3 exit is not ordered against that exit",
            "fill": "first fee-complete reserve state in a strictly later slot",
            "fees": "event protocol + creator fee; 100 bps slippage each side; 65,000 lamports network fee each side",
            "quote": "same constant-product integer quote approximation as prior replay; not official SDK quote",
            "limitations": ["position-level matched counterfactual; no portfolio capacity reallocation",
                           "small sample; thresholds are sensitivity checks, not tuned rules",
                           "unresolved and no-fill paths remain unresolved"]
        },
        "coverage": {
            "triggered_positions": len(all_rows),
            "by_session": {s: sum(r["session"] == s for r in all_rows) for s, *_ in a.session},
            "exclusions": all_exclusions
        },
        "triggered_rows": all_rows,
        "threshold_sensitivity": summarize(all_rows)
    }
    Path(a.output).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"coverage": result["coverage"],
                      "threshold_sensitivity": result["threshold_sensitivity"]}, indent=2))


if __name__ == "__main__":
    main()
