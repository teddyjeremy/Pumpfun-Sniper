#!/usr/bin/env python3
"""Matched point-in-time intelligence comparison on exact-chain replay outcomes."""
import argparse
import json
import math
import statistics
import zipfile
from pathlib import PurePosixPath


def rank(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    out = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and values[order[j]] == values[order[i]]:
            j += 1
        avg = (i + 1 + j) / 2.0
        for k in range(i, j):
            out[order[k]] = avg
        i = j
    return out


def corr(a, b):
    if len(a) < 3 or len(a) != len(b):
        return None
    ma, mb = statistics.mean(a), statistics.mean(b)
    da, db = [x-ma for x in a], [y-mb for y in b]
    den = math.sqrt(sum(x*x for x in da) * sum(y*y for y in db))
    return sum(x*y for x, y in zip(da, db))/den if den else None


def spearman(a, b):
    return corr(rank(a), rank(b))


def partial_spearman(rows, feature, controls, target="exit_net_pct"):
    clean = [r for r in rows if all(r.get(k) is not None for k in [feature, *controls, target])]
    if len(clean) < max(8, len(controls) + 4):
        return {"n": len(clean), "rho": None}
    ranked = {k: rank([float(r[k]) for r in clean]) for k in [feature, *controls, target]}
    # Small OLS solver using normal equations with pivoting.
    def residual(y, xs):
        X = [[1.0] + [xs[k][i] for k in controls] for i in range(len(y))]
        p = len(X[0])
        a = [[sum(row[j]*row[k] for row in X) for k in range(p)] +
             [sum(row[j]*y[i] for i, row in enumerate(X))] for j in range(p)]
        for col in range(p):
            pivot = max(range(col, p), key=lambda rr: abs(a[rr][col]))
            if abs(a[pivot][col]) < 1e-12:
                return [0.0] * len(y)
            a[col], a[pivot] = a[pivot], a[col]
            div = a[col][col]
            a[col] = [v/div for v in a[col]]
            for rr in range(p):
                if rr == col:
                    continue
                fac = a[rr][col]
                a[rr] = [u-fac*v for u, v in zip(a[rr], a[col])]
        beta = [a[j][-1] for j in range(p)]
        return [y[i]-sum(X[i][j]*beta[j] for j in range(p)) for i in range(len(y))]
    rx = residual(ranked[feature], ranked)
    ry = residual(ranked[target], ranked)
    return {"n": len(clean), "rho": corr(rx, ry)}


def load_archive(path, snapshot_ms=2000, slippage=100):
    rows, sessions = [], []
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        for sid in range(1, 6):
            feature_paths = [n for n in names if n.startswith(f"imported/s{sid}/") and n.endswith("/dynamic_features.jsonl")]
            if len(feature_paths) != 1:
                continue
            prefix = str(PurePosixPath(feature_paths[0]).parent)
            replay_path = f"{prefix}/strict-chain-replay/all-event-slippage-{slippage}bps.json"
            if replay_path not in names:
                continue
            features = {}
            for line in archive.read(feature_paths[0]).decode("utf-8").splitlines():
                if not line.strip():
                    continue
                item = json.loads(line)
                if int(item.get("snapshot_ms", -1)) == snapshot_ms:
                    mint = item["mint"]
                    if mint in features:
                        raise ValueError(f"duplicate {snapshot_ms}ms snapshot for {mint} in session {sid}")
                    features[mint] = item.get("features") or {}
            replay = json.loads(archive.read(replay_path))
            trades = {t["mint"]: t for t in replay.get("trades", [])}
            overlap = sorted(set(features) & set(trades))
            sessions.append({
                "session": sid, "feature_rows": len(features),
                "replay_trades": len(trades), "matched": len(overlap),
                "feature_missing": len(set(trades)-set(features)),
            })
            for mint in overlap:
                trade, feat = trades[mint], features[mint]
                row = {"session": sid, "mint": mint, "status": trade["status"],
                       "reason": trade.get("reason"),
                       "entry_attempted": trade.get("reason") != "no_external_buy_after_two_slot_wait",
                       "exit": trade.get("exit"), "exit_net_pct": trade.get("exit_net_pct"),
                       "later_continuous_states": trade.get("later_continuous_states"),
                       "last_continuous_mark_net_pct": trade.get("last_continuous_mark_net_pct"),
                       "entry_slot": trade.get("entry_slot"), "entry_ms": trade.get("entry_ms")}
                row.update({k: (float(v) if isinstance(v, (int, float)) else None)
                            for k, v in feat.items()})
                rows.append(row)
    return rows, sessions


def summarize(rows, sessions):
    resolved = [r for r in rows if r["status"] == "resolved" and r.get("exit_net_pct") is not None]
    feature_groups = {
        "market_curve": ["price_impact", "price_reclaim"],
        "external_flow": ["net_buy_depth", "buy_depth", "sell_depth",
                          "unique_buyer_rate", "effective_buyers", "top_buyer_share",
                          "buy_acceleration", "sell_acceleration", "buy_flow_decay",
                          "late_net_flow", "negative_net_flow", "same_slot_buyer_breadth"],
        "wallet_intelligence": ["wallet_recurrence"],
        "creator_intelligence": ["creator_net_sell"],
    }
    correlations = {}
    for group, fields in feature_groups.items():
        correlations[group] = {}
        for field in fields:
            vals = [r for r in resolved if r.get(field) is not None]
            if len(vals) >= 3 and len({r[field] for r in vals}) > 1:
                correlations[group][field] = {
                    "n": len(vals),
                    "spearman_rho": spearman([r[field] for r in vals],
                                              [r["exit_net_pct"] for r in vals])
                }
    per_session = {}
    for sid in sorted({r["session"] for r in rows}):
        sr = [r for r in rows if r["session"] == sid]
        rr = [r for r in sr if r["status"] == "resolved" and r.get("exit_net_pct") is not None]
        no_entry = sum(r.get("reason") == "no_external_buy_after_two_slot_wait" for r in sr)
        unresolved_after_entry = sum(r.get("reason") == "no_continuous_later_slot_TP_or_SL" for r in sr)
        zero_later = sum(r.get("reason") == "no_continuous_later_slot_TP_or_SL" and (r.get("later_continuous_states") or 0) == 0 for r in sr)
        observed_no_trigger = sum(r.get("reason") == "no_continuous_later_slot_TP_or_SL" and (r.get("later_continuous_states") or 0) > 0 for r in sr)
        item = {"matched": len(sr), "no_entry_abstentions": no_entry,
                "entry_attempts": len(sr)-no_entry, "resolved": len(rr),
                "unresolved_after_entry": unresolved_after_entry,
                "zero_later_continuous_states": zero_later,
                "observed_states_without_tp_sl": observed_no_trigger}
        for f in ["creator_net_sell", "wallet_recurrence", "net_buy_depth",
                  "unique_buyer_rate", "price_impact"]:
            valid = [r for r in rr if r.get(f) is not None]
            item[f] = {"n": len(valid),
                       "rho": spearman([r[f] for r in valid],
                                       [r["exit_net_pct"] for r in valid])
                       if len(valid) >= 3 and len({r[f] for r in valid}) > 1 else None}
        per_session[str(sid)] = item
    zero_later = [r for r in rows if r.get("reason") == "no_continuous_later_slot_TP_or_SL" and (r.get("later_continuous_states") or 0) == 0]
    observed_no_trigger = [r for r in rows if r.get("reason") == "no_continuous_later_slot_TP_or_SL" and (r.get("later_continuous_states") or 0) > 0]
    partials = {
        f: partial_spearman(resolved, f, ["net_buy_depth", "unique_buyer_rate"])
        for f in ["creator_net_sell", "wallet_recurrence", "price_impact",
                  "price_reclaim", "sell_depth", "top_buyer_share"]
    }
    return {
        "snapshot_ms": 2000,
        "slippage_bps_each_side": 100,
        "matched_cohort": len(rows),
        "no_entry_abstentions": sum(r.get("reason") == "no_external_buy_after_two_slot_wait" for r in rows),
        "entry_attempts": sum(r.get("reason") != "no_external_buy_after_two_slot_wait" for r in rows),
        "resolved": len(resolved),
        "unresolved_after_entry": sum(r.get("reason") == "no_continuous_later_slot_TP_or_SL" for r in rows),
        "unresolved_zero_later_states": len(zero_later),
        "unresolved_observed_states_no_tp_sl": len(observed_no_trigger),
        "observed_no_trigger_last_mark_median_pct": statistics.median([r["last_continuous_mark_net_pct"] for r in observed_no_trigger if r.get("last_continuous_mark_net_pct") is not None]) if any(r.get("last_continuous_mark_net_pct") is not None for r in observed_no_trigger) else None,
        "resolved_tp": sum(r.get("exit") == "TP" for r in resolved),
        "resolved_sl": sum(r.get("exit") == "SL" for r in resolved),
        "resolved_mean_net_pct": statistics.mean(r["exit_net_pct"] for r in resolved) if resolved else None,
        "sessions": sessions,
        "per_session": per_session,
        "resolved_only_feature_correlations": correlations,
        "partial_rank_correlations_controlling_net_buy_depth_and_unique_buyer_rate": partials,
        "warnings": [
            "2-second features are used as the pre-entry snapshot; later snapshots are deliberately excluded",
            "only mints with both a 2-second feature snapshot and an exact-chain replay row are in the matched cohort",
            "no_external_buy_after_two_slot_wait means no entry was made and is an abstention, not an open unresolved position",
            "no_continuous_later_slot_TP_or_SL means an entry occurred but its later exit path remains unresolved",
            "resolved-only return correlations are subject to outcome-selection bias because 309 entered paths remain unresolved",
            "100bps adverse slippage each side; event-fee replay; paper constant-product curve approximation",
            "matched cohort: 879 no-entry abstentions, 429 entry attempts, 120 resolved and 309 unresolved after entry; 283 entered paths have zero later continuous states and 26 have observed states but no TP/SL trigger",
            "wallet_recurrence and TradeEvent.creator are provisional observed identities, not beneficial ownership",
            "no threshold fitting, strategy promotion, or independent holdout claim",
        ],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--archive", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    rows, sessions = load_archive(args.archive)
    result = summarize(rows, sessions)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
