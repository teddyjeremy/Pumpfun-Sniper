#!/usr/bin/env python3
"""Audit recurring buyer relationships using the first-10s replay tape.

Usage: python coordinated-wallet-relationships-first-10s.py coin_windows_10s.jsonl
Reports observed-window links only; it cannot infer pre-launch funding ancestry.
"""
import collections, json, statistics, sys

path = sys.argv[1] if len(sys.argv) > 1 else "coin_windows_10s.jsonl"
pair_launch = collections.defaultdict(list)
source_to_buyers_by_mint = collections.defaultdict(set)
source_wallets = set()
source_buyer_pairs = set()
direct_buyer_transfers = 0
wallet_mint_buys = collections.defaultdict(list)

for line in open(path, encoding="utf-8"):
    try:
        coin = json.loads(line)
    except json.JSONDecodeError:
        continue
    mint = coin.get("mint")
    events = coin.get("events", [])
    creator = coin.get("creator") or coin.get("create_user")
    for event in events:
        if "create" not in event.get("classification", []):
            continue
        for ix in event.get("trade_instructions", []):
            args = ix.get("decoded", {}).get("args", {})
            if args.get("mint") == mint:
                creator = args.get("creator") or args.get("user") or creator
                break

    buys, buyers = collections.defaultdict(list), set()
    for event in events:
        if event.get("status") != "successful":
            continue
        t = event.get("elapsed_ms")
        if t is None or not 0 <= float(t) <= 10000:
            continue
        for ix in event.get("trade_instructions", []):
            a = ix.get("decoded", {}).get("args", {})
            wallet = a.get("user")
            if a.get("mint") != mint or a.get("mayhem_mode") is True or not wallet or wallet == creator:
                continue
            if a.get("is_buy") is True:
                buys[wallet].append({
                    "t": float(t), "slot": event.get("slot"),
                    "sol": float(a.get("sol_amount", 0)) / 1e9
                })
                buyers.add(wallet)

    for event in events:
        # Native transfers are transaction-wide, not mint-scoped. A transaction
        # can be matched to multiple launch windows, so only attribute its
        # transfers when its decoded TradeEvents belong exclusively to this mint.
        trade_mints = {
            ix.get("decoded", {}).get("args", {}).get("mint")
            for ix in event.get("trade_instructions", [])
            if ix.get("decoded", {}).get("args", {}).get("mint")
        }
        if trade_mints != {mint}:
            continue
        for transfer in event.get("native_transfers", []):
            src = transfer.get("fromUserAccount")
            dst = transfer.get("toUserAccount")
            if src in buyers and dst in buyers and src != dst:
                direct_buyer_transfers += 1
            elif dst in buyers and src and float(transfer.get("amount", 0) or 0) / 1e9 > 0.00001:
                source_to_buyers_by_mint[(mint, src)].add(dst)
                source_wallets.add(src)
                source_buyer_pairs.add((src, dst))

    first = {}
    for wallet, arr in buys.items():
        arr.sort(key=lambda x: (x["t"], x["slot"] or 0))
        wallet_mint_buys[(mint, wallet)] = arr
        first[wallet] = arr[0]

    wallets = list(first)
    for i in range(len(wallets)):
        for j in range(i + 1, len(wallets)):
            wa, wb = wallets[i], wallets[j]
            a, b = first[wa], first[wb]
            pair_launch[tuple(sorted((wa, wb)))].append({
                "gap": abs(a["t"] - b["t"]),
                "same_slot": a["slot"] == b["slot"],
                "size_ratio": min(a["sol"], b["sol"]) / max(a["sol"], b["sol"])
                    if max(a["sol"], b["sol"]) else 0
            })

repeat = [(pair, observations) for pair, observations in pair_launch.items() if len(observations) >= 3]
print("recurring pairs >=3 launches:", len(repeat))
print("pair-launch observations:", sum(len(v) for _, v in repeat))
print("direct observed buyer-to-buyer native transfers:", direct_buyer_transfers)
print("distinct source wallets:", len(source_wallets))
print("distinct source-to-buyer wallet pairs:", len(source_buyer_pairs))
print("source-wallet/mint edges:", len(source_to_buyers_by_mint))
print("sources funding >=2 buyers in same mint window:",
      sum(len(v) >= 2 for v in source_to_buyers_by_mint.values()))
print("wallet-mint repeated-buy cases:", sum(len(v) > 1 for v in wallet_mint_buys.values()))
print("top synchronised recurring pairs:")
for pair, observations in sorted(
    repeat, key=lambda x: (-len(x[1]), statistics.median(z["gap"] for z in x[1]))
)[:20]:
    gaps = [z["gap"] for z in observations]
    ratios = [z["size_ratio"] for z in observations]
    same_slot = sum(z["same_slot"] for z in observations) / len(observations)
    within100 = sum(gap <= 100 for gap in gaps) / len(gaps)
    print({
        "wallets": pair, "launches": len(observations),
        "median_gap_ms": round(statistics.median(gaps), 2),
        "within_100ms_pct": round(within100 * 100, 1),
        "same_slot_pct": round(same_slot * 100, 1),
        "median_buy_size_ratio": round(statistics.median(ratios), 3)
    })
