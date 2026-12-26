#!/usr/bin/env python3
"""Corrected creator-sell exit counterfactual using the actual post-entry reserve state.

This is a matched audit of already-admitted positions from the adaptive_combined_v3
portfolio replay. It deliberately does not invent fills for capacity-abstained entries.
"""
import argparse
import json
import statistics
from pathlib import Path

LAMPORTS = 1_000_000_000
SLIPPAGE_BPS = 100
NETWORK_FEE_LAMPORTS = 65_000
THRESHOLDS = (0.005, 0.01, 0.02)


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def fee_bps(event):
    protocol = event.get("fee_basis_points")
    creator = event.get("creator_fee_basis_points")
    if protocol is None or creator is None:
        return None
    return int(protocol) + int(creator)


def fee(amount, bps):
    return (amount * bps + 9_999) // 10_000 if bps else 0


def buy_tokens(spend, x, y, fee_schedule, slippage_bps=SLIPPAGE_BPS):
    net = spend * 10_000 // (10_000 + fee_schedule)
    if net <= 1 or x <= 0 or y <= 0:
        return None
    tokens = (net - 1) * y // (x + net - 1)
    tokens = tokens * (10_000 - slippage_bps) // 10_000
    return tokens or None


def sell_lamports(tokens, x, y, fee_schedule, slippage_bps=SLIPPAGE_BPS):
    if tokens <= 0 or x <= 0 or y <= 0:
        return None
    gross = tokens * x // (y + tokens)
    net = gross - fee(gross, fee_schedule)
    return net * (10_000 - slippage_bps) // 10_000


def locate_entry(trade, components):
    component = components.get(trade.get("chain_id"))
    if component is None or component.get("status") != "linear":
        return None
    events = component.get("events") or []
    line = trade.get("entry_source_line")
    matches = [i for i, event in enumerate(events)
               if int(event.get("input_line", -1)) == int(line)]
    if len(matches) != 1:
        return None
    return component, matches[0]


def creator_exit_counterfactual(trade, events, entry_index, creator, threshold):
    """Return the baseline or the creator-triggered next-later-slot fill."""
    if not creator or trade.get("status") == "abstained":
        return None
    entry = events[entry_index]
    # Critical: the hypothetical order is placed after the observed entry event.
    # Using pre_state here prices a different, earlier trade and is invalid.
    post = entry.get("post_state")
    entry_fee = fee_bps(entry)
    if not post or entry_fee is None:
        return None
    stake = int(trade.get("actual_stake_lamports") or trade.get("stake_lamports") or 0)
    if stake <= 0:
        return None
    tokens = buy_tokens(stake, int(post[0]), int(post[1]), entry_fee)
    if not tokens:
        return None

    baseline_exit_slot = trade.get("exit_slot")
    entry_slot = int(entry["slot"])
    for index in range(entry_index + 1, len(events)):
        sale = events[index]
        if sale.get("user") != creator or sale.get("is_buy") is not False:
            continue
        sale_slot = int(sale["slot"])
        if sale_slot <= entry_slot:
            continue
        # Same-slot ordering against the baseline exit is not inferred.
        if baseline_exit_slot is not None and sale_slot >= int(baseline_exit_slot):
            continue
        pre = sale.get("pre_state")
        sale_sol = int(sale.get("sol_amount") or 0)
        if not pre or int(pre[0]) <= 0 or sale_sol <= 0:
            continue
        reserve_fraction = sale_sol / int(pre[0])
        if reserve_fraction + 1e-12 < threshold:
            continue

        # The creator sale is the trigger, not the fill. Fill only on a
        # fee-complete state in a strictly later slot.
        for fill in events[index + 1:]:
            if int(fill["slot"]) <= sale_slot:
                continue
            exit_fee = fee_bps(fill)
            post_state = fill.get("post_state")
            if exit_fee is None or not post_state:
                continue
            proceeds = sell_lamports(tokens, int(post_state[0]), int(post_state[1]), exit_fee)
            if proceeds is None:
                continue
            net_pct = ((proceeds - 2 * NETWORK_FEE_LAMPORTS) / stake - 1) * 100
            return {
                "status": "resolved",
                "exit_slot": int(fill["slot"]),
                "exit_net_pct": net_pct,
                "trigger_slot": sale_slot,
                "reserve_fraction": reserve_fraction,
                "creator_sell_sol": sale_sol / LAMPORTS,
                "reason": "creator_sell_threshold",
            }
        return {
            "status": "unresolved",
            "trigger_slot": sale_slot,
            "reserve_fraction": reserve_fraction,
            "creator_sell_sol": sale_sol / LAMPORTS,
            "reason": "creator_sell_without_later_slot_fill",
        }
    return None


def analyze_session(name, replay_path, chains_path, launches_path):
    replay = json.loads(Path(replay_path).read_text(encoding="utf-8"))
    trades = replay["policies"]["adaptive_combined_v3"]["trades"]
    components = {row["component_id"]: row for row in read_jsonl(chains_path)}
    launches = {row["mint"]: row for row in read_jsonl(launches_path) if row.get("mint")}
    accepted = [row for row in trades if row.get("status") in ("resolved", "unresolved")]
    baseline_pnl = sum(
        int(row.get("actual_stake_lamports") or row.get("stake_lamports") or 0)
        / LAMPORTS * 58.0 * float(row.get("exit_net_pct") or 0) / 100
        for row in accepted if row.get("status") == "resolved"
    )
    output = {
        "session": name,
        "candidate_entries": len(trades),
        "baseline_accepted": len(accepted),
        "baseline_capacity_abstentions": sum(row.get("status") == "abstained" for row in trades),
        "baseline_resolved": sum(row.get("status") == "resolved" for row in accepted),
        "baseline_unresolved": sum(row.get("status") == "unresolved" for row in accepted),
        "baseline_realized_net_pnl_usd": baseline_pnl,
        "thresholds": {},
    }
    for threshold in THRESHOLDS:
        changed = []
        for trade in accepted:
            launch = launches.get(trade.get("mint"), {})
            creator = launch.get("creator")
            if not creator or creator != launch.get("create_user"):
                continue
            located = locate_entry(trade, components)
            if located is None:
                continue
            component, entry_index = located
            counterfactual = creator_exit_counterfactual(
                trade, component["events"], entry_index, creator, threshold
            )
            if counterfactual is not None:
                changed.append((trade, counterfactual))
        pnl = 0.0
        wins = losses = unresolved = 0
        earlier_fills = same_slot_fills = winners_sacrificed = losses_avoided = 0
        for trade in accepted:
            outcome = trade
            match = next((result for original, result in changed if original is trade), None)
            if match is not None:
                outcome = match
            if outcome.get("status") != "resolved":
                unresolved += 1
                continue
            ret = float(outcome.get("exit_net_pct") or 0)
            stake = int(trade.get("actual_stake_lamports") or trade.get("stake_lamports") or 0)
            pnl += stake / LAMPORTS * 58.0 * ret / 100
            wins += ret > 0
            losses += ret <= 0
            if match is not None:
                base_slot = trade.get("exit_slot")
                if base_slot is not None and int(match["exit_slot"]) < int(base_slot):
                    earlier_fills += 1
                    if float(trade.get("exit_net_pct") or 0) > 0 and ret < float(trade["exit_net_pct"]):
                        winners_sacrificed += 1
                    if float(trade.get("exit_net_pct") or 0) <= 0 and ret > float(trade["exit_net_pct"]):
                        losses_avoided += 1
                elif base_slot is not None and int(match["exit_slot"]) == int(base_slot):
                    same_slot_fills += 1
        output["thresholds"][str(threshold)] = {
            "creator_triggered_positions": len(changed),
            "resolved": len(accepted) - unresolved,
            "unresolved": unresolved,
            "wins": wins,
            "losses": losses,
            "realized_net_pnl_usd": pnl,
            "pnl_delta_vs_baseline_usd": pnl - baseline_pnl,
            "earlier_fill_than_baseline": earlier_fills,
            "same_slot_as_baseline_fill": same_slot_fills,
            "winners_sacrificed_by_earlier_fill": winners_sacrificed,
            "losses_avoided_by_earlier_fill": losses_avoided,\n            "additional_entries_admitted_by_capacity_reallocation": (\n                0 if earlier_fills == 0 or output["baseline_capacity_abstentions"] == 0 else None\n            ),
        }
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", action="append", nargs=4,
                        metavar=("NAME", "REPLAY_JSON", "CHAINS_JSONL", "LAUNCHES_JSONL"),
                        required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    sessions = [analyze_session(*row) for row in args.session]
    result = {
        "method": {
            "entry_quote": "buy against the entry event post_state; never pre_state",
            "identity": "launch creator must equal create_user; sale user must equal that creator",
            "trigger": "first qualifying creator sale strictly after entry and strictly before baseline exit slot",
            "same_slot": "same-slot order against baseline exit is not inferred",
            "fill": "first fee-complete reserve state in a strictly later slot",
            "fees": "event protocol + creator fee; 100 bps slippage each side; 65,000 lamports network fee each side",
            "portfolio": "check earlier fills against the baseline chronological admission queue; if the capacity-constrained session has no earlier fills, no abstained candidate can be admitted; a session with no capacity abstentions has no reallocation candidates",
            "limitations": [
                "only entries admitted by the matched baseline are assigned a stake and replayed",
                "capacity-abstained entries are not assigned hypothetical fills",
                "this replay tests whether creator exits actually release slots before later candidates",
                "constant-product quote approximation is not the official SDK quote",
                "no priority fee, ATA/rent or all instruction-specific costs",
            ],
        },
        "sessions": sessions,
    }
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
