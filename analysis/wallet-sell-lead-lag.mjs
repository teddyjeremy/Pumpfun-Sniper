import json, math, collections, statistics

BASE = "/mnt/data/replay_508899"
profile = json.load(open(BASE + "/price_movement_profile.json"))
profiles = {
    p["mint"]: p for p in profile.get("per_launch", [])
    if p.get("trades") and p["trades"][0].get("mayhem_mode") is False
}
launches = {}
for line in open(BASE + "/coin_windows_10s.jsonl"):
    w = json.loads(line)
    mint = w.get("mint")
    p = profiles.get(mint)
    if not p:
        continue
    creator = w.get("creator")
    events = []
    for tx in w.get("events", []):
        ms = tx.get("elapsed_ms")
        if ms is None or not 0 <= ms <= 10_000 or tx.get("status") == "failed":
            continue
        is_create = tx.get("is_create_transaction") is True or "create" in (tx.get("classification") or [])
        if is_create:
            continue
        for ix in tx.get("trade_instructions", []):
            if ix.get("instructionName") != "TradeEvent":
                continue
            args = (ix.get("decoded") or {}).get("args") or {}
            if args.get("mint") != mint or not args.get("user"):
                continue
            if creator is None:
                creator = args.get("creator")
            if args.get("user") == creator:
                continue
            try:
                sol = float(args.get("sol_amount") or 0) / 1e9
                tokens = float(args.get("token_amount") or 0) / 1e6
            except (TypeError, ValueError):
                continue
            events.append({
                "t": float(ms), "wallet": args["user"],
                "buy": args.get("is_buy") is True, "sol": sol, "tokens": tokens
            })
    first_buys = {}
    for event in events:
        if event["buy"]:
            first_buys[event["wallet"]] = min(
                first_buys.get(event["wallet"], math.inf), event["t"]
            )
    prices = sorted(
        (float(t["elapsed_ms"]), float(t["spot_price_sol"]))
        for t in p["trades"]
        if 0 <= float(t.get("elapsed_ms", -1)) <= 10_000
        and float(t.get("spot_price_sol", 0)) > 0
    )
    launches[mint] = {
        "mint": mint, "date": w.get("launch_received_at", ""),
        "events": sorted(events, key=lambda e: e["t"]),
        "first_buys": first_buys, "prices": prices
    }

# A known pair has co-arrived (first buys within 1s) on at least two earlier launches.
pair_occurrences = collections.defaultdict(list)
for launch in launches.values():
    wallets = list(launch["first_buys"])
    for i in range(len(wallets)):
        for j in range(i + 1, len(wallets)):
            a, b = wallets[i], wallets[j]
            ta, tb = launch["first_buys"][a], launch["first_buys"][b]
            if abs(ta - tb) <= 1_000:
                pair_occurrences[tuple(sorted((a, b)))].append({
                    "mint": launch["mint"], "date": launch["date"],
                    "signal": max(ta, tb)
                })

known = []
for pair, observations in pair_occurrences.items():
    observations.sort(key=lambda x: (x["date"], x["signal"]))
    for prior_count, observation in enumerate(observations):
        if prior_count >= 2:
            known.append({**observation, "pair": pair, "prior": prior_count})

# One earliest eligible signal per mint, and require >=2 post-signal price observations.
by_mint = {}
for observation in sorted(known, key=lambda x: (x["date"], x["signal"])):
    launch = launches[observation["mint"]]
    if sum(t > observation["signal"] for t, _ in launch["prices"]) >= 2:
        by_mint.setdefault(observation["mint"], observation)

def price_at_or_before(prices, timestamp):
    matches = [(t, p) for t, p in prices if t <= timestamp]
    return matches[-1] if matches else None

def first_price_at_or_after(prices, timestamp):
    return next(((t, p) for t, p in prices if t >= timestamp), None)

def summarize(values):
    values = [v for v in values if v is not None and math.isfinite(v)]
    if not values:
        return {"n": 0}
    return {
        "n": len(values), "mean": round(statistics.mean(values), 3),
        "median": round(statistics.median(values), 3),
        "positive_pct": round(sum(v > 0 for v in values) * 100 / len(values), 1)
    }

rows = []
for observation in by_mint.values():
    launch = launches[observation["mint"]]
    pair = set(observation["pair"])
    signal = observation["signal"]
    events, prices = launch["events"], launch["prices"]

    # Reconstruct each pair wallet's event-derived token balance at signal.
    # Receipt-time ordering within a slot is unknown; treat same-time ordering as provisional.
    balances = collections.defaultdict(float)
    for event in events:
        if event["t"] <= signal:
            balances[event["wallet"]] += event["tokens"] if event["buy"] else -event["tokens"]
    holdings = {wallet: max(0.0, balance) for wallet, balance in balances.items()}
    pair_inventory = sum(holdings.get(wallet, 0.0) for wallet in pair)

    group_sells = [
        event for event in events
        if event["wallet"] in pair and not event["buy"] and event["t"] > signal
    ]
    first_sell = group_sells[0] if group_sells else None
    entry_price = first_price_at_or_after(prices, signal)
    row = {
        "mint": observation["mint"], "signal_ms": signal,
        "band": (
            "0-500ms" if signal < 500 else
            "500-1000ms" if signal < 1_000 else
            "1-2s" if signal < 2_000 else
            "2-5s" if signal < 5_000 else "5-10s"
        ),
        "pair": list(pair), "pair_inventory_at_signal_tokens": pair_inventory,
        "first_group_sell_ms": first_sell["t"] if first_sell else None
    }
    if entry_price:
        row["signal_price_ms"], row["signal_price"] = entry_price

    if first_sell:
        seller_inventory = holdings.get(first_sell["wallet"], 0.0)
        row.update({
            "first_seller": first_sell["wallet"],
            "first_sell_tokens": first_sell["tokens"],
            "first_seller_inventory_tokens": seller_inventory,
            "first_seller_sell_fraction": (
                first_sell["tokens"] / seller_inventory if seller_inventory > 0 else None
            ),
            "first_sell_sol": first_sell["sol"]
        })
        before = price_at_or_before(prices, first_sell["t"])
        row["price_before_sell_ms"], row["price_before_sell"] = before or (None, None)
        if entry_price and before:
            row["signal_to_sell_price_change_pct"] = (
                before[1] / entry_price[1] - 1
            ) * 100

        for delay in (250, 500, 1_000):
            after = first_price_at_or_after(prices, first_sell["t"] + delay)
            row[f"price_after_{delay}ms_ms"], row[f"price_after_{delay}ms"] = after or (None, None)
            if before and after:
                row[f"return_after_{delay}ms_pct"] = (after[1] / before[1] - 1) * 100

            # Independent market flow, excluding both wallets in the known pair.
            window = [
                event for event in events
                if first_sell["t"] < event["t"] <= first_sell["t"] + delay
                and event["wallet"] not in pair
            ]
            buys = [event for event in window if event["buy"]]
            sells = [event for event in window if not event["buy"]]
            row[f"external_buy_sol_{delay}ms"] = sum(event["sol"] for event in buys)
            row[f"external_sell_sol_{delay}ms"] = sum(event["sol"] for event in sells)
            row[f"external_net_sol_{delay}ms"] = (
                row[f"external_buy_sol_{delay}ms"] - row[f"external_sell_sol_{delay}ms"]
            )
            row[f"external_buy_wallets_{delay}ms"] = len({event["wallet"] for event in buys})
    rows.append(row)

# Broad non-pair first-sell comparator. This is descriptive, not a matched control:
# each wallet is measured from its own first buy, across the same normal-mode launches.
ordinary_sells = []
for launch in launches.values():
    per_wallet = collections.defaultdict(list)
    for event in launch["events"]:
        per_wallet[event["wallet"]].append(event)
    for wallet, wallet_events in per_wallet.items():
        buys = [event for event in wallet_events if event["buy"]]
        if not buys:
            continue
        first_buy = buys[0]
        sells = [
            event for event in wallet_events
            if not event["buy"] and event["t"] > first_buy["t"]
        ]
        if not sells:
            continue
        first_sell = sells[0]
        before = price_at_or_before(launch["prices"], first_sell["t"])
        at_buy = first_price_at_or_after(launch["prices"], first_buy["t"])
        if not before or not at_buy:
            continue
        result = {
            "mint": launch["mint"], "sell_ms": first_sell["t"],
            "price_change_buy_to_sell_pct": (before[1] / at_buy[1] - 1) * 100
        }
        for delay in (250, 500, 1_000):
            after = first_price_at_or_after(launch["prices"], first_sell["t"] + delay)
            if after:
                result[f"price_change_after_{delay}ms_pct"] = (
                    after[1] / before[1] - 1
                ) * 100
        ordinary_sells.append(result)

summary = {}
for band in ("0-500ms", "500-1000ms", "1-2s", "2-5s", "5-10s"):
    cohort = [row for row in rows if row["band"] == band]
    sold = [row for row in cohort if row.get("first_group_sell_ms") is not None]
    summary[band] = {
        "unique_mints": len(cohort), "mints_with_group_sell": len(sold),
        "first_sell_delay_ms": summarize([
            row["first_group_sell_ms"] - row["signal_ms"] for row in sold
        ]),
        "price_change_signal_to_first_sell_pct": summarize([
            row.get("signal_to_sell_price_change_pct") for row in sold
        ]),
        "first_seller_sell_fraction": summarize([
            row.get("first_seller_sell_fraction") for row in sold
        ]),
        "price_change_after_first_sell_pct": {
            str(delay): summarize([row.get(f"return_after_{delay}ms_pct") for row in sold])
            for delay in (250, 500, 1_000)
        },
        "independent_net_sol_after_first_sell": {
            str(delay): summarize([row.get(f"external_net_sol_{delay}ms") for row in sold])
            for delay in (250, 500, 1_000)
        },
        "sold_before_price_was_5pct_below_signal": sum(
            row.get("signal_to_sell_price_change_pct", -math.inf) > -5 for row in sold
        ),
        "sold_after_price_was_at_least_5pct_below_signal": sum(
            row.get("signal_to_sell_price_change_pct", math.inf) <= -5 for row in sold
        )
    }

sold_rows = [row for row in rows if row.get("first_group_sell_ms") is not None]
report = {
    "method": (
        "Normal-mode launches only; Mayhem, creator and create transactions excluded. "
        "Known pairs require two prior co-arrivals within 1s. One earliest eligible pair per mint. "
        "Receipt-time reconstruction; same-slot order is unresolved. Price horizons use first "
        "observed spot price at or after sell time plus horizon."
    ),
    "unique_pair_mints": len(rows),
    "pair_rows": rows,
    "ordinary_wallet_first_sells": ordinary_sells,
    "summary_by_signal_band": summary,
    "overall": {
        "unique_pair_mints": len(rows), "mints_with_group_sell": len(sold_rows),
        "first_sell_delay_ms": summarize([
            row["first_group_sell_ms"] - row["signal_ms"] for row in sold_rows
        ]),
        "signal_to_first_sell_price_change_pct": summarize([
            row.get("signal_to_sell_price_change_pct") for row in sold_rows
        ]),
        "price_change_after_first_sell_pct": {
            str(delay): summarize([row.get(f"return_after_{delay}ms_pct") for row in sold_rows])
            for delay in (250, 500, 1_000)
        },
        "ordinary_wallet_first_sells": len(ordinary_sells),
        "ordinary_price_change_after_first_sell_pct": {
            str(delay): summarize([
                row.get(f"price_change_after_{delay}ms_pct") for row in ordinary_sells
            ]) for delay in (250, 500, 1_000)
        }
    }
}
output = BASE + "/wallet_sell_lead_lag.json"
json.dump(report, open(output, "w"), indent=2)
print(json.dumps({"summary_by_signal_band": summary, "overall": report["overall"]}, indent=2))
