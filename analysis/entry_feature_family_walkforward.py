#!/usr/bin/env python3
"""Prior-only, rule-based feature-family audit on strict-chain replay outcomes.

This is a diagnostic ablation, not a trade selector. Each session is scored
using robust feature normalization learned only from earlier sessions. No
outcomes or current-session distributions enter the score construction.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics
from collections import defaultdict
from pathlib import Path

FAMILIES = {
    "market_curve": {
        "price_impact": 1.0,
        "price_reclaim": 1.0,
    },
    "external_flow": {
        "net_buy_depth": 1.0,
        "buy_depth": 1.0,
        "sell_depth": -1.0,
        "buy_acceleration": 1.0,
        "late_net_flow": 1.0,
        "sell_acceleration": -1.0,
        "buy_flow_decay": -1.0,
        "negative_net_flow": -1.0,
    },
    "participant": {
        "unique_buyer_rate": 1.0,
        "effective_buyers": 1.0,
        "same_slot_buyer_breadth": 1.0,
        "top_buyer_share": -1.0,
    },
    "creator": {
        "launch_creator_net_sell": -1.0,
    },
    "chain_observability": {
        "connected_event_coverage": 1.0,
        "largest_chain_events": 1.0,
        "creator_identity_coverage": 1.0,
    },
}


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if line.strip():
                yield line_no, json.loads(line)


def median_scale(values):
    clean = [float(v) for v in values if isinstance(v, (int, float)) and math.isfinite(v)]
    if not clean:
        return None
    med = statistics.median(clean)
    mad = statistics.median(abs(v - med) for v in clean)
    scale = 1.4826 * mad
    if scale <= 1e-12:
        ordered = sorted(clean)
        q1 = ordered[int(0.25 * (len(ordered) - 1))]
        q3 = ordered[int(0.75 * (len(ordered) - 1))]
        scale = (q3 - q1) / 1.349
    if scale <= 1e-12:
        scale = 1.0
    return {"median": med, "scale": scale, "n": len(clean)}


def family_scores(flat, prior_stats, min_prior=30):
    scores, coverage = {}, {}
    for family, members in FAMILIES.items():
        values = []
        eligible = 0
        for feature, direction in members.items():
            stat = prior_stats.get(feature)
            value = flat.get(feature)
            if stat is None or stat["n"] < min_prior:
                continue
            if not isinstance(value, (int, float)) or not math.isfinite(value):
                continue
            z = (float(value) - stat["median"]) / stat["scale"]
            values.append(direction * max(-4.0, min(4.0, z)))
            eligible += 1
        coverage[family] = {"available_features": eligible, "total_features": len(members)}
        scores[family] = (sum(values) / len(values)) if values else None
    return scores, coverage


def average_ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and values[order[j]] == values[order[i]]:
            j += 1
        rank = (i + 1 + j) / 2.0
        for k in range(i, j):
            ranks[order[k]] = rank
        i = j
    return ranks


def pearson(x, y):
    if len(x) < 3 or len(x) != len(y):
        return None
    mx, my = statistics.mean(x), statistics.mean(y)
    dx, dy = [v - mx for v in x], [v - my for v in y]
    sx = math.sqrt(sum(v * v for v in dx))
    sy = math.sqrt(sum(v * v for v in dy))
    return sum(a * b for a, b in zip(dx, dy)) / (sx * sy) if sx and sy else None


def stratified_spearman(rows, score_key):
    session_rhos = []
    total_n = 0
    for session in sorted({r["session_id"] for r in rows}):
        group = [r for r in rows if r["session_id"] == session
                 and r.get(score_key) is not None
                 and r.get("exit_net_pct") is not None]
        if len(group) < 3:
            continue
        rho = pearson(
            average_ranks([float(r[score_key]) for r in group]),
            average_ranks([float(r["exit_net_pct"]) for r in group]),
        )
        if rho is not None:
            weight = len(group) - 1
            session_rhos.append((rho, weight, len(group)))
            total_n += len(group)
    weight_sum = sum(weight for _, weight, _ in session_rhos)
    rho = (sum(value * weight for value, weight, _ in session_rhos) / weight_sum
           if weight_sum else None)
    return {
        "n": total_n,
        "rho": rho,
        "evaluable_sessions": len(session_rhos),
        "aggregation": "sample_size_weighted_mean_of_within_session_spearman",
    }


def auc(rows, score_key):
    pairs = [(float(r[score_key]), 1 if float(r["exit_net_pct"]) > 0 else 0)
             for r in rows if r.get(score_key) is not None and r.get("exit_net_pct") is not None]
    positives = [s for s, y in pairs if y == 1]
    negatives = [s for s, y in pairs if y == 0]
    if not positives or not negatives:
        return None
    wins = sum(1.0 if p > n else 0.5 if p == n else 0.0
               for p in positives for n in negatives)
    return wins / (len(positives) * len(negatives))


def session_stratified_auc(rows, score_key):
    values = {}
    for session in sorted({r["session_id"] for r in rows}):
        group = [r for r in rows if r["session_id"] == session
                 and r.get(score_key) is not None
                 and r.get("exit_net_pct") is not None]
        value = auc(group, score_key)
        if value is not None:
            values[session] = {"n": len(group), "auc": value}
    mean_auc = (sum(v["auc"] for v in values.values()) / len(values)
                if values else None)
    return {
        "mean_auc": mean_auc,
        "evaluable_sessions": len(values),
        "per_session": values,
        "aggregation": "unweighted_mean_over_sessions_with_both_outcome_classes",
    }


def permutation_p(rows, score_key, observed, permutations=2000, seed=20261227):
    if observed is None:
        return None
    groups = defaultdict(list)
    for row in rows:
        if row.get(score_key) is not None and row.get("exit_net_pct") is not None:
            groups[row["session_id"]].append(row)
    if sum(len(v) for v in groups.values()) < 8:
        return None
    rng = random.Random(seed)
    extreme = 0
    valid = 0
    for _ in range(permutations):
        permuted = []
        for session, group in groups.items():
            outcomes = [float(r["exit_net_pct"]) for r in group]
            rng.shuffle(outcomes)
            permuted.extend({
                "session_id": session,
                score_key: float(row[score_key]),
                "exit_net_pct": outcome,
            } for row, outcome in zip(group, outcomes))
        stat = stratified_spearman(permuted, score_key)["rho"]
        if stat is None:
            continue
        valid += 1
        if abs(stat) >= abs(observed):
            extreme += 1
    return (extreme + 1) / (valid + 1) if valid else None


def bh_adjust(p_values):
    valid = sorted((float(p), key) for key, p in p_values.items() if p is not None)
    m = len(valid)
    out = {key: None for key in p_values}
    running = 1.0
    for rank in range(m, 0, -1):
        p, key = valid[rank - 1]
        running = min(running, p * m / rank)
        out[key] = min(1.0, running)
    return out


def load_session(session):
    feature_by_mint = {}
    for _, row in read_jsonl(session["features"]):
        if int(row.get("snapshot_ms", -1)) != 2000:
            continue
        mint = row.get("mint")
        if not mint:
            continue
        if mint in feature_by_mint:
            raise ValueError(f"duplicate 2s feature snapshot for {mint} in {session['session_id']}")
        flat = dict(row.get("features") or {})
        flat.update(row.get("quality") or {})
        feature_by_mint[mint] = flat

    payload = json.loads(Path(session["outcomes"]).read_text(encoding="utf-8"))
    trades = payload.get("trades", []) if isinstance(payload, dict) else payload
    trade_by_mint = {}
    for trade in trades:
        mint = trade.get("mint")
        if mint:
            trade_by_mint[mint] = trade

    rows = []
    for mint, trade in trade_by_mint.items():
        flat = feature_by_mint.get(mint)
        if flat is None:
            flat = {}
        rows.append({
            "session_id": session["session_id"],
            "mint": mint,
            "status": trade.get("status"),
            "reason": trade.get("reason"),
            "exit": trade.get("exit"),
            "exit_net_pct": trade.get("exit_net_pct"),
            "entry_attempted": trade.get("reason") != "no_external_buy_after_two_slot_wait",
            "features": flat,
        })
    return rows, feature_by_mint


def analyze(manifest, min_prior=30, permutations=2000, evaluation_session=None):
    history = defaultdict(list)
    all_rows = []
    session_summaries = []

    for session in manifest:
        rows, features = load_session(session)
        prior_stats = {name: median_scale(values) for name, values in history.items()}
        for row in rows:
            scores, coverage = family_scores(row["features"], prior_stats, min_prior)
            row.update(scores)
            row["family_coverage"] = coverage
        resolved = [r for r in rows if r["status"] == "resolved" and r.get("exit_net_pct") is not None]
        no_entry = sum(r.get("reason") == "no_external_buy_after_two_slot_wait" for r in rows)
        entered_unresolved = sum(r["status"] == "unresolved" and
                                 r.get("reason") != "no_external_buy_after_two_slot_wait" for r in rows)
        session_summaries.append({
            "session_id": session["session_id"],
            "feature_mints": len(features),
            "replay_candidate_rows": len(rows),
            "no_entry_abstentions": no_entry,
            "entry_attempts": len(rows) - no_entry,
            "resolved": len(resolved),
            "resolved_wins": sum(float(r["exit_net_pct"]) > 0 for r in resolved),
            "resolved_losses": sum(float(r["exit_net_pct"]) <= 0 for r in resolved),
            "entered_unresolved": entered_unresolved,
            "family_score_coverage": {
                family: sum(r.get(family) is not None for r in rows)
                for family in FAMILIES
            },
            "normalizer_training_sessions": [
                s["session_id"] for s in manifest[:len(session_summaries)]
            ],
            "normalizer_training_rows": {
                feature: len(values) for feature, values in history.items()
            },
        })
        all_rows.extend(rows)

        # Update normalizers only after every candidate in this session has
        # been scored. No current-session feature distribution can affect itself.
        for flat in features.values():
            for feature in set().union(*(set(members) for members in FAMILIES.values())):
                value = flat.get(feature)
                if isinstance(value, (int, float)) and math.isfinite(value):
                    history[feature].append(float(value))

    if evaluation_session is not None:
        session_ids = [session["session_id"] for session in manifest]
        if session_ids.count(evaluation_session) != 1 or not session_ids or session_ids[-1] != evaluation_session:
            raise ValueError("evaluation_session must appear exactly once and be the final manifest session")
        if len(manifest) < 2:
            raise ValueError("holdout evaluation requires at least one prior training session")
        analysis_rows = [row for row in all_rows if row["session_id"] == evaluation_session]
        analysis_sessions = [summary for summary in session_summaries
                             if summary["session_id"] == evaluation_session]
    else:
        analysis_rows = all_rows
        analysis_sessions = session_summaries

    scored = [r for r in analysis_rows if r.get("market_curve") is not None or
              r.get("external_flow") is not None or r.get("participant") is not None or
              r.get("creator") is not None or r.get("chain_observability") is not None]
    family_results = {}
    p_values = {}
    for family in FAMILIES:
        family_rows = [r for r in scored if r.get(family) is not None and
                       r["status"] == "resolved" and r.get("exit_net_pct") is not None]
        assoc = stratified_spearman(family_rows, family)
        p = permutation_p(family_rows, family, assoc["rho"], permutations=permutations,
                          seed=20261227 + list(FAMILIES).index(family))
        p_values[family] = p
        family_results[family] = {
            "resolved_n": len(family_rows),
            "wins": sum(float(r["exit_net_pct"]) > 0 for r in family_rows),
            "losses": sum(float(r["exit_net_pct"]) <= 0 for r in family_rows),
            "session_stratified_spearman": assoc,
            "session_stratified_auc": session_stratified_auc(family_rows, family),
            "permutation_p": p,
            "per_session": {
                s["session_id"]: {
                    "n": sum(r["session_id"] == s["session_id"] for r in family_rows),
                    "rho": stratified_spearman([r for r in family_rows
                                                if r["session_id"] == s["session_id"]], family)["rho"],
                    "auc": auc([r for r in family_rows
                                if r["session_id"] == s["session_id"]], family),
                } for s in analysis_sessions
            },
        }
    q_values = bh_adjust(p_values)
    for family in FAMILIES:
        family_results[family]["bh_q"] = q_values[family]

    evaluation_summary = next(
        (summary for summary in session_summaries
         if summary["session_id"] == evaluation_session), None
    ) if evaluation_session else None

    return {
        "protocol": ("prior_session_robust_normalized_feature_family_holdout_v1" if evaluation_session
                     else "prior_session_robust_normalized_feature_family_ablation_v1"),
        "evaluation_session": evaluation_session,
        "scoring_scope": "holdout_session_only" if evaluation_session else "all_scored_sessions",
        "entry_snapshot_ms": 2000,
        "outcome": "same-session strict exact-linear-chain event-fee replay outcome; resolved-only predictive statistics",
        "slippage_bps_each_side": 100,
        "minimum_prior_observations_per_feature": min_prior,
        "normalizer": "median and 1.4826*MAD from earlier sessions only; fallback IQR/1.349 then scale 1.0; z clipped to [-4,4]",
        "score": "unweighted signed mean of available prior-normalized family features; no fitted coefficients or current-session quantiles",
        "session_order": [s["session_id"] for s in manifest],
        "sessions": session_summaries,
        "evaluation_summary": evaluation_summary,
        "candidate_count": len(all_rows),
        "no_entry_abstentions": sum(s["no_entry_abstentions"] for s in session_summaries),
        "entry_attempts": sum(s["entry_attempts"] for s in session_summaries),
        "resolved": sum(s["resolved"] for s in session_summaries),
        "entered_unresolved": sum(s["entered_unresolved"] for s in session_summaries),
        "family_results": family_results,
        "warnings": [
            "This scores feature families on the existing first-external-buy entry family; it does not test alternative executable entry timing or order construction.",
            "Resolved-only family statistics are selected because entered-unresolved outcomes remain unresolved and are not relabelled.",
            "Session 1 is a normalizer warm-up and has no prior-session scores.",
            "Receipt-time 2s features are causal snapshots but are not exact chain execution timestamps.",
            "Family definitions and directions are structural hypotheses, not approved signals.",
            "AUC and rank associations are diagnostics, not executable portfolio PnL or evidence of profitability.",
            "Wallet recurrence and creator addresses are observed roles, not beneficial-ownership claims.",
            "No thresholds are fitted; no live trading or wallet signing is enabled.",
        ],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--min-prior", type=int, default=30)
    parser.add_argument("--permutations", type=int, default=2000)
    parser.add_argument("--evaluation-session", help="Score all earlier sessions as normalizer history, but calculate inferential results on this final session only.")
    args = parser.parse_args()
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    result = analyze(manifest, args.min_prior, args.permutations, args.evaluation_session)
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "evaluation_session": result["evaluation_session"],
        "scoring_scope": result["scoring_scope"],
        "evaluation_summary": result["evaluation_summary"],
        "candidate_count": result["candidate_count"],
        "no_entry_abstentions": result["no_entry_abstentions"],
        "entry_attempts": result["entry_attempts"],
        "resolved": result["resolved"],
        "entered_unresolved": result["entered_unresolved"],
        "family_results": result["family_results"],
        "output": args.output,
    }, indent=2))


if __name__ == "__main__":
    main()
