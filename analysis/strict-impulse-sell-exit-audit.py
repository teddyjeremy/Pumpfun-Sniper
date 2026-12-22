#!/usr/bin/env python3
"""Compare reserve-relative sell-trigger exits with the frozen strict impulse baseline."""
import argparse
import json
import statistics

def screen(z):
    ts = [t for t in z.get("trades", []) if t.get("mayhem_mode") is False and t.get("spot_price_sol", 0) > 0 and t.get("elapsed_ms", 0) <= 500]
    ext = [t for t in ts if not t.get("is_creator_trade")]
    sigs = {}
    for t in ext:
        sigs.setdefault(t.get("signature"), []).append(t)
    buys = {s: g for s, g in sigs.items() if any(t.get("is_buy") is True for t in g)}
    sells = {s: g for s, g in sigs.items() if any(t.get("is_buy") is False for t in g)}
    buy_trades = [t for group in buys.values() for t in group if t.get("is_buy") is True]
    wallets = {t.get("trader_wallet") for t in buy_trades if t.get("trader_wallet")}
    wallet_volume = {}
    for t in buy_trades:
        wallet = t.get("trader_wallet")
        if wallet:
            wallet_volume[wallet] = wallet_volume.get(wallet, 0) + float(t.get("sol_amount") or 0)
    volume = sum(float(t.get("sol_amount") or 0) for t in buy_trades)
    largest = max(wallet_volume.values(), default=0)
    creator_buy = sum(float(t.get("sol_amount") or 0) for t in ts if t.get("is_creator_trade") and t.get("is_buy") is True)
    passed = (len(buys) >= 5 and len(wallets) >= 4 and len(sells) == 0 and volume >= 8
              and largest >= 4 and volume > 0 and largest / volume >= .40 and creator_buy <= 1)
    return passed, {"buy_txs": len(buys), "buyers": len(wallets), "sell_txs": len(sells),
                    "buy_sol": volume, "largest_sol": largest, "creator_buy_sol": creator_buy}

def summarize(values):
    if not values:
        return {"n": 0}
    return {"n": len(values), "mean_net_pct": round(statistics.mean(values), 3),
            "median_net_pct": round(statistics.median(values), 3),
            "positive": sum(v > 0 for v in values),
            "negative": sum(v < 0 for v in values),
            "fixed_1usd_proxy_pnl": round(sum(values) / 100, 4),
            "worst_net_pct": round(min(values), 3)}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("price_movement_profile_json")
    ap.add_argument("--out", default="strict-impulse-sell-exit-audit.json")
    args = ap.parse_args()
    data = json.load(open(args.price_movement_profile_json, encoding="utf-8"))
    rows = []
    for launch in data["per_launch"]:
        passed, features = screen(launch)
        if not passed:
            continue
        trades = sorted([t for t in launch["trades"] if t.get("mayhem_mode") is False
                         and t.get("spot_price_sol", 0) > 0 and not t.get("is_creator_trade")],
                        key=lambda t: t.get("elapsed_ms", 0))
        entry = next((t for t in trades if t.get("is_buy") is True and t.get("elapsed_ms", 0) >= 500), None)
        if entry is None:
            rows.append({"mint": launch["mint"], "screen": features, "no_entry": True})
            continue
        entry_price, entry_ms = entry["spot_price_sol"], entry["elapsed_ms"]
        path = [t for t in trades if t.get("elapsed_ms", 0) > entry_ms and t.get("elapsed_ms", 0) <= 10_000]
        base_exit = None
        for t in path:
            move = (t["spot_price_sol"] / entry_price - 1) * 100
            if move >= 15:
                base_exit = {"kind": "TP", "net_pct": move - 2.5, "elapsed_ms": t["elapsed_ms"]}
                break
            if move <= -8:
                base_exit = {"kind": "SL", "net_pct": move - 2.5, "elapsed_ms": t["elapsed_ms"]}
                break
        if base_exit is None and path:
            t = path[-1]
            move = (t["spot_price_sol"] / entry_price - 1) * 100
            base_exit = {"kind": "TIME", "net_pct": move - 2.5, "elapsed_ms": t["elapsed_ms"]}
        if base_exit is None:
            rows.append({"mint": launch["mint"], "screen": features, "no_entry": True})
            continue
        overlays = {}
        for threshold in (0.5, 1, 2, 5):
            trigger = None
            for t in path:
                if t.get("is_buy") is True:
                    continue
                # TradeEvent reserve fields are post-sell; add the SOL outflow to
                # reconstruct pre-sell virtual SOL reserve.
                pre_sell_reserve = float(t.get("virtual_sol_reserves_sol") or 0) + float(t.get("sol_amount") or 0)
                pressure = float(t.get("sol_amount") or 0) / pre_sell_reserve * 100 if pre_sell_reserve > 0 else 0
                if pressure >= threshold and t["elapsed_ms"] < base_exit["elapsed_ms"]:
                    trigger = {"elapsed_ms": t["elapsed_ms"], "pressure_pct": pressure,
                               "net_pct": (t["spot_price_sol"] / entry_price - 1) * 100 - 2.5}
                    break
            overlays[str(threshold)] = ({"kind": "SELL_PRESSURE_EXIT", **trigger} if trigger
                                        else {"kind": base_exit["kind"], "net_pct": base_exit["net_pct"],
                                              "elapsed_ms": base_exit["elapsed_ms"]})
        fixed_stops = {}
        for stop in (3, 4, 5, 6, 8, 10, 12):
            fixed_exit = None
            for t in path:
                move = (t["spot_price_sol"] / entry_price - 1) * 100
                if move >= 15:
                    fixed_exit = {"kind": "TP", "net_pct": move - 2.5, "elapsed_ms": t["elapsed_ms"]}
                    break
                if move <= -stop:
                    fixed_exit = {"kind": "FIXED_STOP", "net_pct": move - 2.5, "elapsed_ms": t["elapsed_ms"]}
                    break
            if fixed_exit is None and path:
                t = path[-1]
                fixed_exit = {"kind": "TIME", "net_pct": (t["spot_price_sol"] / entry_price - 1) * 100 - 2.5,
                              "elapsed_ms": t["elapsed_ms"]}
            fixed_stops[str(stop)] = fixed_exit
        rows.append({"mint": launch["mint"], "screen": features, "entry_ms": entry_ms,
                     "base_exit": base_exit, "overlays": overlays, "fixed_stops": fixed_stops})
    entry_rows = [r for r in rows if "base_exit" in r]
    result = {"screen_passes": len(rows), "entry_eligible": len(entry_rows),
              "no_entry": len(rows) - len(entry_rows),
              "baseline": summarize([r["base_exit"]["net_pct"] for r in entry_rows]),
              "overlays": {str(th): summarize([r["overlays"][str(th)]["net_pct"] for r in entry_rows])
                           for th in (0.5, 1, 2, 5)},
              "fixed_stop_sensitivity": {str(stop): summarize([r["fixed_stops"][str(stop)]["net_pct"]
                                                               for r in entry_rows if r.get("fixed_stops", {}).get(str(stop))])
                                         for stop in (3, 4, 5, 6, 8, 10, 12)},
              "rows": rows,
              "limitations": ["single historical session and eight entry-eligible launches",
                              "reserve-derived spot marks, not executable $1 fills",
                              "2.5 percentage-point round-trip fee proxy",
                              "receipt-time ordering; same-slot exact transaction ordering may be ambiguous",
                              "sell trigger uses the first observed sell event crossing threshold"]}
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result, indent=2))
if __name__ == "__main__":
    main()
