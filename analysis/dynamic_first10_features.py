#!/usr/bin/env python3
"""Causal first-10s feature snapshots for dynamic Pump.fun regime research.

Input: compact trade_events.jsonl and reserve_chains.jsonl from one session.
Output: JSONL snapshots at 500ms intervals. Each snapshot uses only events whose
local receipt elapsed_ms is <= snapshot time. Same-slot breadth is emitted only
when a wallet's event belongs to a known linear reserve chain. No P&L labels.
"""
import argparse, hashlib, json, math
from collections import defaultdict, deque
from pathlib import Path
from analysis.dynamic_regime_adaptation import CausalRobustNormalizer

LAMPORTS = 1_000_000_000
EPS = 1e-12
FEATURES = (
    "net_buy_depth", "buy_depth", "sell_depth", "unique_buyer_rate",
    "effective_buyers", "top_buyer_share", "largest_buy_depth",
    "buy_acceleration", "late_net_flow", "sell_acceleration",
    "buy_flow_decay", "negative_net_flow", "creator_net_sell", "launch_creator_net_sell",
    "trade_event_creator_net_sell", "creator_identity_coverage",
    "price_impact", "price_reclaim", "same_slot_buyer_breadth",
    "wallet_recurrence",
)

def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if line.strip():
                yield line_no, json.loads(line)

def load_chains(path):
    """Map input line -> (component, position, event); only linear chains qualify."""
    by_line = {}
    for _, component in read_jsonl(path):
        if component.get("status") != "linear":
            continue
        for pos, event in enumerate(component.get("events") or []):
            try:
                by_line[int(event["input_line"])] = (component.get("component_id"), pos, event)
            except (KeyError, TypeError, ValueError):
                continue
    return by_line

def load_trades(path, chain_map, launch_creators=None):
    launch_creators = launch_creators or {}
    by_mint = defaultdict(list)
    for line_no, row in read_jsonl(path):
        if row.get("status") != "successful" or row.get("mayhem_mode") is not False:
            continue
        try:
            ms = float(row["elapsed_ms"])
            sol = float(row["sol_amount"])
            token = float(row["token_amount"])
            x = float(row["virtual_sol_reserves"])
            y = float(row["virtual_token_reserves"])
            slot = int(row["slot"])
        except (KeyError, TypeError, ValueError):
            continue
        if not (0 <= ms <= 10_000 and sol > 0 and token > 0 and x > 0 and y > 0):
            continue
        wallet = row.get("user") or row.get("trader") or row.get("buyer")
        creator = row.get("trade_event_creator") or row.get("creator")
        launch_creator = launch_creators.get(row.get("mint"))
        buy = bool(row.get("is_buy"))
        chain = chain_map.get(line_no)
        is_trade_event_creator = bool(wallet and creator and wallet == creator)
        is_launch_creator = bool(wallet and launch_creator and wallet == launch_creator)
        item = {
            "line": line_no, "ms": ms, "sol": sol / LAMPORTS,
            "token": token, "slot": slot, "wallet": wallet,
            "creator": creator, "launch_creator": launch_creator,
            "is_creator": is_trade_event_creator,
            "is_trade_event_creator": is_trade_event_creator,
            "is_launch_creator": is_launch_creator,
            "is_creator_role": is_trade_event_creator or is_launch_creator,
            "buy": buy, "signature": row.get("signature"),
            "x": x / LAMPORTS, "y": y,
            "chain_id": chain[0] if chain else None,
            "chain_pos": chain[1] if chain else None,
            "chain_event": chain[2] if chain else None,
        }
        mint = row.get("mint")
        if mint:
            by_mint[mint].append(item)
    for arr in by_mint.values():
        arr.sort(key=lambda r: (r["ms"], r["line"]))
    return by_mint

def safe_div(a, b):
    return a / b if b and math.isfinite(b) else 0.0

def compute_features(rows, t_ms, initial_depth_sol=30.0, recurrence=None):
    seen = [r for r in rows if r["ms"] <= t_ms]
    if not seen:
        return None
    # Exclude both the immutable declared launch creator and the creator value
    # observed on this TradeEvent from external flow. The latter may be a
    # fee-sharing/CTO address after a state transition; keep its flow separate.
    ext = [r for r in seen if not r.get("is_creator_role", r["is_creator"])]
    buys = [r for r in ext if r["buy"]]
    sells = [r for r in ext if not r["buy"]]
    buy_sol = sum(r["sol"] for r in buys)
    sell_sol = sum(r["sol"] for r in sells)
    net = buy_sol - sell_sol
    wallet_flow = defaultdict(float)
    wallet_buy = defaultdict(float)
    for r in buys:
        if r["wallet"]:
            wallet_flow[r["wallet"]] += r["sol"]
            wallet_buy[r["wallet"]] += r["sol"]
    total_wallet_buy = sum(wallet_buy.values())
    shares = [v / total_wallet_buy for v in wallet_buy.values()] if total_wallet_buy else []
    hhi = sum(s*s for s in shares)
    effective = safe_div(1.0, hhi)
    trade_creator_sells = sum(r["sol"] for r in seen if r.get("is_trade_event_creator", r.get("is_creator", False)) and not r["buy"])
    trade_creator_buys = sum(r["sol"] for r in seen if r.get("is_trade_event_creator", r.get("is_creator", False)) and r["buy"])
    launch_creator_sells = sum(r["sol"] for r in seen if r.get("is_launch_creator", False) and not r["buy"])
    launch_creator_buys = sum(r["sol"] for r in seen if r.get("is_launch_creator", False) and r["buy"])
    launch_creator_known = sum(1 for r in seen if r.get("launch_creator"))

    def net_in(a, b):
        return sum((r["sol"] if r["buy"] else -r["sol"])
                   for r in ext if a <= r["ms"] <= b)
    first_half = net_in(0, t_ms / 2)
    second_half = net_in(t_ms / 2, t_ms)
    last500 = net_in(max(0, t_ms - 500), t_ms)
    prev500 = net_in(max(0, t_ms - 1000), max(0, t_ms - 500))
    sell_prev = sum(r["sol"] for r in sells if max(0,t_ms-1000) <= r["ms"] < max(0,t_ms-500))
    sell_last = sum(r["sol"] for r in sells if max(0,t_ms-500) <= r["ms"] <= t_ms)

    # Same-slot buyer breadth requires an ordered linear reserve chain.
    chain_wallets = defaultdict(set)
    for r in buys:
        if r["wallet"] and r["chain_id"] is not None:
            chain_wallets[r["slot"]].add(r["wallet"])
    same_slot_breadth = max((len(v) for v in chain_wallets.values()), default=0)

    # Reserve-derived mark range is descriptive; only connected transitions count
    # toward a price change. Disconnected marks are not stitched together.
    connected = [r for r in seen if r["chain_id"] is not None]
    chain_prices = defaultdict(list)
    for r in connected:
        chain_prices[r["chain_id"]].append((r["chain_pos"], safe_div(r["x"], r["y"])))
    longest = max(chain_prices.values(), key=len, default=[])
    ordered_prices = [p for _, p in sorted(longest)]
    price_impact = ((ordered_prices[-1] / ordered_prices[0]) - 1.0) if len(ordered_prices) >= 2 and ordered_prices[0] else 0.0
    high = max(ordered_prices, default=0.0)
    current = ordered_prices[-1] if ordered_prices else 0.0
    price_reclaim = safe_div(current, high) - 1.0 if high else 0.0

    recurrence_count = sum(1 for w in wallet_buy if recurrence and w in recurrence)
    return {
        "net_buy_depth": safe_div(net, initial_depth_sol),
        "buy_depth": safe_div(buy_sol, initial_depth_sol),
        "sell_depth": safe_div(sell_sol, initial_depth_sol),
        "unique_buyer_rate": safe_div(len(wallet_buy), max(t_ms / 1000.0, .5)),
        "effective_buyers": effective,
        "top_buyer_share": max(shares, default=0.0),
        "largest_buy_depth": safe_div(max(wallet_buy.values(), default=0.0), initial_depth_sol),
        "buy_acceleration": safe_div(second_half - first_half, initial_depth_sol),
        "late_net_flow": safe_div(last500, initial_depth_sol),
        "sell_acceleration": safe_div(sell_last - sell_prev, initial_depth_sol),
        "buy_flow_decay": safe_div(max(0.0, prev500 - last500), initial_depth_sol),
        "negative_net_flow": safe_div(max(0.0, -net), initial_depth_sol),
        # Backward-compatible legacy field: mutable TradeEvent creator role.
        "creator_net_sell": safe_div(trade_creator_sells - trade_creator_buys, initial_depth_sol),
        "trade_event_creator_net_sell": safe_div(trade_creator_sells - trade_creator_buys, initial_depth_sol),
        "launch_creator_net_sell": safe_div(launch_creator_sells - launch_creator_buys, initial_depth_sol),
        "creator_identity_coverage": safe_div(launch_creator_known, len(seen)),
        "price_impact": price_impact,
        "price_reclaim": price_reclaim,
        "same_slot_buyer_breadth": float(same_slot_breadth),
        "wallet_recurrence": float(recurrence_count),
        "wallet_fingerprints": sorted(hashlib.sha256(w.encode("utf-8")).hexdigest() for w in wallet_buy),
        "counts": {"events": len(seen), "external_buys": len(buys),
                   "external_sells": len(sells), "unique_buyers": len(wallet_buy),
                   "creator_buys": sum(1 for r in seen if r.get("is_trade_event_creator", r.get("is_creator", False)) and r["buy"]),
                   "creator_sells": sum(1 for r in seen if r.get("is_trade_event_creator", r.get("is_creator", False)) and not r["buy"]),
                   "trade_event_creator_buys": sum(1 for r in seen if r.get("is_trade_event_creator", r.get("is_creator", False)) and r["buy"]),
                   "trade_event_creator_sells": sum(1 for r in seen if r.get("is_trade_event_creator", r.get("is_creator", False)) and not r["buy"]),
                   "launch_creator_buys": sum(1 for r in seen if r.get("is_launch_creator", False) and r["buy"]),
                   "launch_creator_sells": sum(1 for r in seen if r.get("is_launch_creator", False) and not r["buy"]),
                   "external_buys": len(buys), "external_sells": len(sells),
                   "connected_events": len(connected)},
        "quality": {"connected_event_coverage": safe_div(len(connected), len(seen)),
                    "largest_chain_events": len(longest),
                    "same_slot_breadth_is_lower_bound": True},
    }

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trade-events", required=True)
    ap.add_argument("--reserve-chains", required=True)
    ap.add_argument("--launches", help="collector launches.jsonl; required to enable chronological wallet recurrence")
    ap.add_argument("--output", required=True)
    ap.add_argument("--initial-depth-sol", type=float, default=30.0)
    ap.add_argument("--snapshot-ms", type=int, default=500)
    args = ap.parse_args()
    chain_map = load_chains(args.reserve_chains)
    launch_meta = {}
    if args.launches:
        ordered_launches = []
        for line_no, row in read_jsonl(args.launches):
            mint = row.get("mint")
            stamp = row.get("notification_received_at")
            if (not mint or not stamp or
                    row.get("eligible_for_session_cohort") is False or
                    row.get("mayhem_mode") is True):
                continue
            if mint in launch_meta:
                raise ValueError(f"duplicate launch record for {mint}")
            # Older archives use creator; corrected collectors expose creator_arg.
            # Never substitute the create payer for the declared creator argument.
            launch_meta[mint] = {
                "timestamp": stamp, "line": line_no,
                "creator_arg": row.get("creator_arg") or row.get("creator"),
                "create_payer": row.get("create_payer") or row.get("create_user"),
            }
            ordered_launches.append((stamp, line_no, mint))
        ordered_launches.sort()
        mint_order = [mint for _, _, mint in ordered_launches]
        launch_creators = {mint: meta["creator_arg"] for mint, meta in launch_meta.items()
                           if meta.get("creator_arg")}
    else:
        # Never infer cross-mint chronology or immutable creator identity
        # from trade_events insertion order.
        mint_order = []
        launch_creators = {}
    mints = load_trades(args.trade_events, chain_map, launch_creators)
    if not args.launches:
        mint_order = sorted(mints)
    else:
        mint_order = [mint for mint in mint_order if mint in mints]
        missing = sorted(set(mints) - set(launch_meta))
        if missing:
            print(json.dumps({"warning": "trade mints missing eligible launch chronology or declared creator",
                              "missing_mint_count": len(missing),
                              "missing_creator_count": sum(1 for mint in missing if not launch_creators.get(mint))}))

    prior_wallets = set()
    snapshots = 0
    with open(args.output, "w", encoding="utf-8") as out:
        for launch_index, mint in enumerate(mint_order):
            rows = mints[mint]
            for t in range(args.snapshot_ms, 10_001, args.snapshot_ms):
                features = compute_features(
                    rows, t, args.initial_depth_sol,
                    prior_wallets if args.launches else None,
                )
                if features is None:
                    continue
                record = {
                    "mint": mint,
                    "feature_schema_version": 2,
                    "creator_identity_basis": "declared_launch_creator_and_per_trade_creator_kept_separate",
                    "snapshot_ms": t,
                    "feature_basis": "receipt_time_causal",
                    "features": {k:v for k,v in features.items() if k not in {"counts","quality","wallet_fingerprints"}},
                    "wallet_fingerprints": features["wallet_fingerprints"],
                    "counts": features["counts"],
                    "quality": features["quality"],
                    "launch_order": launch_index if args.launches else None,
                    "launch_received_at": launch_meta.get(mint, {}).get("timestamp"),
                    "wallet_recurrence_basis": (
                        "prior_eligible_launches_only" if args.launches
                        else "disabled_no_verified_launch_chronology"
                    ),
                    "warning": "Receipt-time snapshots are not exact chain-time. Same-slot breadth uses only linear reserve-chain-linked events; price features use the largest linked component only. Legacy creator_net_sell is the mutable TradeEvent creator role; use launch_creator_net_sell for the declared launch creator. External flow excludes both identities when launch creator is known.",
                }
                out.write(json.dumps(record, separators=(",", ":")) + "\n")
                snapshots += 1
            # Wallet history is updated only after the current mint's complete
            # 10s feature window has been emitted. No current-launch wallet can
            # leak into its own recurrence feature.
            if args.launches:
                for row in rows:
                    if row["buy"] and row["wallet"] and not row["is_creator"]:
                        prior_wallets.add(row["wallet"])

    print(json.dumps({
        "mints": len(mint_order),
        "snapshots": snapshots,
        "chain_linked_input_events": len(chain_map),
        "wallet_recurrence": (
            "prior_eligible_launches_only" if args.launches
            else "disabled_until_launch_chronology_is_verified"
        ),
        "output": args.output,
    }, indent=2))

if __name__ == "__main__":
    main()
