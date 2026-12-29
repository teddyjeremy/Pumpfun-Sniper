"""Map paired archive evidence without fabricating policy inputs.

Receipt timestamps are local confirmed-notification observation times, not
block execution times. Reserve-normalized flow is a diagnostic, not a proven
profitable signal. Missing values remain unknown.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

SCHEMA_VERSION = "pumpfun-integrated-archive-evidence-map-v2"
LAMPORTS_PER_SOL = Decimal("1000000000")
MARKET_FIELDS = (
    "market_cap_usd", "volume_since_launch_usd", "volume_last_30s_usd",
    "normalized_external_net_sol_flow", "normalized_recent_5_net_flow",
    "price_change_30s", "realized_volatility_30s", "quote_reserve_raw",
    "token_reserve_raw", "external_net_sol_flow_lamports",
    "recent_5_external_net_sol_flow_lamports", "creator_net_sell_lamports",
    "recent_5_buy_count", "recent_5_sell_count", "unique_external_buyers",
    "top_buyer_share", "curve_progress",
)
WALLET_FIELDS = (
    "creator_prior_launch_count", "linked_creator_wallet_count",
    "wallet_graph_cluster_count", "creator_sell_pressure_ratio",
    "early_wallet_concentration", "top_buyer_share", "known_sniper_buy_share",
    "fresh_wallet_buy_share", "repeat_wallet_buy_share",
    "cross_mint_history_coverage", "creator_net_sell_sol",
)
Z_FIELDS = ("net_buy_depth", "buy_acceleration", "unique_buyer_rate",
            "effective_buyers", "price_impact", "sell_depth")
WALLET_SOURCE_DIAGNOSTIC_FIELDS = (
    "external_wallet_count", "indexed_external_wallet_count",
    "wallets_with_prior_archive_history", "wallets_without_prior_archive_history",
    "wallet_prior_history_coverage", "wallets_with_prior_other_mint_history",
    "wallet_prior_other_mint_history_coverage", "wallets_with_prior_same_mint_history",
    "mean_prior_trade_events_per_indexed_external_wallet",
    "mean_prior_distinct_mints_per_indexed_external_wallet",
    "mean_prior_other_mint_trade_events_per_indexed_external_wallet",
    "mean_prior_distinct_other_mints_per_indexed_external_wallet",
    "share_prior_multi_other_mint_among_indexed_wallets",
    "mean_prior_other_mint_trade_events_per_history_wallet",
    "mean_prior_distinct_other_mints_per_history_wallet",
    "share_prior_multi_other_mint_among_history_wallets",
    "share_prior_other_mint_sell_heavy_among_cross_mint_history_wallets",
    "share_prior_other_mint_creator_role_among_cross_mint_history_wallets",
    "top_indexed_wallet_prior_other_mint_volume_share",
    "launch_creator_prior_launch_count", "launch_creator_prior_launch_mints",
    "launch_creator_prior_other_mint_trade_events",
)


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if line.strip():
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError(f"{path}:{line_no}: expected JSON object")
                yield line_no, row


def index_unique(path, keys):
    result = {}
    for line_no, row in read_jsonl(path):
        key = tuple(row.get(name) for name in keys)
        if any(value is None for value in key):
            raise ValueError(f"{path}:{line_no}: missing join key {keys}")
        if key in result:
            raise ValueError(f"{path}:{line_no}: duplicate join key {key}")
        result[key] = (line_no, row)
    return result


def timestamp_ms(value):
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return int(parsed.astimezone(timezone.utc).timestamp() * 1000)


def decimal_value(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return number if number.is_finite() else None


def field(value, source_file=None, source_line=None, source_field=None,
          transform="identity", second_source=None):
    if value is None:
        return {"value": None, "coverage": "unknown", "sources": []}
    sources = [{"file": source_file, "line": source_line,
                "field": source_field, "transform": transform}]
    if second_source:
        sources.append(second_source)
    return {"value": value, "coverage": "complete", "sources": sources}


def unknown():
    return {"value": None, "coverage": "unknown", "sources": []}


def build_record(decision, line, wallet_pair, chain_pair, trade_pair,
                 launch_pair, micro_pair, source_names):
    features = decision.get("features") if isinstance(decision.get("features"), dict) else {}
    wallet_line, wallet = wallet_pair if wallet_pair else (None, {})
    chain_line, chain = chain_pair if chain_pair else (None, {})
    trade_line, trade = trade_pair if trade_pair else (None, {})
    launch_line, launch = launch_pair if launch_pair else (None, {})
    micro_line, micro = micro_pair if micro_pair else (None, {})
    market = {name: unknown() for name in MARKET_FIELDS}
    direct = {
        "unique_external_buyers": "unique_external_buyers",
        "top_buyer_share": "top_buyer_share",
        "recent_5_buy_count": "recent_5_event_external_buy_count",
        "recent_5_sell_count": "recent_5_event_external_sell_count",
    }
    for target, source in direct.items():
        market[target] = field(features.get(source), source_names["decisions"],
                               line, f"features.{source}")
    reserve_lamports = None
    if chain_pair:
        for target, source in (("quote_reserve_raw", "post_virtual_sol_reserves"),
                               ("token_reserve_raw", "post_virtual_token_reserves")):
            raw = chain.get(source)
            value = str(raw) if isinstance(raw, int) and not isinstance(raw, bool) and raw >= 0 else None
            market[target] = field(value, source_names["chain_states"], chain_line,
                                   source, "integer_to_decimal_string")
        raw = chain.get("post_virtual_sol_reserves")
        if isinstance(raw, int) and raw > 0:
            reserve_lamports = Decimal(raw)

    # The ratio is the exact reserve-pressure diagnostic already used in the
    # exploratory report. It is not a fitted threshold or authorization.
    second = ({"file": source_names["chain_states"], "line": chain_line,
               "field": "post_virtual_sol_reserves",
               "transform": "input_to_derived_value"} if chain_pair else None)
    for target, source, lamport_target, transform in (
        ("normalized_external_net_sol_flow", "external_net_sol",
         "external_net_sol_flow_lamports", "external_net_sol_divided_by_post_virtual_sol_reserve"),
        ("normalized_recent_5_net_flow", "recent_5_event_external_net_sol",
         "recent_5_external_net_sol_flow_lamports", "recent_5_net_sol_divided_by_post_virtual_sol_reserve"),
    ):
        amount = decimal_value(features.get(source))
        if reserve_lamports and amount is not None:
            normalized = amount * LAMPORTS_PER_SOL / reserve_lamports
            market[target] = field(float(normalized), source_names["decisions"], line,
                                   f"features.{source}", transform, second)
            raw_lamports = amount * LAMPORTS_PER_SOL
            if raw_lamports == raw_lamports.to_integral_value():
                market[lamport_target] = field(
                    int(raw_lamports), source_names["decisions"], line,
                    f"features.{source}", "decimal_sol_to_exact_lamports")

    wallet_features = {name: unknown() for name in WALLET_FIELDS}
    for target, source in (
        ("creator_prior_launch_count", "launch_creator_prior_launch_count"),
        ("cross_mint_history_coverage", "wallet_prior_other_mint_history_coverage"),
    ):
        wallet_features[target] = field(wallet.get(source), source_names["wallets"],
                                         wallet_line, source)
    wallet_features["top_buyer_share"] = field(
        features.get("top_buyer_share"), source_names["decisions"], line,
        "features.top_buyer_share")
    wallet_source_diagnostics = {
        name: field(wallet.get(name), source_names["wallets"], wallet_line, name)
        for name in WALLET_SOURCE_DIAGNOSTIC_FIELDS
    }
    wallet_source_metadata = {
        "schema_version": wallet.get("schema_version"),
        "status": wallet.get("status"),
        "history_basis": wallet.get("history_basis"),
        "same_slot_activity": wallet.get("same_slot_activity"),
        "limitations": wallet.get("limitations", []),
    } if wallet_pair else None

    decision_ms = timestamp_ms(trade.get("received_at")) if trade_pair else None
    launch_ms = timestamp_ms(launch.get("notification_received_at")) if launch_pair else None
    launch_age_ms = (decision_ms - launch_ms
                     if decision_ms is not None and launch_ms is not None else None)
    causal_z_features = {
        name: (field(micro.get("causal_z_features", {}).get(name),
                     source_names["microstructure"], micro_line,
                     f"causal_z_features.{name}", "strictly_lower_slots_robust_z")
               if micro_pair and micro.get("coverage", {}).get(name, {}).get("status") == "complete"
               else unknown())
        for name in Z_FIELDS
    }
    missing_policy_evidence = [
        "market_cap_usd_and_volume_usd", "chain_time_price_change_30s_and_volatility",
        "complete_wallet_intelligence_v1", "entry_family_supplemental_evidence",
        "security_evidence", "executable_quote_and_execution_cost_evidence",
        "portfolio_capacity_evidence", "independently_approved_net_utility_evidence",
    ]
    if not all(item["coverage"] == "complete" for item in causal_z_features.values()):
        missing_policy_evidence.append("six_causal_z_features")
    return {
        "schema_version": SCHEMA_VERSION,
        "decision_id": decision.get("decision_id"), "mint": decision.get("mint"),
        "session_id": decision.get("session_id"), "as_of_slot": decision.get("as_of_slot"),
        "as_of_chain_component_id": decision.get("as_of_chain_component_id"),
        "as_of_chain_position": decision.get("as_of_chain_position"),
        "decision_as_of_ms": decision_ms, "launch_time_ms": launch_ms,
        "launch_age_ms": launch_age_ms,
        "timestamp_basis": ("local_confirmed_notification_receipt"
                            if decision_ms is not None else "unknown"),
        "launch_timestamp_basis": launch.get("timestamp_basis") if launch_pair else None,
        "source_schema": decision.get("schema_version"), "source_decision_line": line,
        "market_features": market, "wallet_features": wallet_features,
        "wallet_source_diagnostics": wallet_source_diagnostics,
        "wallet_source_metadata": wallet_source_metadata,
        "causal_z_features": causal_z_features,
        "causal_z_coverage": micro.get("coverage", {}) if micro_pair else {},
        "research_diagnostics": {
            "cumulative_external_volume_sol": (
                float(decimal_value(features.get("external_buy_sol")) +
                      decimal_value(features.get("external_sell_sol")))
                if decimal_value(features.get("external_buy_sol")) is not None
                and decimal_value(features.get("external_sell_sol")) is not None else None),
            "reserve_spot_price_change_since_previous_event": features.get("reserve_spot_price_change"),
            "recent_5_event_external_net_sol": features.get("recent_5_event_external_net_sol"),
        },
        "missing_policy_evidence": missing_policy_evidence,
        "wallet_context_joined": wallet_pair is not None,
        "chain_state_joined": chain_pair is not None,
        "trade_event_joined": trade_pair is not None,
        "launch_record_joined": launch_pair is not None,
        "microstructure_joined": micro_pair is not None,
        "historical_policy_decision_performed": False,
        "decision_authorization": "not_evaluated", "live_execution_enabled": False,
        "limitations": [
            "Decision and launch times are local confirmed-notification receipt times, not block execution times.",
            "Reserve-normalized flow is a deterministic diagnostic, not a validated profitable signal.",
            "Reserve values are exact archive state fields, not executable quotes.",
            "No USD conversion, chain-time price window, security, sellability, execution, portfolio or utility evidence is inferred.",
            "Unknown values are not zero and must not be treated as negative market signals.",
        ],
    }


def build(decisions_path, wallets_path, chain_states_path, trade_events_path,
          launches_path, microstructure_path, output_path, summary_path):
    wallets = index_unique(wallets_path, ("decision_id",))
    chains = index_unique(chain_states_path, ("mint", "chain_component_id", "chain_position"))
    trades = index_unique(trade_events_path, ("mint", "signature",
                                              "instruction_index", "inner_instruction_index"))
    launches = index_unique(launches_path, ("mint",))
    microstructure = index_unique(microstructure_path, ("decision_id",))
    names = {"decisions": Path(decisions_path).name, "wallets": Path(wallets_path).name,
             "chain_states": Path(chain_states_path).name,
             "trade_events": Path(trade_events_path).name, "launches": Path(launches_path).name,
             "microstructure": Path(microstructure_path).name}
    counts, total = Counter(), 0
    with Path(output_path).open("w", encoding="utf-8") as output:
        for line, decision in read_jsonl(decisions_path):
            wallet = wallets.get((decision.get("decision_id"),))
            component, position = decision.get("as_of_chain_component_id"), decision.get("as_of_chain_position")
            chain = chains.get((decision.get("mint"), component, position)) if component is not None and position is not None else None
            trade_key = (decision.get("mint"), decision.get("as_of_signature"),
                         decision.get("as_of_instruction_index"),
                         decision.get("as_of_inner_instruction_index"))
            trade = trades.get(trade_key)
            launch = launches.get((decision.get("mint"),))
            micro = microstructure.get((decision.get("decision_id"),))
            row = build_record(decision, line, wallet, chain, trade, launch, micro, names)
            output.write(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n")
            total += 1
            for label, present in (
                ("wallet_context_joined", wallet), ("chain_state_joined", chain),
                ("trade_event_joined", trade), ("launch_record_joined", launch),
                ("microstructure_joined", micro)):
                counts[label] += int(present is not None)
            for label, value in (
                ("decision_time_available", row["decision_as_of_ms"]),
                ("launch_time_available", row["launch_time_ms"]),
                ("launch_age_available", row["launch_age_ms"])):
                counts[label] += int(value is not None)
            counts["market_fields_populated"] += sum(x["coverage"] == "complete" for x in row["market_features"].values())
            counts["wallet_fields_populated"] += sum(x["coverage"] == "complete" for x in row["wallet_features"].values())
            counts["wallet_source_diagnostic_fields_populated"] += sum(
                x["coverage"] == "complete" for x in row["wallet_source_diagnostics"].values())
            z_present = sum(x["coverage"] == "complete" for x in row["causal_z_features"].values())
            counts["causal_z_fields_populated"] += z_present
            counts["complete_causal_z_vectors"] += int(z_present == len(Z_FIELDS))
    summary = {
        "schema_version": SCHEMA_VERSION + "-summary", "decision_count": total,
        "counts": dict(sorted(counts.items())), "complete_market_snapshot_count": 0,
        "complete_wallet_snapshot_count": 0, "complete_causal_z_vector_count": counts["complete_causal_z_vectors"],
        "historical_policy_decisions_performed": 0, "enter_authorizations": 0,
        "live_execution_enabled": False,
        "interpretation": "provenance map; receipt-time fields are observations, policy authorization not evaluated",
        "source_files": names,
    }
    Path(summary_path).write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("decisions", "wallets", "chain-states", "trade-events", "launches", "microstructure", "output", "summary"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.decisions, args.wallets, args.chain_states,
                           args.trade_events, args.launches, args.microstructure,
                           args.output, args.summary),
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
