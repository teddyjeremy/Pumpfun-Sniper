#!/usr/bin/env python3
"""Matched dynamic-exit replay on exact linear Pump reserve chains.

Research-only. Entry candidates match strict-chain-curve-replay.py. Exit
triggers are evaluated on a chain state and fills occur only at the next eligible successor state. Missing/disconnected paths remain unresolved.
"""
import argparse
import importlib.util
import json
import math
import statistics
from bisect import bisect_left
from collections import defaultdict
from pathlib import Path

BASE_PATH = Path(__file__).with_name("strict-chain-curve-replay.py")
SPEC = importlib.util.spec_from_file_location("strict_chain_curve_replay", BASE_PATH)
BASE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BASE)

FEE_PATH = Path(__file__).with_name("transaction-fee-estimator.py")
FEE_SPEC = importlib.util.spec_from_file_location("transaction_fee_estimator", FEE_PATH)
FEE_ESTIMATOR = importlib.util.module_from_spec(FEE_SPEC)
FEE_SPEC.loader.exec_module(FEE_ESTIMATOR)

def normalize_network_fee_mode(mode):
    """Label exact historical participant fees as proxies, never bot fees."""
    if mode == "transaction":
        return "event_fee_proxy"
    if mode not in ("fixed", "event_fee_proxy", "prior_slot_p50", "prior_slot_p90"):
        raise ValueError("unsupported network fee mode: " + str(mode))
    return mode


POLICIES = ("fixed_8_5", "hard_cap_8", "volatility_stop", "adaptive_trailing_stop", "adaptive_trailing_stop_v2",
            "thesis_invalidation", "trailing", "flow_exhaustion",
            "trailing_with_cap", "flow_with_cap", "combined_legacy", "combined", "adaptive_combined_v3", "adaptive_combined_v4_precise_depth", "adaptive_combined_v5_fee_independent", "adaptive_combined_v6_launch_creator_aware")


def adaptive_trailing_boundary(peak_pct, volatility_pct, current_impact_bps,
                              entry_impact_bps, flow_net, flow_sells,
                              hard_cap_pct, previous_boundary=None, activation_pct=2.0, base_giveback_fraction=0.40):
    """Monotonic peak-relative stop using executable mark, volatility, depth and flow."""
    hard_floor = -abs(float(hard_cap_pct))
    previous = hard_floor if previous_boundary is None else max(hard_floor, float(previous_boundary))
    if peak_pct is None or peak_pct < activation_pct:
        return previous, {"active": False, "giveback_fraction": None,
                          "depth_deterioration": None}
    fraction = base_giveback_fraction - min(max(float(volatility_pct or 0.0), 0.0) * 0.025, 0.12)
    deterioration = None
    if current_impact_bps is not None and entry_impact_bps is not None and entry_impact_bps > 0:
        deterioration = current_impact_bps / entry_impact_bps
        if deterioration >= 2.0:
            fraction -= 0.12
        elif deterioration >= 1.5:
            fraction -= 0.08
    if flow_net is not None and flow_net <= 0 and flow_sells >= 2:
        fraction -= 0.10
    fraction = min(0.45, max(0.15, fraction))
    giveback = max(1.0, float(peak_pct) * fraction)
    candidate = max(hard_floor, float(peak_pct) - giveback)
    boundary = max(previous, candidate)
    return boundary, {"active": True, "giveback_fraction": fraction,
                      "giveback_pct_points": giveback,
                      "depth_deterioration": deterioration,
                      "candidate_boundary_pct": candidate}


def adaptive_protective_boundary(volatility_pct, current_impact_bps,
                                  entry_impact_bps, flow_net, flow_sells,
                                  hard_cap_pct, previous_boundary=None):
    """Monotonic initial stop that tightens with volatility, exit impact and sell flow."""
    hard_floor = -abs(float(hard_cap_pct))
    previous = hard_floor if previous_boundary is None else max(hard_floor, float(previous_boundary))
    volatility = max(0.0, float(volatility_pct or 0.0))
    base = -max(2.0, abs(float(hard_cap_pct)) - 1.5 * volatility)
    deterioration = None
    tightening = 0.0
    if current_impact_bps is not None and entry_impact_bps is not None and entry_impact_bps > 0:
        deterioration = current_impact_bps / entry_impact_bps
        if deterioration >= 2.0:
            tightening += 2.0
        elif deterioration >= 1.5:
            tightening += 1.0
    if flow_net is not None and flow_net <= 0 and flow_sells >= 2:
        tightening += 1.0
    candidate = max(hard_floor, min(-1.0, base + tightening))
    boundary = max(previous, candidate)
    return boundary, {
        "base_boundary_pct": base,
        "tightening_pct_points": tightening,
        "depth_deterioration": deterioration,
        "candidate_boundary_pct": candidate,
        "boundary_pct": boundary,
    }


def fixed_fee_floor_lamports(network_fee_lamports, max_fixed_fee_share_pct):
    """Minimum stake keeping round-trip fixed network fees within a configured share."""
    if max_fixed_fee_share_pct is None:
        return 0
    if network_fee_lamports < 0 or max_fixed_fee_share_pct <= 0:
        raise ValueError("network fee must be non-negative and fixed-fee share percent positive")
    return int(math.ceil(2 * network_fee_lamports * 100.0 / max_fixed_fee_share_pct))


def risk_budget_stake_lamports(max_stake_lamports, sol_usd, account_equity_usd,
                              risk_budget_pct, stress_loss_pct, max_open_positions):
    """Allocate a portfolio risk budget evenly across its maximum open-position slots."""
    if account_equity_usd <= 0 or sol_usd <= 0:
        raise ValueError("account equity and SOL/USD must be positive")
    if not 0 < risk_budget_pct <= 100:
        raise ValueError("risk budget percent must be in (0, 100]")
    if not 0 < stress_loss_pct <= 100:
        raise ValueError("stress loss percent must be in (0, 100]")
    if max_open_positions < 1:
        raise ValueError("max open positions must be >= 1")
    risk_dollars = account_equity_usd * risk_budget_pct / 100.0 / max_open_positions
    stake_usd = min(max_stake_lamports / BASE.LAMPORTS * sol_usd,
                    risk_dollars / (stress_loss_pct / 100.0))
    return max(0, int(stake_usd / sol_usd * BASE.LAMPORTS))

def stake_for_risk_allocation(max_stake_lamports, sol_usd, risk_allocation_usd,
                               stress_loss_pct):
    if sol_usd <= 0 or risk_allocation_usd < 0:
        raise ValueError("SOL/USD must be positive and risk allocation non-negative")
    if not 0 < stress_loss_pct <= 100:
        raise ValueError("stress loss percent must be in (0, 100]")
    stake_usd = min(max_stake_lamports / BASE.LAMPORTS * sol_usd,
                    risk_allocation_usd / (stress_loss_pct / 100.0))
    return max(0, int(stake_usd / sol_usd * BASE.LAMPORTS))


def available_session_risk_usd(total_budget_usd, realized_loss_used_usd, active):
    reserved = sum(float(item.get("reserved_risk_usd", 0.0)) for item in active)
    return max(0.0, float(total_budget_usd) - float(realized_loss_used_usd) - reserved)


def release_session_risk(active, entry_slot, realized_loss_used_usd):
    remaining = []
    realized = float(realized_loss_used_usd)
    for item in active:
        exit_slot = item.get("exit_slot")
        if exit_slot is not None and exit_slot < entry_slot:
            pnl = float(item.get("stake_usd", 0.0)) * float(item.get("exit_net_pct", 0.0)) / 100.0
            realized += max(0.0, -pnl)
        else:
            remaining.append(item)
    return remaining, realized


def reserve_portfolio_batch(active, entry_slot, batch_size, max_open_positions):
    """Reserve same-slot entries atomically; do not invent cross-mint transaction order."""
    remaining = [item for item in active
                 if item["exit_slot"] is None or item["exit_slot"] >= entry_slot]
    available = len(remaining) + batch_size <= max_open_positions
    return remaining, available

def event_fee_bps(event, fallback):
    value = BASE.event_fee_bps(event)
    return fallback if value is None else value

def estimate_exit_impact_bps(tokens, token_reserve):
    if tokens <= 0 or token_reserve <= 0:
        return None
    return BASE.ceildiv(tokens * 10_000, token_reserve + tokens)


def estimate_exit_impact_bps_precise(tokens, token_reserve):
    """Unrounded reserve-derived sell impact, for diagnostics only."""
    if tokens <= 0 or token_reserve <= 0:
        return None
    return (tokens * 10_000) / (token_reserve + tokens)

def depth_capped_entry(max_spend, x, y, fee, slippage_bps, max_impact_bps):
    """Largest affordable stake whose immediate curve liquidation impact is within cap."""
    low, high = 1, max_spend
    best = None
    while low <= high:
        spend = (low + high) // 2
        tokens = BASE.buy_tokens(spend, x, y, fee, slippage_bps)
        impact = estimate_exit_impact_bps(tokens, y) if tokens else None
        if tokens and impact is not None and impact <= max_impact_bps:
            best = (spend, tokens, impact)
            low = spend + 1
        else:
            high = spend - 1
    return best

def external_flow(events, launch_creator=None):
    net, sells = 0, 0
    for event in events:
        user, creator = event.get("user"), event.get("creator")
        if not user or user == creator or (
            launch_creator is not None and str(user) == str(launch_creator)
        ):
            continue
        try:
            amount = int(event.get("sol_amount", 0))
        except (TypeError, ValueError):
            continue
        if event.get("is_buy"):
            net += amount
        else:
            net -= amount
            sells += 1
    return net, sells

def load_launch_creator_map(launches_path):
    """Load immutable creator_arg identities; never infer them from mutable trade rows."""
    if not launches_path:
        raise ValueError("a launches.jsonl file is required for creator-safe dynamic replay")
    return BASE.load_launch_creators(launches_path)


def normalize_chain_entry(chain_event, entry_candidate):
    """Adapt reconstructed chain state to the dynamic replay's normalized row shape."""
    normalized = dict(chain_event)
    normalized["_post"] = tuple(int(value) for value in chain_event["post_state"])
    normalized["_slot"] = int(chain_event["slot"])
    normalized["_ms"] = int(chain_event["elapsed_ms"])
    normalized["_line"] = int(chain_event["input_line"])
    # The triggering wallet belongs to the candidate trade, even when the
    # executable post-transaction state is represented by a later row.
    normalized["_wallet"] = entry_candidate.get("_wallet")
    return normalized


def hypothetical_network_fee_observation(event, fee_records, network_fee_mode, fee_cache=None):
    """Return a labelled participant-fee proxy or prior-slot environment proxy."""
    network_fee_mode = normalize_network_fee_mode(network_fee_mode)
    if network_fee_mode == "event_fee_proxy":
        return FEE_ESTIMATOR.fee_for_event(event, fee_records)
    if network_fee_mode in ("prior_slot_p50", "prior_slot_p90"):
        slot = int(event["slot"])
        if fee_cache is not None and slot in fee_cache:
            return fee_cache[slot]
        percentile = 50 if network_fee_mode == "prior_slot_p50" else 90
        estimate = FEE_ESTIMATOR.estimate_prior_slot_fee(
            fee_records, slot, percentile=percentile)
        return {**estimate, "source": network_fee_mode}
    raise ValueError(f"unsupported hypothetical network fee mode: {network_fee_mode}")


def build_prior_slot_fee_cache(fee_records, current_slots, lookback_slots=32,
                               minimum_samples=5, percentile=90):
    """Precompute causal prior-slot fee estimates once for every replay slot."""
    if percentile not in (50, 90):
        raise ValueError("percentile must be 50 or 90")
    fees_by_slot = defaultdict(list)
    for record in fee_records.values():
        fees_by_slot[int(record["slot"])].append(int(record["fee_lamports"]))
    prior_slots = sorted(fees_by_slot)
    cache = {}
    for current_slot in set(int(slot) for slot in current_slots):
        index = bisect_left(prior_slots, current_slot)
        selected_slots = prior_slots[max(0, index - lookback_slots):index]
        fees = [
            fee for slot in selected_slots for fee in fees_by_slot[slot]
            if slot < current_slot
        ]
        if len(fees) < minimum_samples:
            cache[current_slot] = {
                "fee_lamports": None, "sample_count": len(fees),
                "slots_used": len(selected_slots), "percentile": percentile,
                "reason": "insufficient_prior_slot_fee_samples",
                "source": "prior_slot_p90" if percentile == 90 else "prior_slot_p50",
            }
            continue
        ordered = sorted(fees)
        rank = max(1, math.ceil(percentile / 100.0 * len(ordered)))
        cache[current_slot] = {
            "fee_lamports": ordered[rank - 1], "sample_count": len(fees),
            "slots_used": len(selected_slots), "percentile": percentile,
            "reason": None,
            "source": "prior_slot_p90" if percentile == 90 else "prior_slot_p50",
        }
    return cache


def eligible_entry_candidates(rows, screen_slot, entry_min_ms=2000, entry_max_ms=10000):
    """Select one external buy strictly inside the configured launch-age window."""
    if entry_min_ms < 0 or entry_max_ms <= entry_min_ms:
        raise ValueError("entry window must satisfy 0 <= min < max")
    return [
        row for row in rows
        if row["_external"] and row.get("is_buy")
        and entry_min_ms < row["_ms"] < entry_max_ms
        and row["_slot"] >= screen_slot + 2
    ]


def build_entries(raw_path, chain_path, stake_usd, sol_usd, fixed_fee,
                  slippage_bps, screen_mode, fee_mode, sizing_mode,
                  max_exit_impact_bps, account_equity_usd, risk_budget_pct,
                  stress_loss_pct, max_open_positions, network_fee_lamports=65000,
                  max_fixed_fee_share_pct=None, network_fee_mode="fixed",
                  launches_path=None, entry_min_ms=2000, entry_max_ms=10000):
    network_fee_mode = normalize_network_fee_mode(network_fee_mode)
    launch_creator_by_mint = load_launch_creator_map(launches_path)
    rows = BASE.load_raw(raw_path, exit_horizon_ms=0,
                         launch_creators=launch_creator_by_mint)
    fee_records, fee_index_coverage = FEE_ESTIMATOR.build_fee_index(rows)
    chains = BASE.load_chains(chain_path)
    unique_chains = {info[0]: info[2] for info in chains.values()}
    fee_cache = build_prior_slot_fee_cache(
        fee_records,
        [event["slot"] for chain in unique_chains.values() for event in chain
         if event.get("slot") is not None],
        percentile=50 if network_fee_mode == "prior_slot_p50" else 90,
    )
    passed, screen_metrics = BASE.screen_mints(rows, screen_mode)
    stake = round(stake_usd / sol_usd * BASE.LAMPORTS)
    risk_budget_usd = account_equity_usd * risk_budget_pct / 100.0
    entries = []
    coverage = {
        "entry_window_ms": {"min_exclusive": entry_min_ms, "max_exclusive": entry_max_ms},
        "successful_sol_trade_rows": len(rows),
        "screen_passes": len(passed),
        "no_entry_candidate": 0,
        "entry_not_in_linear_chain": 0,
        "entry_fee_missing": 0,
        "entry_quote_failed": 0,
        "depth_cap_rejected": 0,
        "depth_cap_applied": 0,
        "fixed_fee_share_rejected": 0,
        "transaction_fee_entry_insufficient": 0,
        "transaction_fee_exit_estimate_insufficient": 0,
        "matched_entries": 0,
        "launch_creator_identity_available_entries": 0,
        "launch_creator_identity_missing_entries": 0,
        "launch_creator_selected_entry_count": 0,
    }
    for mint, arr in passed.items():
        early = [r for r in arr if r["_ms"] <= 2000]
        if not early:
            coverage["no_entry_candidate"] += 1
            continue
        screen_slot = max(r["_slot"] for r in early)
        candidates = eligible_entry_candidates(
            arr, screen_slot, entry_min_ms, entry_max_ms)
        if not candidates:
            coverage["no_entry_candidate"] += 1
            continue
        entry_candidate = min(candidates, key=lambda r: (r["_ms"], r["_slot"], r["_line"]))
        chain_info = chains.get(entry_candidate["_line"])
        if chain_info is None:
            coverage["entry_not_in_linear_chain"] += 1
            continue
        chain_id, pos, chain = chain_info
        # Execute the hypothetical entry only after every same-mint event in
        # the triggering Solana transaction has updated the reserve state.
        candidate_signature = entry_candidate.get("signature")
        if candidate_signature:
            same_transaction_positions = [
                index for index, event in enumerate(chain)
                if event.get("signature") == candidate_signature
            ]
            if same_transaction_positions:
                pos = max(same_transaction_positions)
        entry = normalize_chain_entry(chain[pos], entry_candidate)
        entry_fee = fixed_fee if fee_mode == "fixed" else event_fee_bps(entry_candidate, None)
        if entry_fee is None:
            coverage["entry_fee_missing"] += 1
            continue
        entry_transaction_fee = None
        expected_exit_transaction_fee = None
        if network_fee_mode == "event_fee_proxy":
            entry_fee_observation = hypothetical_network_fee_observation(entry_candidate, fee_records, network_fee_mode)
            exit_fee_estimate = FEE_ESTIMATOR.estimate_prior_slot_fee(fee_records, entry["_slot"], percentile=90)
            if entry_fee_observation["fee_lamports"] is None:
                coverage["transaction_fee_entry_insufficient"] += 1
                continue
            if exit_fee_estimate["fee_lamports"] is None:
                coverage["transaction_fee_exit_estimate_insufficient"] += 1
                continue
            entry_transaction_fee = entry_fee_observation["fee_lamports"]
            expected_exit_transaction_fee = exit_fee_estimate["fee_lamports"]
        elif network_fee_mode in ("prior_slot_p50", "prior_slot_p90"):
            entry_fee_estimate = fee_cache.get(entry["_slot"])
            exit_fee_estimate = fee_cache.get(entry["_slot"])
            if entry_fee_estimate["fee_lamports"] is None:
                coverage["transaction_fee_entry_insufficient"] += 1
                continue
            if exit_fee_estimate["fee_lamports"] is None:
                coverage["transaction_fee_exit_estimate_insufficient"] += 1
                continue
            entry_transaction_fee = entry_fee_estimate["fee_lamports"]
            expected_exit_transaction_fee = exit_fee_estimate["fee_lamports"]
        x_entry, y_entry = entry["_post"]
        if sizing_mode in ("risk_budget", "session_risk_budget"):
            risk_stake = risk_budget_stake_lamports(
                stake, sol_usd, account_equity_usd, risk_budget_pct, stress_loss_pct,
                max_open_positions)
            sized = depth_capped_entry(risk_stake, x_entry, y_entry, entry_fee,
                                       slippage_bps, max_exit_impact_bps)
            if sized is None:
                coverage["depth_cap_rejected"] += 1
                continue
            actual_stake, tokens, entry_impact_bps = sized
            if actual_stake < risk_stake:
                coverage["depth_cap_applied"] += 1
        elif sizing_mode == "depth_cap":
            sized = depth_capped_entry(stake, x_entry, y_entry, entry_fee,
                                       slippage_bps, max_exit_impact_bps)
            if sized is None:
                coverage["depth_cap_rejected"] += 1
                continue
            actual_stake, tokens, entry_impact_bps = sized
            if actual_stake < stake:
                coverage["depth_cap_applied"] += 1
        else:
            actual_stake = stake
            tokens = BASE.buy_tokens(actual_stake, x_entry, y_entry, entry_fee, slippage_bps)
            entry_impact_bps = estimate_exit_impact_bps(tokens, y_entry) if tokens else None
        if not tokens:
            coverage["entry_quote_failed"] += 1
            continue
        if network_fee_mode in ("event_fee_proxy", "prior_slot_p50", "prior_slot_p90") and max_fixed_fee_share_pct is not None:
            fee_floor = int(math.ceil((entry_transaction_fee + expected_exit_transaction_fee) * 100.0 / max_fixed_fee_share_pct))
        else:
            fee_floor = fixed_fee_floor_lamports(network_fee_lamports, max_fixed_fee_share_pct)
        if actual_stake < fee_floor:
            coverage["fixed_fee_share_rejected"] += 1
            continue
        launch_creator = launch_creator_by_mint.get(str(mint))
        if launch_creator is None:
            coverage["launch_creator_identity_missing_entries"] += 1
        else:
            coverage["launch_creator_identity_available_entries"] += 1
            if entry.get("_wallet") and str(entry["_wallet"]) == launch_creator:
                coverage["launch_creator_selected_entry_count"] += 1
        post_events = chain[pos + 1:]
        post_later_slot = sum(1 for event in post_events
                              if int(event.get("slot", -1)) > entry["_slot"])
        post_fee_events = sum(1 for event in post_events
                              if event_fee_bps(event, None) is not None)
        entries.append({
            "mint": mint, "chain_id": chain_id, "entry": entry,
            "launch_creator": launch_creator,
            "entry_pos": pos, "entry_candidate_source_line": entry_candidate["_line"],
            "chain": chain, "tokens": tokens,
            "stake": actual_stake, "entry_fee_bps": entry_fee,
            "network_fee_mode": network_fee_mode, "fee_records": fee_records, "fee_cache": fee_cache,
            "entry_transaction_fee_lamports": entry_transaction_fee,
            "expected_exit_transaction_fee_lamports": expected_exit_transaction_fee,
            "entry_exit_impact_bps": entry_impact_bps,
            "entry_exit_impact_bps_precise": estimate_exit_impact_bps_precise(tokens, y_entry),
            "max_stake_lamports": stake,
            "portfolio_risk_budget_usd": risk_budget_usd if sizing_mode in ("risk_budget", "session_risk_budget") else None,
            "max_open_positions": max_open_positions if sizing_mode in ("risk_budget", "session_risk_budget") else None,
            "stress_loss_pct": stress_loss_pct if sizing_mode in ("risk_budget", "session_risk_budget") else None,
            "planned_stress_loss_usd": (actual_stake / BASE.LAMPORTS * sol_usd *
                                        stress_loss_pct / 100.0) if sizing_mode in ("risk_budget", "session_risk_budget") else None,
            "screen_metrics": screen_metrics.get(mint, {}),
            "post_entry_chain_states": len(post_events),
            "post_entry_later_slot_states": post_later_slot,
            "post_entry_fee_states": post_fee_events,
        })
    coverage["transaction_fee_index"] = fee_index_coverage
    coverage["matched_entries"] = len(entries)
    coverage["session_end_slot_from_all_linear_chains"] = max(
        (int(event["slot"]) for _, _, chain in chains.values()
         for event in chain if event.get("slot") is not None), default=0)
    coverage["actual_stake_lamports"] = {
        "min": min((e["stake"] for e in entries), default=0),
        "median": statistics.median([e["stake"] for e in entries]) if entries else 0,
        "max": max((e["stake"] for e in entries), default=0),
    }
    coverage["entry_exit_impact_bps"] = {
        "min": min((e["entry_exit_impact_bps"] for e in entries if e["entry_exit_impact_bps"] is not None), default=0),
        "median": statistics.median([e["entry_exit_impact_bps"] for e in entries if e["entry_exit_impact_bps"] is not None]) if entries else 0,
        "max": max((e["entry_exit_impact_bps"] for e in entries if e["entry_exit_impact_bps"] is not None), default=0),
    }
    return entries, coverage


def final_transaction_event_indices(chain):
    """Indices of each signature's final same-mint reserve state in a linear chain.

    A transaction can emit multiple TradeEvents for one mint. Intermediate
    notifications are not independently executable states; retain only the
    final event for each signature. Rows without signatures remain individual.
    """
    last_index = {}
    for index, event in enumerate(chain):
        signature = event.get("signature")
        key = ("signature", str(signature)) if signature else ("row", index)
        last_index[key] = index
    return set(last_index.values())

def execute_policy(position, policy, network_fee, fixed_fee, slippage_bps,
                   fee_mode, hard_cap_pct=8.0, exit_delay_states=0, network_fee_mode="fixed"):
    network_fee_mode = normalize_network_fee_mode(network_fee_mode)
    chain, entry = position["chain"], position["entry"]
    tokens, stake = position["tokens"], position["stake"]
    horizon = position["exit_horizon_ms"]
    history, marks = [], []
    peak, skipped_missing_fee, observations, trigger = None, 0, 0, None
    trailing_boundary = -abs(hard_cap_pct)
    trailing_diagnostics = {}
    protective_boundary = -abs(hard_cap_pct)
    protective_diagnostics = {}
    last_observed_slot, last_observed_ms, last_mark_net_pct = None, None, None
    mark_history = []
    adaptive_state_history = []
    executable_event_indices = final_transaction_event_indices(chain)
    entry_fee = position["entry_fee_bps"]
    entry_proceeds = BASE.sell_lamports(tokens, *entry["_post"], entry_fee, slippage_bps)
    previous_observed_slot = entry["_slot"]
    previous_observed_ms = entry.get("_ms")
    previous_observed_net_pct = None
    previous_observed_policy_pct = None
    if network_fee_mode in ("event_fee_proxy", "prior_slot_p50", "prior_slot_p90"):
        entry_network_fee = position["entry_transaction_fee_lamports"]
        expected_exit_network_fee = position["expected_exit_transaction_fee_lamports"]
        fee_share_pct = ((entry_network_fee + expected_exit_network_fee) / stake * 100.0 if stake > 0 else 0.0)
    else:
        entry_network_fee = expected_exit_network_fee = network_fee
        fee_share_pct = (2 * network_fee / stake * 100.0) if stake > 0 else 0.0
    fee_independent_policy = policy in ("adaptive_combined_v5_fee_independent", "adaptive_combined_v6_launch_creator_aware")
    launch_creator_flow_policy = policy == "adaptive_combined_v6_launch_creator_aware"
    if entry_proceeds is not None:
        entry_mark = FEE_ESTIMATOR.round_trip_net_pct(entry_proceeds, stake, entry_network_fee, expected_exit_network_fee)
        if network_fee_mode not in ("event_fee_proxy", "prior_slot_p50", "prior_slot_p90"):
            entry_mark = ((entry_proceeds - 2 * network_fee) / stake - 1) * 100
        previous_observed_net_pct = entry_mark
        previous_observed_policy_pct = entry_mark + fee_share_pct if fee_independent_policy else entry_mark
        mark_history.append({"slot": entry["_slot"], "net_pct": entry_mark,
                             "risk_pct": entry_mark + fee_share_pct, "kind": "entry_mark"})

    for idx in range(position["entry_pos"] + 1, len(chain)):
        if idx not in executable_event_indices:
            continue
        event = chain[idx]
        try:
            slot = int(event["slot"])
            event_ms = int(event["elapsed_ms"]) if event.get("elapsed_ms") is not None else None
        except (KeyError, TypeError, ValueError):
            continue
        # Chain position, not receipt timestamp, orders post-entry events.
        # The chain is included only when reserve reconstruction marked it linear.
        if slot < entry["_slot"]:
            continue
        if horizon and event_ms is not None and event_ms >= horizon:
            continue
        fee = fixed_fee if fee_mode == "fixed" else event_fee_bps(event, None)
        if fee is None:
            skipped_missing_fee += 1
            continue
        exit_transaction_fee = None
        if network_fee_mode == "event_fee_proxy":
            transaction_fee = FEE_ESTIMATOR.fee_for_event(event, position["fee_records"])
            if transaction_fee["fee_lamports"] is None:
                skipped_missing_fee += 1
                continue
            exit_transaction_fee = transaction_fee["fee_lamports"]
        elif network_fee_mode in ("prior_slot_p50", "prior_slot_p90"):
            transaction_fee = hypothetical_network_fee_observation(event, position["fee_records"], network_fee_mode, position.get("fee_cache"))
            if transaction_fee["fee_lamports"] is None:
                skipped_missing_fee += 1
                continue
            exit_transaction_fee = transaction_fee["fee_lamports"]
        try:
            x, y = map(int, event["post_state"])
        except (KeyError, TypeError, ValueError):
            continue
        proceeds = BASE.sell_lamports(tokens, x, y, fee, slippage_bps)
        if proceeds is None:
            continue
        net_pct = (FEE_ESTIMATOR.round_trip_net_pct(proceeds, stake, entry_network_fee, exit_transaction_fee)
                   if network_fee_mode in ("event_fee_proxy", "prior_slot_p50", "prior_slot_p90") else ((proceeds - 2 * network_fee) / stake - 1) * 100)
        prior_observed_slot = previous_observed_slot
        prior_observed_ms = previous_observed_ms
        prior_observed_net_pct = previous_observed_net_pct
        risk_pct = net_pct + fee_share_pct if fee_independent_policy else net_pct
        prior_observed_policy_pct = previous_observed_policy_pct
        prior_trailing_boundary = trailing_boundary
        prior_protective_boundary = protective_boundary
        observations += 1
        last_observed_slot, last_observed_ms, last_mark_net_pct = slot, event_ms, net_pct
        mark_history.append({"slot": slot, "net_pct": net_pct, "risk_pct": risk_pct, "kind": "post_entry_mark"})
        marks.append(risk_pct if fee_independent_policy else net_pct)
        if len(marks) > 6:
            marks.pop(0)
        policy_mark_pct = risk_pct if fee_independent_policy else net_pct
        peak = policy_mark_pct if peak is None else max(peak, policy_mark_pct)
        history.append(event)
        flow_net, flow_sells = external_flow(
            history[-5:], position.get("launch_creator") if launch_creator_flow_policy else None)
        mark_changes = [marks[i] - marks[i - 1] for i in range(1, len(marks))]
        volatility = statistics.pstdev(mark_changes) if len(mark_changes) >= 2 else 0.0

        reason = None
        if policy == "fixed_8_5":
            if net_pct >= 8: reason = "fixed_take_profit"
            elif net_pct <= -5: reason = "fixed_stop_loss"
        elif policy == "hard_cap_8":
            if net_pct <= -hard_cap_pct: reason = "hard_loss_cap"
        elif policy == "volatility_stop":
            # Higher observed volatility tightens the boundary toward -2%.
            boundary = -max(2.0, hard_cap_pct - 1.5 * volatility)
            if net_pct <= -hard_cap_pct: reason = "hard_loss_cap"
            elif net_pct <= boundary: reason = "volatility_scaled_stop"
        elif policy == "thesis_invalidation":
            if flow_net <= 0 and flow_sells >= 2:
                reason = "entry_flow_thesis_invalidated"
            elif net_pct <= -hard_cap_pct:
                reason = "hard_loss_cap"
        elif policy == "trailing":
            if peak >= 4.0 and net_pct <= max(1.0, peak * 0.65):
                reason = "peak_giveback"
        elif policy == "adaptive_trailing_stop":
            current_impact = estimate_exit_impact_bps(tokens, y)
            trailing_boundary, trailing_diagnostics = adaptive_trailing_boundary(
                peak, volatility, current_impact, position.get("entry_exit_impact_bps"),
                flow_net, flow_sells, hard_cap_pct, trailing_boundary)
            if net_pct <= -hard_cap_pct:
                reason = "hard_loss_cap"
            elif trailing_diagnostics.get("active") and net_pct <= trailing_boundary:
                reason = "adaptive_trailing_stop"
        elif policy == "adaptive_trailing_stop_v2":
            current_impact = estimate_exit_impact_bps(tokens, y)
            trailing_boundary, trailing_diagnostics = adaptive_trailing_boundary(
                peak, volatility, current_impact, position.get("entry_exit_impact_bps"),
                flow_net, flow_sells, hard_cap_pct, trailing_boundary,
                activation_pct=4.0, base_giveback_fraction=0.35)
            if net_pct <= -hard_cap_pct:
                reason = "hard_loss_cap"
            elif trailing_diagnostics.get("active") and net_pct <= trailing_boundary:
                reason = "adaptive_trailing_stop_v2"
        elif policy in ("adaptive_combined_v3", "adaptive_combined_v4_precise_depth", "adaptive_combined_v5_fee_independent", "adaptive_combined_v6_launch_creator_aware"):
            current_impact_integer = estimate_exit_impact_bps(tokens, y)
            current_impact = (
                estimate_exit_impact_bps_precise(tokens, y)
                if policy in ("adaptive_combined_v4_precise_depth", "adaptive_combined_v5_fee_independent", "adaptive_combined_v6_launch_creator_aware")
                else current_impact_integer
            )
            entry_impact_for_policy = (
                position.get("entry_exit_impact_bps_precise")
                if policy in ("adaptive_combined_v4_precise_depth", "adaptive_combined_v5_fee_independent", "adaptive_combined_v6_launch_creator_aware")
                else position.get("entry_exit_impact_bps")
            )
            protective_boundary, protective_diagnostics = adaptive_protective_boundary(
                volatility, current_impact, entry_impact_for_policy,
                flow_net, flow_sells, hard_cap_pct, protective_boundary)
            trailing_boundary, trailing_diagnostics = adaptive_trailing_boundary(
                peak, volatility, current_impact, entry_impact_for_policy,
                flow_net, flow_sells, hard_cap_pct, trailing_boundary,
                activation_pct=4.0, base_giveback_fraction=0.35)
            protective_crossed = (
                prior_observed_policy_pct is not None
                and prior_observed_policy_pct > protective_boundary
                and policy_mark_pct <= protective_boundary
            )
            protective_boundary_tightened_past_previous_mark = (
                prior_observed_policy_pct is not None
                and prior_observed_policy_pct <= protective_boundary
                and prior_observed_policy_pct > prior_protective_boundary
            )
            trailing_crossed = (
                trailing_diagnostics.get("active", False)
                and prior_observed_policy_pct is not None
                and prior_observed_policy_pct > trailing_boundary
                and policy_mark_pct <= trailing_boundary
            )
            current_impact_precise = estimate_exit_impact_bps_precise(tokens, y)
            entry_impact_precise = position.get("entry_exit_impact_bps_precise")
            impact_ratio = (
                current_impact_integer / position["entry_exit_impact_bps"]
                if current_impact_integer is not None
                and position.get("entry_exit_impact_bps") not in (None, 0)
                else None
            )
            impact_ratio_precise = (
                current_impact_precise / entry_impact_precise
                if current_impact_precise is not None
                and entry_impact_precise not in (None, 0)
                else None
            )
            adaptive_state_history.append({
                "slot": slot,
                "elapsed_ms": event_ms,
                "net_pct": net_pct,
                "risk_pct": policy_mark_pct,
                "previous_net_pct": prior_observed_net_pct,
                "previous_risk_pct": prior_observed_policy_pct,
                "mark_change_pct_points": (
                    policy_mark_pct - prior_observed_policy_pct
                    if prior_observed_policy_pct is not None else None
                ),
                "peak_net_pct": peak,
                "volatility_pct": volatility,
                "current_exit_impact_bps": current_impact_integer,
                "entry_exit_impact_bps": position.get("entry_exit_impact_bps"),
                "exit_impact_ratio": impact_ratio,
                "current_exit_impact_bps_precise": current_impact_precise,
                "entry_exit_impact_bps_precise": entry_impact_precise,
                "exit_impact_ratio_precise": impact_ratio_precise,
                "external_flow_net_lamports_last_5": flow_net,
                "external_sell_count_last_5": flow_sells,
                "launch_creator_flow_filter_applied": launch_creator_flow_policy,
                "launch_creator_wallet": position.get("launch_creator") if launch_creator_flow_policy else None,
                "protective_boundary_pct": protective_boundary,
                "previous_protective_boundary_pct": prior_protective_boundary,
                "protective_boundary_crossed_between_observations": protective_crossed,
                "protective_boundary_tightened_past_previous_mark": protective_boundary_tightened_past_previous_mark,
                "protective_crossing_gap_pct_points": (
                    policy_mark_pct - prior_observed_policy_pct
                    if protective_crossed else None
                ),
                "trailing_boundary_pct": trailing_boundary,
                "previous_trailing_boundary_pct": prior_trailing_boundary,
                "trailing_boundary_crossed_between_observations": trailing_crossed,
                "trailing_crossing_gap_pct_points": (
                    policy_mark_pct - prior_observed_policy_pct
                    if trailing_crossed else None
                ),
                "hard_loss_cap_breached": policy_mark_pct <= -hard_cap_pct,
                "protective_diagnostics": protective_diagnostics,
                "trailing_diagnostics": trailing_diagnostics,
            })
            if policy_mark_pct <= -hard_cap_pct:
                reason = ("hard_loss_cap_v6_launch_creator_aware" if launch_creator_flow_policy
                          else "hard_loss_cap_v5_fee_independent" if fee_independent_policy else "hard_loss_cap")
            elif policy_mark_pct <= protective_boundary:
                reason = ("adaptive_protective_stop_v6_launch_creator_aware" if launch_creator_flow_policy
                          else "adaptive_protective_stop_v5_fee_independent" if fee_independent_policy
                          else "adaptive_protective_stop_v4_precise_depth"
                          if policy == "adaptive_combined_v4_precise_depth" else "adaptive_protective_stop_v3")
            elif trailing_diagnostics.get("active") and policy_mark_pct <= trailing_boundary:
                reason = ("adaptive_trailing_stop_v6_launch_creator_aware" if launch_creator_flow_policy
                          else "adaptive_trailing_stop_v5_fee_independent" if fee_independent_policy
                          else "adaptive_trailing_stop_v4_precise_depth"
                          if policy == "adaptive_combined_v4_precise_depth" else "adaptive_trailing_stop_v3")
            elif policy_mark_pct > 0 and flow_net <= 0 and flow_sells >= 2:
                reason = ("positive_flow_exhaustion_v6_launch_creator_aware" if launch_creator_flow_policy
                          else "positive_flow_exhaustion_v5_fee_independent" if fee_independent_policy
                          else "positive_flow_exhaustion_v4_precise_depth"
                          if policy == "adaptive_combined_v4_precise_depth" else "positive_flow_exhaustion_v3")
            elif flow_net <= 0 and flow_sells >= 2:
                reason = ("entry_flow_thesis_invalidated_v6_launch_creator_aware" if launch_creator_flow_policy
                          else "entry_flow_thesis_invalidated_v5_fee_independent" if fee_independent_policy
                          else "entry_flow_thesis_invalidated_v4_precise_depth"
                          if policy == "adaptive_combined_v4_precise_depth" else "entry_flow_thesis_invalidated_v3")
        elif policy == "flow_exhaustion":
            if net_pct > 0 and flow_net <= 0 and flow_sells >= 2:
                reason = "positive_flow_exhaustion"
        elif policy == "trailing_with_cap":
            if net_pct <= -hard_cap_pct:
                reason = "hard_loss_cap"
            elif peak >= 4.0 and net_pct <= max(1.0, peak * 0.65):
                reason = "peak_giveback"
        elif policy == "flow_with_cap":
            if net_pct <= -hard_cap_pct:
                reason = "hard_loss_cap"
            elif net_pct > 0 and flow_net <= 0 and flow_sells >= 2:
                reason = "positive_flow_exhaustion"
        elif policy == "combined_legacy":
            if net_pct <= -hard_cap_pct:
                reason = "hard_loss_cap"
            elif peak >= 4.0 and net_pct <= max(1.0, peak * 0.65):
                reason = "peak_giveback"
            elif net_pct > 0 and flow_net <= 0 and flow_sells >= 2:
                reason = "positive_flow_exhaustion"
        elif policy == "combined":
            boundary = -max(2.0, hard_cap_pct - 1.5 * volatility)
            if net_pct <= -hard_cap_pct:
                reason = "hard_loss_cap"
            elif net_pct <= boundary:
                reason = "volatility_scaled_stop"
            elif peak >= 4.0 and net_pct <= max(1.0, peak * 0.65):
                reason = "peak_giveback"
            elif net_pct > 0 and flow_net <= 0 and flow_sells >= 2:
                reason = "positive_flow_exhaustion"
            elif flow_net <= 0 and flow_sells >= 2:
                reason = "entry_flow_thesis_invalidated"
        if reason:
            trigger = {"trigger_index": idx, "trigger_slot": slot,
                       "trigger_ms": event_ms, "trigger_net_pct": net_pct,
                       "trigger_risk_pct": policy_mark_pct,
                       "fixed_network_fee_share_pct": fee_share_pct,
                       "previous_observed_slot": prior_observed_slot,
                       "previous_observed_ms": prior_observed_ms,
                       "previous_observed_net_pct": prior_observed_net_pct,
                       "gap_from_previous_observed_net_pct_points": (
                           net_pct - prior_observed_net_pct
                           if prior_observed_net_pct is not None else None),
                       "reason": reason,
                       "hard_loss_cap_breached": policy_mark_pct <= -hard_cap_pct,
                       "trailing_boundary_breached": (
                           trailing_diagnostics.get("active", False)
                           and policy_mark_pct <= trailing_boundary
                           if policy in ("adaptive_trailing_stop", "adaptive_trailing_stop_v2", "adaptive_combined_v3", "adaptive_combined_v4_precise_depth", "adaptive_combined_v5_fee_independent", "adaptive_combined_v6_launch_creator_aware")
                           else False
                       ),
                       "previous_trailing_boundary_pct": (
                           prior_trailing_boundary if policy in ("adaptive_trailing_stop", "adaptive_trailing_stop_v2", "adaptive_combined_v3", "adaptive_combined_v4_precise_depth", "adaptive_combined_v5_fee_independent", "adaptive_combined_v6_launch_creator_aware") else None),
                       "trailing_boundary_pct": trailing_boundary if policy in ("adaptive_trailing_stop", "adaptive_trailing_stop_v2", "adaptive_combined_v3", "adaptive_combined_v4_precise_depth", "adaptive_combined_v5_fee_independent", "adaptive_combined_v6_launch_creator_aware") else None,
                       "trailing_diagnostics": trailing_diagnostics if policy in ("adaptive_trailing_stop", "adaptive_trailing_stop_v2", "adaptive_combined_v3", "adaptive_combined_v4_precise_depth", "adaptive_combined_v5_fee_independent", "adaptive_combined_v6_launch_creator_aware") else None,
                       "protective_boundary_breached": (
                           policy_mark_pct <= protective_boundary if policy in ("adaptive_combined_v3", "adaptive_combined_v4_precise_depth", "adaptive_combined_v5_fee_independent", "adaptive_combined_v6_launch_creator_aware") else False),
                       "previous_protective_boundary_pct": (
                           prior_protective_boundary if policy in ("adaptive_combined_v3", "adaptive_combined_v4_precise_depth", "adaptive_combined_v5_fee_independent", "adaptive_combined_v6_launch_creator_aware") else None),
                       "protective_boundary_pct": (
                           protective_boundary if policy in ("adaptive_combined_v3", "adaptive_combined_v4_precise_depth", "adaptive_combined_v5_fee_independent", "adaptive_combined_v6_launch_creator_aware") else None),
                       "protective_diagnostics": (
                           protective_diagnostics if policy in ("adaptive_combined_v3", "adaptive_combined_v4_precise_depth", "adaptive_combined_v5_fee_independent", "adaptive_combined_v6_launch_creator_aware") else None)}
            break
        previous_observed_slot = slot
        previous_observed_ms = event_ms
        previous_observed_net_pct = net_pct
        previous_observed_policy_pct = policy_mark_pct

    if trigger is None:
        reason = "no_executable_post_entry_state" if observations == 0 else "no_exit_trigger_observed"
        return {"status": "unresolved", "reason": reason,
                "observed_later_states": observations,
                "missing_fee_states_skipped": skipped_missing_fee,
                "peak_net_pct": peak,
                "final_trailing_boundary_pct": trailing_boundary if policy in ("adaptive_trailing_stop", "adaptive_trailing_stop_v2", "adaptive_combined_v3", "adaptive_combined_v4_precise_depth", "adaptive_combined_v5_fee_independent", "adaptive_combined_v6_launch_creator_aware") else None,
                "final_protective_boundary_pct": protective_boundary if policy in ("adaptive_combined_v3", "adaptive_combined_v4_precise_depth", "adaptive_combined_v5_fee_independent", "adaptive_combined_v6_launch_creator_aware") else None,
                "last_observed_slot": last_observed_slot,
                "last_observed_ms": last_observed_ms,
                "last_mark_net_pct": last_mark_net_pct,
                "mark_history": mark_history,
                "adaptive_state_history": adaptive_state_history}

    # Trigger event is not the fill. Execute at the next eligible successor,
    # optionally skipping additional eligible states to model exit latency.
    # The delay counts executable states, not raw notifications.
    eligible_successors_skipped = 0
    for idx in range(trigger["trigger_index"] + 1, len(chain)):
        if idx not in executable_event_indices:
            continue
        event = chain[idx]
        try:
            slot = int(event["slot"])
            event_ms = int(event["elapsed_ms"]) if event.get("elapsed_ms") is not None else None
        except (KeyError, TypeError, ValueError):
            continue
        # Use the next state in the unique exact-reserve chain. A same-slot
        # successor is ordered by reserve continuity, not by receipt timestamp.
        if slot < trigger["trigger_slot"]:
            continue
        if horizon and event_ms is not None and event_ms >= horizon:
            continue
        fee = fixed_fee if fee_mode == "fixed" else event_fee_bps(event, None)
        if fee is None:
            skipped_missing_fee += 1
            continue
        exit_transaction_fee = None
        if network_fee_mode == "event_fee_proxy":
            transaction_fee = FEE_ESTIMATOR.fee_for_event(event, position["fee_records"])
            if transaction_fee["fee_lamports"] is None:
                skipped_missing_fee += 1
                continue
            exit_transaction_fee = transaction_fee["fee_lamports"]
        elif network_fee_mode in ("prior_slot_p50", "prior_slot_p90"):
            transaction_fee = hypothetical_network_fee_observation(
                event, position["fee_records"], network_fee_mode, position.get("fee_cache"))
            if transaction_fee["fee_lamports"] is None:
                skipped_missing_fee += 1
                continue
            exit_transaction_fee = transaction_fee["fee_lamports"]
        try:
            x, y = map(int, event["post_state"])
        except (KeyError, TypeError, ValueError):
            continue
        proceeds = BASE.sell_lamports(tokens, x, y, fee, slippage_bps)
        if proceeds is None:
            continue
        net_pct = (FEE_ESTIMATOR.round_trip_net_pct(proceeds, stake, entry_network_fee, exit_transaction_fee)
                   if network_fee_mode in ("event_fee_proxy", "prior_slot_p50", "prior_slot_p90") else ((proceeds - 2 * network_fee) / stake - 1) * 100)
        if eligible_successors_skipped < exit_delay_states:
            eligible_successors_skipped += 1
            last_observed_slot, last_observed_ms, last_mark_net_pct = slot, event_ms, net_pct
            mark_history.append({"slot": slot, "net_pct": net_pct, "kind": "latency_wait_mark"})
            continue
        last_observed_slot, last_observed_ms, last_mark_net_pct = slot, event_ms, net_pct
        mark_history.append({"slot": slot, "net_pct": net_pct, "kind": "exit_fill"})
        return {
            "status": "resolved", "reason": trigger["reason"],
            "trigger": trigger, "exit_delay_states": exit_delay_states,
            "eligible_successors_skipped": eligible_successors_skipped,
            "exit_slot": slot, "exit_ms": event_ms,
            "exit_net_pct": net_pct, "exit_fee_bps": fee,
            "entry_transaction_fee_lamports": entry_network_fee if network_fee_mode in ("event_fee_proxy", "prior_slot_p50", "prior_slot_p90") else None,
            "exit_transaction_fee_lamports": exit_transaction_fee, "network_fee_mode": network_fee_mode,
            "peak_net_pct": peak,
            "final_trailing_boundary_pct": trailing_boundary if policy in ("adaptive_trailing_stop", "adaptive_trailing_stop_v2", "adaptive_combined_v3", "adaptive_combined_v4_precise_depth", "adaptive_combined_v5_fee_independent", "adaptive_combined_v6_launch_creator_aware") else None,
            "final_protective_boundary_pct": protective_boundary if policy in ("adaptive_combined_v3", "adaptive_combined_v4_precise_depth", "adaptive_combined_v5_fee_independent", "adaptive_combined_v6_launch_creator_aware") else None,
            "observed_later_states": observations,
            "missing_fee_states_skipped": skipped_missing_fee,
            "trigger_to_fill_gap_pct_points": net_pct - trigger["trigger_net_pct"],
            "last_observed_slot": last_observed_slot,
            "last_observed_ms": last_observed_ms,
            "last_mark_net_pct": last_mark_net_pct,
            "mark_history": mark_history,
            "adaptive_state_history": adaptive_state_history,
        }
    return {"status": "unresolved", "reason": "trigger_without_later_executable_state",
            "trigger": trigger, "exit_delay_states": exit_delay_states,
            "eligible_successors_skipped": eligible_successors_skipped,
            "peak_net_pct": peak,
            "observed_later_states": observations,
            "missing_fee_states_skipped": skipped_missing_fee,
            "last_observed_slot": last_observed_slot,
            "last_observed_ms": last_observed_ms,
            "last_mark_net_pct": last_mark_net_pct,
            "mark_history": mark_history}

def portfolio_exposure_summary(entries, results, sol_usd, session_end_slot):
    """Conservative slot-bucket exposure and last-mark equity diagnostic."""
    events = {}
    resolved = []
    for index, (entry, result) in enumerate(zip(entries, results)):
        if result.get("status") == "abstained":
            continue
        stake_lamports = result.get("actual_stake_lamports", entry["stake"])
        stake_usd = stake_lamports / BASE.LAMPORTS * sol_usd
        entry_slot = entry["entry"]["_slot"]
        reserved_stress_loss_usd = float(result.get(
            "reserved_stress_loss_usd", entry.get("planned_stress_loss_usd") or 0.0))
        events.setdefault(entry_slot, {"entries": [], "marks": [], "exits": []})["entries"].append(
            (index, stake_usd, reserved_stress_loss_usd))
        for mark in result.get("mark_history", []):
            slot = int(mark["slot"])
            events.setdefault(slot, {"entries": [], "marks": [], "exits": []})["marks"].append(
                (index, mark["net_pct"], mark["kind"]))
        if result["status"] == "resolved":
            exit_slot = result["exit_slot"]
            pnl = stake_usd * result["exit_net_pct"] / 100
            events.setdefault(exit_slot, {"entries": [], "marks": [], "exits": []})["exits"].append(
                (index, stake_usd, pnl))
            resolved.append((exit_slot, pnl))

    open_positions = {}
    realized_pnl = 0.0
    peak_open_stake = 0.0
    peak_open_positions = 0
    max_mark_to_market_drawdown = 0.0
    high_water = 0.0
    curve_points = 0

    for slot in sorted(events):
        bucket = events[slot]
        # Conservative same-slot ordering: commit new stakes, apply all available
        # marks, then process exits. Cross-mint order within a slot is not guessed.
        for index, stake_usd, reserved_stress_loss_usd in bucket["entries"]:
            open_positions[index] = {
                "stake_usd": stake_usd,
                "reserved_stress_loss_usd": reserved_stress_loss_usd,
                "mark_pnl_usd": None, "last_mark_slot": None,
                "post_entry_mark_count": 0,
            }
        for index, net_pct, kind in bucket["marks"]:
            position = open_positions.get(index)
            if position is None:
                continue
            position["mark_pnl_usd"] = position["stake_usd"] * net_pct / 100
            position["last_mark_slot"] = slot
            if kind == "post_entry_mark":
                position["post_entry_mark_count"] += 1
        # Record peak exposure before same-slot exits are released.
        open_stake = sum(p["stake_usd"] for p in open_positions.values())
        peak_open_stake = max(peak_open_stake, open_stake)
        peak_open_positions = max(peak_open_positions, len(open_positions))
        for index, stake_usd, pnl in bucket["exits"]:
            realized_pnl += pnl
            open_positions.pop(index, None)

        unrealized = sum(p["mark_pnl_usd"] or 0.0 for p in open_positions.values())
        known_pnl = realized_pnl + unrealized
        high_water = max(high_water, known_pnl)
        max_mark_to_market_drawdown = max(max_mark_to_market_drawdown, high_water - known_pnl)
        curve_points += 1

    terminal_unresolved_stake = sum(p["stake_usd"] for p in open_positions.values())
    terminal_reserved_stress_loss = sum(
        p.get("reserved_stress_loss_usd", 0.0) for p in open_positions.values())
    realized_loss_usd = sum(max(0.0, -pnl) for _, pnl in resolved)
    terminal_unpriced_stake = sum(p["stake_usd"] for p in open_positions.values()
                                  if p["post_entry_mark_count"] == 0)
    terminal_unresolved_mark_pnl = sum(
        (p["mark_pnl_usd"] or 0.0) for p in open_positions.values()
        if p["post_entry_mark_count"] > 0)
    terminal_entry_only_mark_pnl = sum(
        (p["mark_pnl_usd"] or 0.0) for p in open_positions.values()
        if p["post_entry_mark_count"] == 0)
    mark_ages = [max(0, session_end_slot - p["last_mark_slot"])
                 for p in open_positions.values() if p["last_mark_slot"] is not None]
    realized_by_slot = {}
    for slot, pnl in resolved:
        realized_by_slot[slot] = realized_by_slot.get(slot, 0.0) + pnl
    cumulative = 0.0
    realized_high_water = 0.0
    realized_only_drawdown = 0.0
    for slot in sorted(realized_by_slot):
        cumulative += realized_by_slot[slot]
        realized_high_water = max(realized_high_water, cumulative)
        realized_only_drawdown = max(realized_only_drawdown, realized_high_water - cumulative)

    return {
        "peak_concurrent_positions": peak_open_positions,
        "peak_committed_stake_usd": peak_open_stake,
        "terminal_unresolved_positions": len(open_positions),
        "terminal_unresolved_stake_usd": terminal_unresolved_stake,
        "terminal_reserved_stress_loss_usd": terminal_reserved_stress_loss,
        "realized_loss_usd": realized_loss_usd,
        "realized_loss_plus_terminal_reserved_risk_usd": realized_loss_usd + terminal_reserved_stress_loss,
        "unpriced_unresolved_stake_usd": terminal_unpriced_stake,
        "unresolved_last_post_entry_mark_pnl_estimate_usd": terminal_unresolved_mark_pnl,
        "entry_only_stale_mark_pnl_estimate_usd": terminal_entry_only_mark_pnl,
        "realized_net_pnl_usd": realized_pnl,
        "terminal_realized_plus_post_entry_mark_pnl_estimate_usd": realized_pnl + terminal_unresolved_mark_pnl,
        "terminal_realized_plus_all_available_marks_estimate_usd": realized_pnl + terminal_unresolved_mark_pnl + terminal_entry_only_mark_pnl,
        "max_mark_to_market_drawdown_estimate_usd": max_mark_to_market_drawdown,
        "realized_only_pnl_drawdown_usd": realized_only_drawdown,
        "unresolved_mark_age_median_slots": statistics.median(mark_ages) if mark_ages else None,
        "unresolved_mark_age_max_slots": max(mark_ages) if mark_ages else None,
        "mark_curve_slot_points": curve_points,
        "drawdown_warning": "mark-to-market curve carries each position's last observed quote; stale marks and unpriced positions make this an estimate, not an executable account equity curve",
        "same_slot_convention": "entries are added, marks updated, then exits processed; cross-mint transaction order within a slot is not guessed",
    }

def summarize(results):
    resolved = [r for r in results if r["status"] == "resolved"]
    unresolved = [r for r in results if r["status"] not in ("resolved", "abstained")]
    abstained = [r for r in results if r["status"] == "abstained"]
    values = [r["exit_net_pct"] for r in resolved]
    unresolved_reasons = {}
    for row in unresolved:
        key = row["reason"]
        unresolved_reasons[key] = unresolved_reasons.get(key, 0) + 1
    sorted_values = sorted(values)
    p10 = sorted_values[max(0, math.ceil(0.10 * len(values)) - 1)] if values else None
    return {
        "entries": len(results), "resolved": len(resolved),
        "unresolved": len(unresolved), "abstained": len(abstained),
        "abstention_reasons": {k: sum(r.get("reason") == k for r in abstained)
                               for k in sorted({r.get("reason") for r in abstained})},
        "resolved_pct": 100 * len(resolved) / len(results) if results else 0,
        "unresolved_pct": 100 * len(unresolved) / len(results) if results else 0,
        "abstained_pct": 100 * len(abstained) / len(results) if results else 0,
        "resolved_of_attempted_pct": 100 * len(resolved) / (len(resolved) + len(unresolved))
                                     if (len(resolved) + len(unresolved)) else 0,
        "unresolved_reasons": unresolved_reasons,
        "resolved_mean_net_pct": statistics.mean(values) if values else None,
        "resolved_median_net_pct": statistics.median(values) if values else None,
        "resolved_p10_net_pct": p10,
        "worst_resolved_net_pct": min(values) if values else None,
        "exit_reasons": {k: sum(r.get("reason") == k for r in resolved)
                         for k in sorted({r.get("reason") for r in resolved})},
        "mean_trigger_to_fill_gap_pct_points": statistics.mean(
            [r["trigger_to_fill_gap_pct_points"] for r in resolved]) if resolved else None,
    }

def run(args):
    args.network_fee_mode = normalize_network_fee_mode(args.network_fee_mode)
    entries, coverage = build_entries(
        args.trade_events, args.reserve_chains, args.stake_usd, args.sol_usd,
        args.fee_bps, args.slippage_bps, args.screen_mode, args.fee_mode,
        args.sizing_mode, args.max_exit_impact_bps, args.account_equity_usd,
        args.risk_budget_pct, args.stress_loss_pct, args.max_open_positions,
        args.network_fee_lamports, args.max_fixed_fee_share_pct, args.network_fee_mode,
        args.launches, args.entry_min_ms, args.entry_max_ms)
    coverage["post_entry_chain_states"] = {
        "min": min((e["post_entry_chain_states"] for e in entries), default=0),
        "median": statistics.median([e["post_entry_chain_states"] for e in entries]) if entries else 0,
        "max": max((e["post_entry_chain_states"] for e in entries), default=0),
        "zero_state_entries": sum(e["post_entry_chain_states"] == 0 for e in entries),
        "one_or_two_state_entries": sum(e["post_entry_chain_states"] in (1, 2) for e in entries),
        "three_or_more_state_entries": sum(e["post_entry_chain_states"] >= 3 for e in entries),
        "zero_later_slot_entries": sum(e["post_entry_later_slot_states"] == 0 for e in entries),
        "zero_fee_state_entries": sum(e["post_entry_fee_states"] == 0 for e in entries),
    }
    output = {
        "metadata": {
            "research_only": True, "fee_mode": args.fee_mode,
            "network_fee_mode": args.network_fee_mode,
            "network_fee_mode_semantics": (
                "historical participant transaction fee proxy; never an exact hypothetical strategy-order fee"
                if args.network_fee_mode == "event_fee_proxy" else
                "strictly prior-slot market-participant fee environment proxy; not a strategy-order quote"
                if args.network_fee_mode in ("prior_slot_p50", "prior_slot_p90") else
                "fixed research comparison assumption; not a live fee quote"
            ),
            "slippage_bps_each_side": args.slippage_bps,
            "hard_loss_cap_pct": args.hard_loss_cap_pct,
            "screen_mode": args.screen_mode, "exit_horizon_ms": args.exit_horizon_ms,
            "entry_window_ms": {
                "min_exclusive": args.entry_min_ms,
                "max_exclusive": args.entry_max_ms,
            },
            "launches_file": str(args.launches),
            "creator_identity_source": "launches.jsonl.creator_arg_or_legacy_creator",
            "sizing_mode": args.sizing_mode,
            "max_stake_usd": args.stake_usd,
            "max_exit_impact_bps": args.max_exit_impact_bps if args.sizing_mode in ("depth_cap", "risk_budget", "session_risk_budget") else None,
            "account_equity_usd": args.account_equity_usd if args.sizing_mode in ("risk_budget", "session_risk_budget") else None,
            "portfolio_risk_budget_pct": args.risk_budget_pct if args.sizing_mode in ("risk_budget", "session_risk_budget") else None,
            "max_open_positions": args.max_open_positions if args.sizing_mode in ("risk_budget", "session_risk_budget") else None,
            "stress_loss_pct": args.stress_loss_pct if args.sizing_mode in ("risk_budget", "session_risk_budget") else None,
            "max_fixed_fee_share_pct": args.max_fixed_fee_share_pct,
            "network_fee_lamports": args.network_fee_lamports,
            "risk_budget_scope": ("concurrent_open_stress_budget" if args.sizing_mode == "risk_budget"
                                  else "cumulative_session_loss_plus_open_reserve" if args.sizing_mode == "session_risk_budget"
                                  else None),
            "execution": "trigger on one event; fill at next eligible successor in the unique exact-reserve chain; same-slot order is inferred only from a linear reserve path",
            "entry_rule": (
                "first external buy after max first-2s slot + 2 slots, with "
                f"{args.entry_min_ms} < elapsed_ms < {args.entry_max_ms}"
            ),
            "volatility_rule": "stop = -max(2%, hard cap - 1.5 x population SD of recent net-mark changes)",
            "flow_rule": "last five external chain events have non-positive net SOL flow and at least two external sells",
            "trailing_rule": "adaptive_trailing_stop activates after +2% peak with 40% base giveback; adaptive_trailing_stop_v2 and adaptive_combined_v3 activate adaptive trailing after +4% peak with 35% base giveback; v3 uses integer-rounded reserve impact; adaptive_combined_v4_precise_depth uses the same v3 rules but unrounded reserve impact ratios; both ratchet a volatility/depth/flow protective stop from entry; all boundaries only tighten; hard loss cap is never widened",
            "limitations": [
                "constant-product reserve quote approximation, not official SDK quote",
                (
                    "fixed network fee; no priority fee, ATA/rent or all instruction-specific costs"
                    if args.network_fee_mode == "fixed" else
                    "exact historical market-participant transaction fee used only as an event fee proxy; not the hypothetical bot order fee"
                    if args.network_fee_mode == "event_fee_proxy" else
                    f"strictly prior-slot p{50 if args.network_fee_mode == 'prior_slot_p50' else 90} fee estimate for hypothetical transactions; ATA/rent and other instruction-specific costs may remain absent"
                ),
                "receipt-time and missing transaction-index limitations remain",
                "declared launch creator identity is sourced from launches.jsonl; missing identities fail closed",
                "unresolved paths are not marked flat or counted as wins/losses",
                "resolved-only summaries are selection-biased when unresolved coverage is material",
                "volatility stop and adaptive trailing stop are uncalibrated research prototypes, not approved risk rules",
                "adaptive trailing boundary uses a fixed research formula; it is not optimized and remains subject to chain gaps and next-state exit slippage",
            ],
        },
        "coverage": coverage, "policies": {},
    }
    session_end_slot = coverage["session_end_slot_from_all_linear_chains"]
    for policy in POLICIES:
        results = [None] * len(entries)
        if args.sizing_mode == "risk_budget":
            active = []
            by_slot = {}
            for entry_index, entry in enumerate(entries):
                by_slot.setdefault(entry["entry"]["_slot"], []).append(entry_index)
            for entry_slot in sorted(by_slot):
                batch = by_slot[entry_slot]
                active, slot_available = reserve_portfolio_batch(
                    active, entry_slot, len(batch), args.max_open_positions)
                if not slot_available:
                    for entry_index in batch:
                        results[entry_index] = {
                            "status": "abstained",
                            "reason": "portfolio_concurrent_position_cap",
                            "observed_later_states": 0,
                        }
                    continue
                for entry_index in batch:
                    entry = entries[entry_index]
                    position = dict(entry)
                    position["exit_horizon_ms"] = args.exit_horizon_ms
                    result = execute_policy(
                        position, policy, args.network_fee_lamports, args.fee_bps,
                        args.slippage_bps, args.fee_mode, args.hard_loss_cap_pct,
                        args.exit_delay_states, args.network_fee_mode)
                    result["actual_stake_lamports"] = entry["stake"]
                    result["reserved_stress_loss_usd"] = entry.get("planned_stress_loss_usd") or 0.0
                    results[entry_index] = result
                    active.append({
                        "exit_slot": result.get("exit_slot") if result.get("status") == "resolved" else None
                    })
        elif args.sizing_mode == "session_risk_budget":
            active = []
            realized_loss_used_usd = 0.0
            total_session_budget_usd = args.account_equity_usd * args.risk_budget_pct / 100.0
            by_slot = {}
            for entry_index, entry in enumerate(entries):
                by_slot.setdefault(entry["entry"]["_slot"], []).append(entry_index)
            for entry_slot in sorted(by_slot):
                batch = by_slot[entry_slot]
                active, realized_loss_used_usd = release_session_risk(
                    active, entry_slot, realized_loss_used_usd)
                active, slot_available = reserve_portfolio_batch(
                    active, entry_slot, len(batch), args.max_open_positions)
                if not slot_available:
                    for entry_index in batch:
                        results[entry_index] = {
                            "status": "abstained",
                            "reason": "portfolio_concurrent_position_cap",
                            "observed_later_states": 0,
                        }
                    continue
                available_risk_usd = available_session_risk_usd(
                    total_session_budget_usd, realized_loss_used_usd, active)
                per_slot_risk_usd = available_risk_usd / args.max_open_positions
                sized_batch = []
                sizing_failed = False
                for entry_index in batch:
                    entry = entries[entry_index]
                    if args.network_fee_mode in ("event_fee_proxy", "prior_slot_p50", "prior_slot_p90") and args.max_fixed_fee_share_pct is not None:
                        fee_floor = int(math.ceil(
                            (entry["entry_transaction_fee_lamports"]
                             + entry["expected_exit_transaction_fee_lamports"]) * 100.0
                            / args.max_fixed_fee_share_pct))
                    else:
                        fee_floor = fixed_fee_floor_lamports(
                            args.network_fee_lamports, args.max_fixed_fee_share_pct)
                    max_stake = entry.get("max_stake_lamports", entry["stake"])
                    target_stake = stake_for_risk_allocation(
                        max_stake, args.sol_usd, per_slot_risk_usd, args.stress_loss_pct)
                    sized = depth_capped_entry(
                        target_stake, *entry["entry"]["_post"], entry["entry_fee_bps"],
                        args.slippage_bps, args.max_exit_impact_bps)
                    if sized is None:
                        sizing_failed = True
                        break
                    if sized[0] < fee_floor:
                        results[entry_index] = {
                            "status": "abstained",
                            "reason": "fixed_fee_share_limit",
                            "stake_lamports": sized[0],
                            "round_trip_fixed_fee_share_pct": (
                                2 * args.network_fee_lamports / sized[0] * 100
                                if sized[0] > 0 else None),
                            "observed_later_states": 0,
                        }
                        continue
                    sized_batch.append((entry_index, sized))
                if sizing_failed:
                    for entry_index in batch:
                        results[entry_index] = {
                            "status": "abstained",
                            "reason": "session_loss_budget_or_depth_cap",
                            "observed_later_states": 0,
                            "session_realized_loss_used_usd_at_entry": realized_loss_used_usd,
                            "session_available_risk_usd_at_entry": available_risk_usd,
                        }
                    continue
                if not sized_batch:
                    continue
                batch_reserved = sum(
                    (sized[0] / BASE.LAMPORTS * args.sol_usd) * args.stress_loss_pct / 100.0
                    for _, sized in sized_batch)
                for entry_index, sized in sized_batch:
                    entry = entries[entry_index]
                    actual_stake, tokens, impact = sized
                    position = dict(entry)
                    position["stake"] = actual_stake
                    position["tokens"] = tokens
                    position["entry_exit_impact_bps"] = impact
                    position["exit_horizon_ms"] = args.exit_horizon_ms
                    result = execute_policy(
                        position, policy, args.network_fee_lamports, args.fee_bps,
                        args.slippage_bps, args.fee_mode, args.hard_loss_cap_pct,
                        args.exit_delay_states, args.network_fee_mode)
                    stake_usd = actual_stake / BASE.LAMPORTS * args.sol_usd
                    reserved_risk_usd = stake_usd * args.stress_loss_pct / 100.0
                    result.update({
                        "actual_stake_lamports": actual_stake,
                        "reserved_stress_loss_usd": reserved_risk_usd,
                        "session_realized_loss_used_usd_at_entry": realized_loss_used_usd,
                        "session_available_risk_usd_at_entry": available_risk_usd,
                        "session_reserved_risk_usd_for_batch": batch_reserved,
                        "session_budget_remaining_after_batch_usd": max(
                            0.0, available_risk_usd - batch_reserved),
                    })
                    results[entry_index] = result
                    active.append({
                        "exit_slot": result.get("exit_slot") if result.get("status") == "resolved" else None,
                        "reserved_risk_usd": reserved_risk_usd,
                        "stake_usd": stake_usd,
                        "exit_net_pct": result.get("exit_net_pct", 0.0),
                    })
        else:
            for entry_index, entry in enumerate(entries):
                position = dict(entry)
                position["exit_horizon_ms"] = args.exit_horizon_ms
                result = execute_policy(
                    position, policy, args.network_fee_lamports, args.fee_bps,
                    args.slippage_bps, args.fee_mode, args.hard_loss_cap_pct,
                    args.exit_delay_states, args.network_fee_mode)
                result["actual_stake_lamports"] = entry["stake"]
                results[entry_index] = result
        policy_summary = summarize(results)
        policy_summary["fixed_fee_share_rejected"] = sum(
            result.get("reason") == "fixed_fee_share_limit" for result in results)
        output["policies"][policy] = {
            "summary": policy_summary,
            "portfolio_exposure": portfolio_exposure_summary(entries, results, args.sol_usd, session_end_slot),
            "trades": [{"mint": entry["mint"], "chain_id": entry["chain_id"],
                        "entry_slot": entry["entry"]["_slot"],
                        "entry_ms": entry["entry"]["_ms"],
                        "entry_source_line": entry["entry"]["_line"],
                        "entry_candidate_source_line": entry.get("entry_candidate_source_line"),
                        "entry_wallet": entry["entry"].get("_wallet"),
                        "entry_fee_bps": entry["entry_fee_bps"],
                        "stake_lamports": result.get("actual_stake_lamports", entry["stake"]),
                        "portfolio_risk_budget_usd": entry.get("portfolio_risk_budget_usd"),
                        "max_open_positions": entry.get("max_open_positions"),
                        "exit_delay_states": result.get("exit_delay_states", args.exit_delay_states),
                        "stress_loss_pct": entry.get("stress_loss_pct"),
                        "planned_stress_loss_usd": result.get(
                            "reserved_stress_loss_usd", entry.get("planned_stress_loss_usd")),
                        "entry_exit_impact_bps": entry["entry_exit_impact_bps"],
                        "post_entry_chain_states": entry["post_entry_chain_states"],
                        "post_entry_later_slot_states": entry["post_entry_later_slot_states"],
                        "post_entry_fee_states": entry["post_entry_fee_states"],
                        **{k: v for k, v in result.items() if k != "mark_history"}}
                       for entry, result in zip(entries, results)],
        }
    return output

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--trade-events", required=True)
    parser.add_argument("--reserve-chains", required=True)
    parser.add_argument("--launches", required=True,
                        help="launches.jsonl with immutable creator_arg identities")
    parser.add_argument("--output", required=True)
    parser.add_argument("--stake-usd", type=float, default=1.0,
                        help="Fixed stake, or maximum stake when --sizing-mode depth_cap")
    parser.add_argument("--sizing-mode", choices=("fixed", "depth_cap", "risk_budget", "session_risk_budget"), default="fixed")
    parser.add_argument("--account-equity-usd", type=float, default=1000.0)
    parser.add_argument("--risk-budget-pct", type=float, default=0.25,
                        help="Concurrent open-risk budget for risk_budget; cumulative session-loss budget for session_risk_budget")
    parser.add_argument("--stress-loss-pct", type=float, default=100.0,
                        help="Assumed stress loss fraction; 100 means entire stake may be lost")
    parser.add_argument("--max-open-positions", type=int, default=3,
                        help="Portfolio-wide cap; unresolved positions retain their slot")
    parser.add_argument("--max-exit-impact-bps", type=int, default=20,
                        help="Maximum immediate curve liquidation impact for depth_cap sizing")
    parser.add_argument("--sol-usd", type=float, default=58.0)
    parser.add_argument("--network-fee-lamports", type=int, default=65000)
    parser.add_argument("--network-fee-mode", choices=("fixed", "transaction", "event_fee_proxy", "prior_slot_p50", "prior_slot_p90"), default="fixed", help="Fixed comparison fee; event_fee_proxy (legacy alias: transaction) uses exact historical participant fees only as proxies; prior-slot p50/p90 are market-fee environment proxies")
    parser.add_argument("--max-fixed-fee-share-pct", type=float, default=None,
                        help="Abstain when round-trip fixed network fees exceed this percent of stake")
    parser.add_argument("--fee-bps", type=int, default=95)
    parser.add_argument("--fee-mode", choices=("fixed", "event"), default="event")
    parser.add_argument("--slippage-bps", type=int, default=100)
    parser.add_argument("--screen-mode", choices=("frozen", "all"), default="frozen")
    parser.add_argument("--entry-min-ms", type=int, default=2000,
                        help="Exclusive lower launch-age bound for entry candidates; default preserves the original 2s screen")
    parser.add_argument("--entry-max-ms", type=int, default=10000,
                        help="Exclusive upper launch-age bound for entry candidates; default preserves the original 10s limit")
    parser.add_argument("--exit-horizon-ms", type=int, default=0,
                        help="0 uses all available post-entry chain events")
    parser.add_argument("--hard-loss-cap-pct", type=float, default=8.0)
    parser.add_argument("--exit-delay-states", type=int, default=0,
                        help="Additional eligible successor states to wait after a stop trigger before selling")
    args = parser.parse_args()
    if args.entry_min_ms < 0 or args.entry_max_ms <= args.entry_min_ms:
        parser.error("entry window must satisfy 0 <= entry-min-ms < entry-max-ms")
    if args.exit_horizon_ms < 0 or args.hard_loss_cap_pct <= 0:
        parser.error("exit horizon must be >= 0 and hard loss cap > 0")
    if args.max_exit_impact_bps <= 0:
        parser.error("max exit impact bps must be > 0")
    if args.max_fixed_fee_share_pct is not None and args.max_fixed_fee_share_pct <= 0:
        parser.error("max fixed fee share percent must be > 0")
    if args.account_equity_usd <= 0 or not 0 < args.risk_budget_pct <= 100:
        parser.error("account equity must be positive and risk budget percent in (0,100]")
    if not 0 < args.stress_loss_pct <= 100:
        parser.error("stress loss percent must be in (0,100]")
    if args.max_open_positions < 1:
        parser.error("max open positions must be >= 1")
    if args.exit_delay_states < 0:
        parser.error("exit delay states must be >= 0")
    result = run(args)
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"coverage": result["coverage"],
                      "policies": {k: v["summary"] for k, v in result["policies"].items()}},
                     indent=2))

if __name__ == "__main__":
    main()
