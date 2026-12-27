#!/usr/bin/env python3
"""Run #13 matched multi-timepoint entry-context audit (research only).

Reconstructs the first five minutes of each launch using exact reserve continuity,
then collapses each connected chain to the final same-mint TradeEvent per
transaction signature. At each fixed snapshot, it waits two slots and enters on
the next external buy. No thresholds are tuned and no wallet signing occurs.
"""
import argparse
import json
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

try:
    from analysis.launch_window_price_path_audit import chain_components
except ModuleNotFoundError:
    # Direct execution sets sys.path[0] to analysis/, not the repository root.
    from launch_window_price_path_audit import chain_components

LAMPORTS = 1_000_000_000
SNAPSHOTS_MS = (500, 1000, 1500, 2000)
STAKE_LAMPORTS = round(LAMPORTS / 58)
SLIPPAGE_BPS = 100
TP_NET_PCT = 8.0
SL_NET_PCT = -5.0
HOLD_MS = 60_000
MAX_ENTRY_MS = 10_000


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def parse_time(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def fee_bps(row):
    try:
        return int(row["fee_basis_points"]) + int(row["creator_fee_basis_points"])
    except (KeyError, TypeError, ValueError):
        return None


def tx_fee(row):
    try:
        return int(row["transaction_fee_lamports"])
    except (KeyError, TypeError, ValueError):
        return None


def buy_quote(spend, x, y, bps):
    if bps is None or min(x, y) <= 0:
        return None
    net = spend * 10_000 // (10_000 + bps)
    if net <= 1:
        return None
    tokens = (net - 1) * y // (x + net - 1)
    tokens = tokens * (10_000 - SLIPPAGE_BPS) // 10_000
    return tokens if tokens > 0 else None


def sell_quote(tokens, row):
    bps = fee_bps(row)
    x, y = row["post"]
    if bps is None or tokens <= 0 or min(x, y) <= 0:
        return None
    gross = tokens * x // (y + tokens)
    fee = (gross * bps + 9_999) // 10_000 if bps else 0
    return (gross - fee) * (10_000 - SLIPPAGE_BPS) // 10_000


def select_launches(launches, started, window_minutes=10):
    deadline = parse_time(started.get("collection_deadline_at"))
    if deadline is None:
        deadline = parse_time(started["started_at"]) + timedelta(
            minutes=int(started["duration_minutes"])
        )
    result = {}
    for launch in launches:
        if launch.get("mayhem_mode") is not False:
            continue
        launched = parse_time(launch.get("notification_received_at"))
        if launched and launched + timedelta(minutes=window_minutes) <= deadline:
            result[launch["mint"]] = launch
    return result


def load_first_five_minute_rows(launches, trades, started):
    cohort = select_launches(launches, started, window_minutes=10)
    launch_times = {
        mint: parse_time(row["notification_received_at"])
        for mint, row in cohort.items()
    }
    selected, seen = [], {}
    duplicate_conflicts = 0
    for source_line, row in enumerate(trades, 1):
        mint = row.get("mint")
        if (mint not in cohort or row.get("status") != "successful"
                or row.get("mayhem_mode") is True):
            continue
        received = parse_time(row.get("received_at"))
        launched = launch_times[mint]
        if not received or not (launched <= received < launched + timedelta(minutes=5)):
            continue
        try:
            x, y, sol, token = map(int, (
                row["virtual_sol_reserves"], row["virtual_token_reserves"],
                row["sol_amount"], row["token_amount"],
            ))
            elapsed_ms, slot = int(row["elapsed_ms"]), int(row["slot"])
        except (KeyError, TypeError, ValueError):
            continue
        pre = (x - sol, y + token) if row.get("is_buy") else (x + sol, y - token)
        post = (x, y)
        if min(*pre, *post) <= 0 or sol <= 0 or token <= 0 or elapsed_ms < 0:
            continue
        item = dict(row)
        item.update({
            "_source_line": source_line, "elapsed_ms": elapsed_ms, "slot": slot,
            "sol": sol / LAMPORTS, "pre": pre, "post": post,
            "eligible": True, "mint": mint,
        })
        key = (mint, row.get("signature"), row.get("instruction_index"),
               row.get("inner_instruction_index"))
        previous = seen.get(key)
        if previous is None:
            seen[key] = item
            selected.append(item)
        elif (previous["pre"], previous["post"], previous.get("is_buy"),
              previous.get("sol_amount"), previous.get("token_amount")) != (
              pre, post, row.get("is_buy"), row.get("sol_amount"), row.get("token_amount")):
            duplicate_conflicts += 1
    return cohort, selected, duplicate_conflicts


def final_transaction_states(chain):
    last = {}
    for index, event in enumerate(chain):
        signature = event.get("signature")
        key = ("signature", str(signature)) if signature else ("row", index)
        last[key] = index
    return [chain[index] for index in sorted(last.values())]


def external_event(row, launch):
    wallet = row.get("user") or row.get("trader") or row.get("buyer")
    launch_creator = (launch.get("creator_arg") or launch.get("create_user")
                      or launch.get("creator"))
    event_creator = row.get("trade_event_creator") or row.get("creator")
    return bool(wallet and wallet != launch_creator and wallet != event_creator)


def snapshot_features(states, flow_events, launch, snapshot_ms):
    observed_states = [row for row in states if int(row["elapsed_ms"]) <= snapshot_ms]
    if not observed_states:
        return None
    observed_flow = [row for row in flow_events if int(row["elapsed_ms"]) <= snapshot_ms]
    external = [row for row in observed_flow if external_event(row, launch)]
    buys = [row for row in external if row.get("is_buy")]
    sells = [row for row in external if not row.get("is_buy")]
    wallet_buy = Counter()
    for row in buys:
        wallet = row.get("user") or row.get("trader") or row.get("buyer")
        if wallet:
            wallet_buy[wallet] += row["sol"]
    total_buy = sum(wallet_buy.values())
    shares = [amount / total_buy for amount in wallet_buy.values()] if total_buy else []
    hhi = sum(value * value for value in shares)
    first_half = [r for r in external if int(r["elapsed_ms"]) <= snapshot_ms / 2]
    second_half = [r for r in external if int(r["elapsed_ms"]) > snapshot_ms / 2]
    signed = lambda rows: sum(r["sol"] if r.get("is_buy") else -r["sol"] for r in rows)
    first_net, second_net = signed(first_half), signed(second_half)
    initial = flow_events[0]["pre"][0] / flow_events[0]["pre"][1]
    current = observed_states[-1]["post"][0] / observed_states[-1]["post"][1]
    return {
        "snapshot_ms": snapshot_ms,
        "net_buy_depth": (sum(r["sol"] for r in buys) - sum(r["sol"] for r in sells)) / 30,
        "buy_sol": sum(r["sol"] for r in buys),
        "sell_sol": sum(r["sol"] for r in sells),
        "unique_buyers": len(wallet_buy),
        "effective_buyers": 1 / hhi if hhi else 0,
        "top_buyer_share": max(shares, default=0),
        "buy_flow_decay": (second_net - first_net) / (abs(first_net) + abs(second_net) + 1e-9),
        "price_multiple": current / initial,
        "snapshot_slot": max(int(r["slot"]) for r in observed_states),
    }


def replay_entry(chain, entry, entry_ms):
    entry_fee, entry_network_fee = fee_bps(entry), tx_fee(entry)
    if entry_fee is None or entry_network_fee is None:
        return {"status": "unresolved", "reason": "entry_fee_missing"}
    tokens = buy_quote(STAKE_LAMPORTS, *entry["post"], entry_fee)
    if not tokens:
        return {"status": "unresolved", "reason": "entry_quote_failed"}
    marks = []
    for row in chain:
        if int(row["elapsed_ms"]) <= entry_ms or int(row["slot"]) <= int(entry["slot"]):
            continue
        network_fee = tx_fee(row)
        proceeds = sell_quote(tokens, row)
        if network_fee is None or proceeds is None:
            continue
        net_pct = ((proceeds - entry_network_fee - network_fee) / STAKE_LAMPORTS - 1) * 100
        marks.append((row, net_pct))
        if int(row["elapsed_ms"]) >= entry_ms + HOLD_MS:
            return {"status": "resolved", "exit": "TIME", "net_pct": net_pct,
                    "entry_ms": entry_ms, "exit_ms": int(row["elapsed_ms"])}
        if net_pct >= TP_NET_PCT:
            return {"status": "resolved", "exit": "TP", "net_pct": net_pct,
                    "entry_ms": entry_ms, "exit_ms": int(row["elapsed_ms"])}
        if net_pct <= SL_NET_PCT:
            return {"status": "resolved", "exit": "SL", "net_pct": net_pct,
                    "entry_ms": entry_ms, "exit_ms": int(row["elapsed_ms"])}
    # A time exit is valid only when a state at/after the configured hold
    # deadline was actually observed. Do not substitute the last earlier mark.
    if not marks:
        return {"status": "unresolved", "reason": "no_forward_fee_mark",
                "entry_ms": entry_ms}
    return {"status": "unresolved", "reason": "no_time_exit_state_within_60s",
            "entry_ms": entry_ms, "last_mark_ms": int(marks[-1][0]["elapsed_ms"])}


def audit(launches_path, trades_path, events_path):
    launches, trades, events = list(read_jsonl(launches_path)), list(read_jsonl(trades_path)), list(read_jsonl(events_path))
    started = next((row for row in events if row.get("type") == "collector_started"), None)
    if not started:
        raise ValueError("events file has no collector_started record")
    cohort, rows, conflicts = load_first_five_minute_rows(launches, trades, started)
    by_mint = defaultdict(list)
    for row in rows:
        by_mint[row["mint"]].append(row)
    chains = {}
    fragmented = 0
    for mint, mint_rows in by_mint.items():
        components = chain_components(mint_rows)
        if len(components) != 1 or components[0][0] != "linear":
            fragmented += 1
            continue
        full_chain = [mint_rows[index] for index in components[0][1]]
        executable = final_transaction_states(full_chain)
        if any(int(a["elapsed_ms"]) > int(b["elapsed_ms"])
               for a, b in zip(executable, executable[1:])):
            continue
        chains[mint] = {"events": full_chain, "states": executable}

    per_time = {}
    for snapshot_ms in SNAPSHOTS_MS:
        outcomes, features, counts = {}, {}, Counter()
        for mint, chain_data in chains.items():
            chain = chain_data["states"]
            feature = snapshot_features(chain, chain_data["events"], cohort[mint], snapshot_ms)
            if feature is None:
                counts["no_snapshot"] += 1
                continue
            snapshot_slot = feature["snapshot_slot"]
            entry = next((row for row in chain
                          if snapshot_ms < int(row["elapsed_ms"]) < MAX_ENTRY_MS
                          and int(row["slot"]) >= snapshot_slot + 2
                          and external_event(row, cohort[mint])
                          and row.get("is_buy")), None)
            if entry is None:
                counts["no_eligible_trigger"] += 1
                continue
            result = replay_entry(chain, entry, int(entry["elapsed_ms"]))
            result["entry_signature"] = entry.get("signature")
            outcomes[mint] = result
            features[mint] = feature
            counts[result.get("reason", result.get("exit", result["status"]))] += 1
        resolved = [row["net_pct"] for row in outcomes.values() if row["status"] == "resolved"]
        per_time[str(snapshot_ms)] = {
            "counts": dict(counts),
            "entry_attempts": len(outcomes),
            "resolved": len(resolved),
            "mean_resolved_net_pct": statistics.mean(resolved) if resolved else None,
            "median_resolved_net_pct": statistics.median(resolved) if resolved else None,
            "outcomes": outcomes,
            "features": features,
        }

    common = set.intersection(*[
        {mint for mint, row in per_time[str(t)]["outcomes"].items()
         if row["status"] == "resolved"}
        for t in SNAPSHOTS_MS
    ]) if per_time else set()
    matched = {}
    for snapshot_ms in SNAPSHOTS_MS:
        key = str(snapshot_ms)
        vals = [per_time[key]["outcomes"][mint]["net_pct"] for mint in common]
        exits = Counter(per_time[key]["outcomes"][mint]["exit"] for mint in common)
        matched[key] = {
            "mints": len(common), "exits": dict(exits),
            "mean_net_pct": statistics.mean(vals) if vals else None,
            "median_net_pct": statistics.median(vals) if vals else None,
        }
    return {
        "cohort_launches_with_full_10m_observation": len(cohort),
        "first_5m_eligible_trade_rows": len(rows),
        "mints_with_trade_rows": len(by_mint),
        "single_linear_chains": len(chains),
        "fragmented_or_ambiguous_mints": fragmented,
        "conflicting_duplicate_keys": conflicts,
        "snapshot_times": list(SNAPSHOTS_MS),
        "matched_resolved_mints_all_times": len(common),
        "matched_results": matched,
        "per_time": per_time,
        "assumptions": {
            "entry": "first external buy after snapshot, at least two slots after the latest snapshot state, and strictly before 10 seconds",
            "exit": "first +8% or -5% net mark; otherwise last observed mark within 60 seconds",
            "stake_usd": 1, "sol_usd": 58, "slippage_bps_each_side": SLIPPAGE_BPS,
            "network_fees": "transaction_fee_lamports from entry and exit TradeEvents",
            "pump_fees": "protocol + creator fee basis points from each TradeEvent",
            "research_only": True,
        },
        "limitations": [
            "Run #13 is one collection; this is exploratory and not independent validation.",
            "Receipt elapsed_ms is local notification timing, not exact transaction execution time.",
            "Constant-product reserve quotes are approximations, not SDK-exact fills.",
            "Buyback, cashback, transfer, ATA/rent, priority-fee and execution-latency costs are not modelled.",
            "Unresolved entries are reported separately and excluded from resolved-only return statistics.",
            "The same mints are evaluated at multiple snapshot times; matched comparisons are repeated observations.",
        ],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--launches", required=True)
    parser.add_argument("--trade-events", required=True)
    parser.add_argument("--events", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = audit(args.launches, args.trade_events, args.events)
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "single_linear_chains": result["single_linear_chains"],
        "matched_resolved_mints_all_times": result["matched_resolved_mints_all_times"],
        "matched_results": result["matched_results"],
    }, indent=2))


if __name__ == "__main__":
    main()
