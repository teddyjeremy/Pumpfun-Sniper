#!/usr/bin/env python3
"""Exploratory test: does prior-session wallet sell behaviour add context to early mint flow?

Uses only the prior session to form wallet profiles and the current session's first
10 seconds for current-mint features. Outcomes are receipt-time reserve marks,
not executable fills or a production strategy label.
"""
import argparse
import csv
import glob
import json
import math
import os
import statistics
from collections import defaultdict

SOL_MINT = "11111111111111111111111111111111"
HORIZON_MS = 10_000


def integer(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def read_rows(path):
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue


def is_sol_success(row):
    if row.get("status") not in (None, "successful", "success"):
        return False
    if row.get("mayhem_mode") is True:
        return False
    quote_mint = row.get("quote_mint")
    if quote_mint not in (None, SOL_MINT):
        return False
    return bool(row.get("user") and row.get("mint"))


def price(row):
    sol = integer(row.get("virtual_sol_reserves"))
    token = integer(row.get("virtual_token_reserves"))
    return sol / token if sol > 0 and token > 0 else None


def build_prior_wallet_profiles(path):
    agg = defaultdict(lambda: {"buys": 0, "sells": 0, "buy_tokens": 0,
                               "sell_tokens": 0, "buy_sol": 0, "sell_sol": 0,
                               "mints": set()})
    for row in read_rows(path):
        elapsed = row.get("elapsed_ms")
        if not is_sol_success(row) or elapsed is None or integer(elapsed) > HORIZON_MS:
            continue
        wallet = row["user"]
        x = agg[wallet]
        x["mints"].add(row["mint"])
        tokens = integer(row.get("token_amount"))
        sol = integer(row.get("sol_amount"))
        if row.get("is_buy") is True:
            x["buys"] += 1
            x["buy_tokens"] += tokens
            x["buy_sol"] += sol
        elif row.get("is_buy") is False:
            x["sells"] += 1
            x["sell_tokens"] += tokens
            x["sell_sol"] += sol
    profiles = {}
    for wallet, x in agg.items():
        total_tokens = x["buy_tokens"] + x["sell_tokens"]
        if x["buys"] >= 1 and x["buys"] + x["sells"] >= 2 and total_tokens > 0:
            profiles[wallet] = {
                "prior_events": x["buys"] + x["sells"],
                "prior_mints": len(x["mints"]),
                "prior_buy_events": x["buys"],
                "prior_sell_events": x["sells"],
                "prior_sell_token_fraction": x["sell_tokens"] / total_tokens,
                "prior_buy_sol": x["buy_sol"],
                "prior_sell_sol": x["sell_sol"],
            }
    return profiles


def analyse_current(path, profiles):
    by_mint = defaultdict(list)
    for row in read_rows(path):
        elapsed = row.get("elapsed_ms")
        if not is_sol_success(row) or elapsed is None:
            continue
        by_mint[row["mint"]].append(row)

    output = []
    for mint, rows in by_mint.items():
        rows.sort(key=lambda r: (integer(r.get("elapsed_ms")), integer(r.get("slot")),
                                r.get("received_at") or ""))
        early = [r for r in rows if integer(r.get("elapsed_ms")) <= HORIZON_MS]
        later = [r for r in rows if integer(r.get("elapsed_ms")) > HORIZON_MS]
        if not early or not later:
            continue
        start_price, end_price = price(early[-1]), price(rows[-1])
        if start_price is None or end_price is None:
            continue

        total_sol = sum(integer(r.get("sol_amount")) for r in early)
        buy_sol = sum(integer(r.get("sol_amount")) for r in early if r.get("is_buy") is True)
        sell_sol = sum(integer(r.get("sol_amount")) for r in early if r.get("is_buy") is False)
        net_sol = buy_sol - sell_sol
        known = [r for r in early if r.get("user") in profiles]
        known_sol = sum(integer(r.get("sol_amount")) for r in known)
        weighted_prior = sum(
            profiles[r["user"]]["prior_sell_token_fraction"] * integer(r.get("sol_amount"))
            for r in known
        )
        high_prior_sol = sum(
            integer(r.get("sol_amount")) for r in known
            if profiles[r["user"]]["prior_sell_token_fraction"] >= 0.5
        )
        output.append({
            "mint": mint,
            "early_events": len(early),
            "post_10s_events": len(later),
            "last_observed_elapsed_ms": integer(rows[-1].get("elapsed_ms")),
            "early_buy_sol": buy_sol / 1e9,
            "early_sell_sol": sell_sol / 1e9,
            "early_net_sol": net_sol / 1e9,
            "early_sell_sol_share": sell_sol / total_sol if total_sol else None,
            "known_wallet_event_share": len(known) / len(early),
            "known_wallet_sol_share": known_sol / total_sol if total_sol else None,
            "known_wallet_prior_sell_fraction": weighted_prior / known_sol if known_sol else None,
            "high_prior_seller_sol_share": high_prior_sol / total_sol if total_sol else 0.0,
            "known_wallet_count": len({r["user"] for r in known}),
            "receipt_time_reserve_mark_return_after_10s_pct": (end_price / start_price - 1) * 100,
        })
    return output


def average_ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and values[order[j]] == values[order[i]]:
            j += 1
        rank = (i + 1 + j) / 2.0
        for k in order[i:j]:
            ranks[k] = rank
        i = j
    return ranks


def correlation(x, y):
    if len(x) != len(y) or len(x) < 3:
        return None
    mx, my = statistics.mean(x), statistics.mean(y)
    dx, dy = [v - mx for v in x], [v - my for v in y]
    denom = math.sqrt(sum(v*v for v in dx) * sum(v*v for v in dy))
    return sum(a*b for a, b in zip(dx, dy)) / denom if denom else None


def spearman(x, y):
    return correlation(average_ranks(x), average_ranks(y))


def partial_spearman(x, y, z):
    rxy, rxz, ryz = spearman(x, y), spearman(x, z), spearman(y, z)
    if None in (rxy, rxz, ryz) or abs(rxz) >= 1 or abs(ryz) >= 1:
        return None
    return (rxy - rxz * ryz) / math.sqrt((1-rxz*rxz) * (1-ryz*ryz))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input-root", required=True)
    ap.add_argument("--prior-session", required=True)
    ap.add_argument("--current-session", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args()
    prior_path = os.path.join(args.input_root, args.prior_session, "trade_events.jsonl")
    current_path = os.path.join(args.input_root, args.current_session, "trade_events.jsonl")
    if not os.path.isfile(prior_path) or not os.path.isfile(current_path):
        raise SystemExit("Both session trade_events.jsonl inputs must exist")

    profiles = build_prior_wallet_profiles(prior_path)
    rows = analyse_current(current_path, profiles)
    os.makedirs(args.output_dir, exist_ok=True)
    fields = list(rows[0]) if rows else ["mint"]
    with open(os.path.join(args.output_dir, "prior_wallet_sell_behaviour_by_mint.csv"),
              "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    usable = [r for r in rows if r["known_wallet_prior_sell_fraction"] is not None]
    x = [r["known_wallet_prior_sell_fraction"] for r in usable]
    y = [r["receipt_time_reserve_mark_return_after_10s_pct"] for r in usable]
    z = [r["early_net_sol"] for r in usable]
    summary = {
        "prior_session": args.prior_session,
        "current_session": args.current_session,
        "prior_wallet_profiles": len(profiles),
        "current_mints_with_post_10s_marks": len(rows),
        "current_mints_with_prior_profiled_wallets": len(usable),
        "spearman_prior_wallet_sell_fraction_vs_post_10s_mark_return": spearman(x, y) if usable else None,
        "spearman_early_net_sol_vs_post_10s_mark_return": spearman(z, y) if usable else None,
        "partial_spearman_prior_wallet_sell_fraction_vs_post_10s_mark_return_control_early_net_sol":
            partial_spearman(x, y, z) if usable else None,
        "high_prior_seller_mints": sum(r["high_prior_seller_sol_share"] > 0 for r in rows),
        "high_prior_seller_median_return_pct": statistics.median(
            [r["receipt_time_reserve_mark_return_after_10s_pct"] for r in rows
             if r["high_prior_seller_sol_share"] > 0]) if any(
                 r["high_prior_seller_sol_share"] > 0 for r in rows) else None,
        "no_high_prior_seller_median_return_pct": statistics.median(
            [r["receipt_time_reserve_mark_return_after_10s_pct"] for r in rows
             if r["high_prior_seller_sol_share"] == 0]) if any(
                 r["high_prior_seller_sol_share"] == 0 for r in rows) else None,
        "warnings": [
            "Prior wallet profiles use only the prior session's first 10 seconds per mint.",
            "Current features use only first-10-second events; future marks are outcome diagnostics only.",
            "Outcome is a receipt-time virtual-reserve mark ratio, not a continuous reserve-chain quote or executable fill.",
            "Same-slot transaction order is unavailable; receipt-time ordering is not chain execution order.",
            "Wallet sell fraction is an observed token-volume fraction, not realised PnL or wallet intent.",
            "Only wallets meeting the prior minimum of one buy and two total events receive a profile.",
            "This is a two-session exploratory association, not independent confirmation or an approved strategy rule."
        ]
    }
    with open(os.path.join(args.output_dir, "prior_wallet_sell_behaviour_summary.json"),
              "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
