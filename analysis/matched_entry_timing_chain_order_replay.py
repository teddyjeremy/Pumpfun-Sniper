#!/usr/bin/env python3
"""Matched entry timing using reserve-chain order instead of receipt arrival order.

The 2s/10s window remains a provisional local-receipt observation window.
Within that window, candidate transactions are ordered by slot and by exact
reserve-chain position for same-slot transactions in the same linear component.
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


def _ordered_candidate_transactions(rows, chain_by_line, launch_creator, screen_slot, wait):
    eligible = [
        row for row in rows
        if 2000 < row["_ms"] < 10000
        and row["_slot"] >= screen_slot + wait
        and _external_buy(row, launch_creator)
    ]
    by_signature = defaultdict(list)
    for row in eligible:
        signature = row.get("signature")
        if not signature:
            return None, "candidate_signature_missing", len(eligible)
        by_signature[str(signature)].append(row)

    transactions = []
    for signature, trigger_rows in by_signature.items():
        transaction_rows = [r for r in rows if str(r.get("signature")) == signature]
        mapped = [(r, chain_by_line.get(r["_line"])) for r in transaction_rows]
        if any(info is None for _, info in mapped):
            return None, "candidate_transaction_not_in_linear_chain", len(eligible)
        chain_ids = {info[0] for _, info in mapped}
        if len(chain_ids) != 1:
            return None, "candidate_transaction_spans_components", len(eligible)
        chain_id = next(iter(chain_ids))
        positions = {r["_line"]: info[1] for r, info in mapped}
        trigger_row = min(trigger_rows, key=lambda r: positions[r["_line"]])
        final_row = max(transaction_rows, key=lambda r: positions[r["_line"]])
        slots = {r["_slot"] for r in transaction_rows}
        if len(slots) != 1:
            return None, "signature_has_inconsistent_slots", len(eligible)
        transactions.append({
            "signature": signature,
            "slot": next(iter(slots)),
            "chain_id": chain_id,
            "trigger_pos": positions[trigger_row["_line"]],
            "trigger_row": trigger_row,
            "entry_row": final_row,
            "entry_pos": positions[final_row["_line"]],
        })

    by_slot = defaultdict(list)
    for transaction in transactions:
        by_slot[transaction["slot"]].append(transaction)
    ordered = []
    for slot in sorted(by_slot):
        group = by_slot[slot]
        if len(group) > 1:
            chain_ids = {item["chain_id"] for item in group}
            if len(chain_ids) != 1:
                return None, "same_slot_candidates_across_components", len(eligible)
            group.sort(key=lambda item: item["trigger_pos"])
        ordered.extend(group)
    return ordered, None, len(eligible)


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
        candidates, reason, eligible_count = _ordered_candidate_transactions(
            rows, chain_by_line, creators.get(mint), screen_slot, wait)
        if reason:
            trades.append({"mint": mint, "status": "no_entry", "reason": reason,
                           "eligible_external_buy_events": eligible_count})
            continue
        if len(candidates) < ordinal:
            trades.append({"mint": mint, "status": "no_entry",
                           "reason": "trigger_not_observed",
                           "eligible_external_buy_transactions": len(candidates)})
            continue
        trigger = candidates[ordinal - 1]
        entry = trigger["entry_row"]
        info = chain_by_line.get(entry["_line"])
        chain_id, pos, chain = info
        entry_fee = BASE.event_fee_bps(entry)
        common = {
            "mint": mint, "trigger_signature": trigger["signature"],
            "trigger_line": trigger["trigger_row"]["_line"],
            "trigger_slot": trigger["slot"],
            "trigger_receipt_elapsed_ms": trigger["trigger_row"]["_ms"],
            "entry_line": entry["_line"], "entry_slot": entry["_slot"],
            "entry_receipt_elapsed_ms": entry["_ms"],
            "entry_chain_position": pos, "chain_id": chain_id,
            "trigger_order_source": "slot_then_linear_reserve_chain_position",
            "same_transaction_trade_events": sum(
                1 for r in rows if str(r.get("signature")) == trigger["signature"]
            ),
        }
        if entry_fee is None:
            trades.append({**common, "status": "unresolved", "reason": "entry_fee_schedule_missing"})
            continue
        tokens = BASE.buy_tokens(stake, *map(int, entry["_post"]), entry_fee, slippage)
        if not tokens:
            trades.append({**common, "status": "unresolved", "reason": "entry_quote_failed"})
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
            state = {"slot": int(event["slot"]), "net_pct": net, "fee_bps": fee_bps}
            states.append(state)
            if net >= tp or net <= -sl:
                exit_state = state
                break
        common.update({"entry_fee_bps": entry_fee, "entry_tokens": tokens,
                       "later_fee_complete_states": len(states)})
        if exit_state:
            trades.append({**common, "status": "resolved",
                           "exit": "TP" if exit_state["net_pct"] >= tp else "SL",
                           "exit_slot": exit_state["slot"], "exit_net_pct": exit_state["net_pct"]})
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
    variants, summaries = {}, {}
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
            "unorderable_abstentions": sum(
                t["status"] == "no_entry" and t.get("reason", "").startswith(
                    ("candidate_", "same_slot_", "signature_"))
                for t in trades
            ),
            "entry_attempts": sum("entry_slot" in t for t in trades),
            "resolved": len(resolved),
            "entered_unresolved": sum(t["status"] == "unresolved" and "entry_slot" in t for t in trades),
            "TP": sum(t.get("exit") == "TP" for t in resolved),
            "SL": sum(t.get("exit") == "SL" for t in resolved),
            "resolved_returns": _stats(values),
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
        }
    return {
        "protocol": "matched_chain_order_entry_timing_v1",
        "assumptions": {
            "same_candidate_mint_universe": True,
            "provisional_receipt_window_ms": "2000 < elapsed_ms < 10000",
            "screen_slot": "latest observed slot among rows in the provisional first 2s window",
            "wait_slots_and_buy_ordinal": VARIANTS,
            "trigger_order": "slot ascending; within a slot, linear reserve-chain position; multiple TradeEvents in one signature are one candidate transaction",
            "entry_quote": "post-reserve state after the final same-mint TradeEvent in the trigger transaction",
            "exit": "first fee-complete later-slot state reaching +8% TP or -5% SL in the same linear reserve component",
            "fees": "event-specific protocol plus creator basis points; fixed network fee remains a proxy",
            "network_fee_lamports_per_side": network_fee_lamports,
            "adverse_slippage_bps_each_side": slippage_bps,
            "stake_usd": stake_usd, "sol_usd": sol_usd,
            "portfolio_capacity": "not applied; per-mint execution comparison only",
            "session6_used": False,
            "limitations": [
                "receipt timestamps still define provisional 2s/10s eligibility and are not chain execution time",
                "candidate triggers that cannot be mapped into a linear reserve component cause abstention",
                "same-slot candidate transactions in different components cause abstention",
                "disconnected components cannot be ordered; no transaction_index or blockTime is present in these archives",
                "constant-product reserve approximation, not SDK quote or signed transaction simulation",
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
