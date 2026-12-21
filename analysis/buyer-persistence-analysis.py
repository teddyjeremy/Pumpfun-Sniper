#!/usr/bin/env python3
"""Explore buyer concentration and persistence in the normal-mode 500ms baseline.

Inputs: coin_windows_10s.jsonl and price_movement_profile.json from replay-audit.
Uses local confirmed-notification receipt times. $1 proxy: TP +15%, SL -8%,
1.25% fee per side. No $1 curve impact, priority fee, or real execution model.
"""
import argparse, collections, json, statistics

FEE = 0.0125
TP, SL = 15.0, 8.0

def external_events(launch):
    mint, creator = launch["mint"], launch.get("creator")
    out = []
    for ti, tx in enumerate(launch.get("events", [])):
        t = tx.get("elapsed_ms")
        if t is None or not 0 <= float(t) <= 10000 or tx.get("status") != "successful":
            continue
        is_create = tx.get("is_create_transaction") is True or "create" in (tx.get("classification") or [])
        for ii, ix in enumerate(tx.get("trade_instructions", [])):
            if ix.get("instructionName") != "TradeEvent":
                continue
            a = (ix.get("decoded") or {}).get("args") or {}
            if a.get("mint") != mint:
                continue
            if creator is None:
                creator = a.get("creator")
            if is_create or a.get("mayhem_mode") is not False:
                continue
            user = a.get("user")
            if not user or user == creator:
                continue
            sol = int(a.get("sol_amount") or 0) / 1e9
            vsol = int(a.get("virtual_sol_reserves") or a.get("virtual_quote_reserves") or 0) / 1e9
            if sol > 0:
                out.append({"t": float(t), "user": user, "buy": a.get("is_buy") is True,
                            "sol": sol, "vsol": vsol, "order": (ti, ii)})
    return sorted(out, key=lambda x: (x["t"], x["order"]))

def sim(path, entry_t, delay):
    marks = sorted((float(t), float(p)) for t, p in path if p and float(p) > 0)
    eligible = [(t, p) for t, p in marks if t >= entry_t + delay]
    if not eligible:
        return None
    et, ep = eligible[0]
    exit_price, reason = ep, "time"
    for t, p in marks:
        if t <= et:
            continue
        exit_price = p
        move = (p / ep - 1) * 100
        if move >= TP:
            reason = "tp"
            break
        if move <= -SL:
            reason = "sl"
            break
    return ((exit_price / ep) * (1 - FEE) ** 2 - 1) * 100, reason

def summary(rows, delay, pred=lambda r: True):
    vals = [sim(r["path"], r["entry_t"], delay) for r in rows if pred(r)]
    vals = [x for x in vals if x is not None]
    if not vals:
        return {"n": 0}
    returns = [x[0] for x in vals]
    return {"n": len(vals), "mean": round(statistics.mean(returns), 2),
            "median": round(statistics.median(returns), 2),
            "positive_pct": round(100 * sum(x > 0 for x in returns) / len(returns), 1),
            "fixed_1_usd_total": round(sum(returns) / 100, 3),
            "exits": dict(collections.Counter(x[1] for x in vals))}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--windows", required=True)
    ap.add_argument("--profile", required=True)
    args = ap.parse_args()
    windows = [json.loads(x) for x in open(args.windows, encoding="utf-8") if x.strip()]
    profile = json.load(open(args.profile, encoding="utf-8"))
    profiles = {x["mint"]: x for x in profile.get("per_launch", [])}

    launches = []
    for launch in windows:
        mint = launch["mint"]
        flags = []
        for tx in launch.get("events", []):
            for ix in tx.get("trade_instructions", []):
                if ix.get("instructionName") == "TradeEvent":
                    a = (ix.get("decoded") or {}).get("args") or {}
                    if a.get("mint") == mint and a.get("mayhem_mode") is not None:
                        flags.append(a["mayhem_mode"])
        if not flags or any(x is not False for x in flags):
            continue
        p = profiles.get(mint)
        usable = bool(p and p.get("trades") and p["trades"][0].get("mayhem_mode") is False)
        path = sorted([(x.get("elapsed_ms"), x.get("spot_price_sol")) for x in (p or {}).get("trades", [])
                       if x.get("elapsed_ms") is not None and 0 <= float(x["elapsed_ms"]) <= 10000
                       and x.get("spot_price_sol") and float(x["spot_price_sol"]) > 0])
        launches.append({"mint": mint, "date": launch.get("launch_received_at") or "",
                         "events": external_events(launch), "path": path, "usable": usable})
    launches.sort(key=lambda x: x["date"])

    # History includes all 466 normal-mode windows, including launches without a price path.
    seen = collections.defaultdict(int)
    candidates = []
    for launch in launches:
        ev = launch["events"]
        early = [x for x in ev if x["t"] <= 500]
        buys = [x for x in early if x["buy"]]
        sells = [x for x in early if not x["buy"]]
        buyers = {x["user"] for x in buys}
        later = [x for x in ev if x["t"] > 500 and x["buy"]]
        if len(buys) >= 5 and len(buyers) >= 4 and len(sells) <= 1 and later and launch["usable"] and launch["path"]:
            entry = later[0]
            b0 = [x for x in buys if x["t"] < 250]
            b1 = [x for x in buys if 250 <= x["t"] < 500]
            volumes = collections.defaultdict(float)
            for x in buys:
                volumes[x["user"]] += x["sol"]
            total = sum(volumes.values())
            shares = [v / total for v in volumes.values()] if total else []
            known = sum(seen[u] > 0 for u in buyers)
            second_users = {x["user"] for x in b1} - {x["user"] for x in b0}
            candidates.append({
                "mint": launch["mint"], "date": launch["date"], "path": launch["path"],
                "entry_t": entry["t"], "entry_depth": entry["vsol"] - entry["sol"],
                "early_buy_sol": total, "early_buyers": len(buyers),
                "top1_share": max(shares) if shares else 0,
                "repeat_share": known / max(1, len(buyers)),
                "second250_buyers": len(second_users),
            })
        for user in buyers:
            seen[user] += 1

    candidates.sort(key=lambda x: x["date"])
    earlier, later = candidates[:40], candidates[40:]
    print("normal-mode launches for wallet history:", len(launches))
    print("normal-mode launches with usable price paths:", sum(x["usable"] for x in launches))
    print("baseline candidates with later buy and usable price path:", len(candidates))
    print("chronological split:", len(earlier), "/", len(later), "(same collection session)")

    filters = {
        "baseline": lambda r: True,
        "exactly_one_fresh_buyer_250_500ms": lambda r: r["second250_buyers"] == 1,
        "one_or_more_fresh_buyers_250_500ms": lambda r: r["second250_buyers"] >= 1,
        "prior_wallet_share_le_50pct": lambda r: r["repeat_share"] <= .5,
        "prior_wallet_share_le_50pct_and_buy_SOL_ge_5": lambda r: r["repeat_share"] <= .5 and r["early_buy_sol"] >= 5,
        "top_buyer_share_le_40pct": lambda r: r["top1_share"] <= .4,
    }
    for label, group in (("all58", candidates), ("earlier40", earlier), ("later18", later)):
        print("\\n[" + label + "]")
        for name, pred in filters.items():
            print(name, {str(d) + "ms": summary(group, d, pred) for d in (0, 100, 250, 500)})

    # Greedy one-to-one control match: entry time +/-250ms, pre-entry virtual SOL depth +/-20%.
    signals = [r for r in candidates if r["second250_buyers"] == 1 and r["entry_depth"] > 0]
    controls = [r for r in candidates if r["second250_buyers"] == 0 and r["entry_depth"] > 0]
    used, pairs = set(), []
    for s in sorted(signals, key=lambda r: r["entry_t"]):
        choices = []
        for i, c in enumerate(controls):
            if i in used or abs(c["entry_t"] - s["entry_t"]) > 250:
                continue
            depth_gap = abs(c["entry_depth"] / s["entry_depth"] - 1)
            if depth_gap > .20:
                continue
            score = abs(c["entry_t"] - s["entry_t"]) / 250 + depth_gap / .20
            choices.append((score, i, c))
        if choices:
            _, i, c = min(choices, key=lambda x: x[0])
            used.add(i)
            pairs.append((s, c))
    print("\\n[matched exactly-one-buyer vs no-second-window-buyer controls] pairs:", len(pairs))
    for d in (0, 100, 250, 500):
        vals = []
        for s, c in pairs:
            a, b = sim(s["path"], s["entry_t"], d), sim(c["path"], c["entry_t"], d)
            if a is not None and b is not None:
                vals.append((a[0], b[0], a[0] - b[0]))
        if vals:
            print(d, "ms", {
                "pairs": len(vals),
                "signal_mean_median": [round(statistics.mean(x[0] for x in vals), 2), round(statistics.median(x[0] for x in vals), 2)],
                "control_mean_median": [round(statistics.mean(x[1] for x in vals), 2), round(statistics.median(x[1] for x in vals), 2)],
                "paired_difference_mean_median": [round(statistics.mean(x[2] for x in vals), 2), round(statistics.median(x[2] for x in vals), 2)],
                "signal_better_pct": round(100 * sum(x[2] > 0 for x in vals) / len(vals), 1),
            })

    print("\\n[250-500ms fresh-buyer count buckets; zero-delay TP15/SL8]")
    for label, pred in (("none", lambda r: r["second250_buyers"] == 0),
                        ("one", lambda r: r["second250_buyers"] == 1),
                        ("two_or_more", lambda r: r["second250_buyers"] >= 2)):
        print(label, summary(candidates, 0, pred))

if __name__ == "__main__":
    main()
