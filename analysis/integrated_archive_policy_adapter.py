"""Build a provenance-preserving bridge from paired archive rows to policy evidence.

Only one-to-one semantic mappings are populated. Missing or ambiguous fields stay
unknown. This module does not manufacture complete policy snapshots or evaluate
historical ENTER/EXIT decisions.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

SCHEMA_VERSION = "pumpfun-integrated-archive-evidence-map-v1"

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
Z_FIELDS = (
    "net_buy_depth", "buy_acceleration", "unique_buyer_rate",
    "effective_buyers", "price_impact", "sell_depth",
)

def read_jsonl(path):
    with Path(path).open("r", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_no}: invalid JSON: {exc}") from exc
            if not isinstance(row, dict):
                raise ValueError(f"{path}:{line_no}: expected JSON object")
            yield line_no, row


def index_unique(path, key_fields):
    indexed = {}
    for line_no, row in read_jsonl(path):
        key = tuple(row.get(k) for k in key_fields)
        if any(value is None for value in key):
            raise ValueError(f"{path}:{line_no}: missing join key {key_fields}")
        if key in indexed:
            raise ValueError(f"{path}:{line_no}: duplicate join key {key}")
        indexed[key] = (line_no, row)
    return indexed


def field(value, *, source_file=None, source_line=None, source_field=None,
          transform="identity"):
    if value is None:
        return {"value": None, "coverage": "unknown", "source": None}
    return {
        "value": value,
        "coverage": "complete",
        "source": {
            "file": source_file,
            "line": source_line,
            "field": source_field,
            "transform": transform,
        },
    }


def unknown():
    return {"value": None, "coverage": "unknown", "source": None}


def build_record(decision, decision_line, wallet_pair, chain_pair, source_names):
    features = decision.get("features") if isinstance(decision.get("features"), dict) else {}
    wallet_line, wallet = wallet_pair if wallet_pair else (None, {})
    chain_line, chain = chain_pair if chain_pair else (None, {})

    market = {name: unknown() for name in MARKET_FIELDS}
    direct_market = {
        "unique_external_buyers": "unique_external_buyers",
        "top_buyer_share": "top_buyer_share",
        "recent_5_buy_count": "recent_5_event_external_buy_count",
        "recent_5_sell_count": "recent_5_event_external_sell_count",
    }
    for target, source in direct_market.items():
        market[target] = field(
            features.get(source), source_file=source_names["decisions"],
            source_line=decision_line, source_field=f"features.{source}",
        )

    if chain_pair:
        for target, source in (
            ("quote_reserve_raw", "post_virtual_sol_reserves"),
            ("token_reserve_raw", "post_virtual_token_reserves"),
        ):
            raw = chain.get(source)
            # Preserve integer precision and satisfy the market contract's raw
            # amount representation without floating-point conversion.
            value = str(raw) if isinstance(raw, int) and not isinstance(raw, bool) and raw >= 0 else None
            market[target] = field(
                value, source_file=source_names["chain_states"],
                source_line=chain_line, source_field=source,
                transform="integer_to_decimal_string",
            )

    wallet_features = {name: unknown() for name in WALLET_FIELDS}
    wallet_mappings = {
        "creator_prior_launch_count": "launch_creator_prior_launch_count",
        "cross_mint_history_coverage": "wallet_prior_other_mint_history_coverage",
    }
    for target, source in wallet_mappings.items():
        wallet_features[target] = field(
            wallet.get(source), source_file=source_names["wallets"],
            source_line=wallet_line, source_field=source,
        )
    # top_buyer_share is the same decision-time concentration metric, not a
    # wallet-history statistic. It is retained only as a market-derived field.
    wallet_features["top_buyer_share"] = field(
        features.get("top_buyer_share"),
        source_file=source_names["decisions"], source_line=decision_line,
        source_field="features.top_buyer_share",
    )

    return {
        "schema_version": SCHEMA_VERSION,
        "decision_id": decision.get("decision_id"),
        "mint": decision.get("mint"),
        "session_id": decision.get("session_id"),
        "as_of_slot": decision.get("as_of_slot"),
        "as_of_chain_component_id": decision.get("as_of_chain_component_id"),
        "as_of_chain_position": decision.get("as_of_chain_position"),
        "decision_as_of_ms": None,
        "decision_time_status": "unknown_no_event_time_in_archive",
        "source_schema": decision.get("schema_version"),
        "source_decision_line": decision_line,
        "market_features": market,
        "wallet_features": wallet_features,
        "causal_z_features": {name: unknown() for name in Z_FIELDS},
        "missing_policy_evidence": [
            "decision_time_ms_and_launch_time_ms",
            "market_cap_usd_and_volume_usd",
            "normalized_flow_and_30s_price_features",
            "complete_wallet_intelligence_v1",
            "six_causal_z_features",
            "entry_family_supplemental_evidence",
            "security_evidence",
            "executable_quote_and_execution_cost_evidence",
            "portfolio_capacity_evidence",
            "independently_approved_net_utility_evidence",
        ],
        "wallet_context_joined": wallet_pair is not None,
        "chain_state_joined": chain_pair is not None,
        "historical_policy_decision_performed": False,
        "decision_authorization": "not_evaluated",
        "live_execution_enabled": False,
        "limitations": [
            "This is an evidence map, not a complete market or wallet policy snapshot.",
            "No launch/event timestamp or USD conversion is present in paired decision rows.",
            "Reserve values are exact archive state fields, not executable quotes.",
            "Wallet history descriptors are not wallet skill or identity labels.",
            "No security, sellability, execution, portfolio or utility evidence is inferred.",
            "Unknown values are not zero and must not be treated as negative market signals.",
        ],
    }


def build(decisions_path, wallets_path, chain_states_path, output_path, summary_path):
    wallet_index = index_unique(wallets_path, ("decision_id",))
    chain_index = index_unique(
        chain_states_path, ("chain_component_id", "chain_position"))
    source_names = {
        "decisions": Path(decisions_path).name,
        "wallets": Path(wallets_path).name,
        "chain_states": Path(chain_states_path).name,
    }
    totals = Counter()
    total = 0
    with Path(output_path).open("w", encoding="utf-8") as output:
        for line_no, decision in read_jsonl(decisions_path):
            decision_id = decision.get("decision_id")
            wallet_pair = wallet_index.get((decision_id,))
            component = decision.get("as_of_chain_component_id")
            position = decision.get("as_of_chain_position")
            chain_pair = chain_index.get((component, position)) if component is not None and position is not None else None
            row = build_record(decision, line_no, wallet_pair, chain_pair, source_names)
            output.write(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n")
            total += 1
            totals["wallet_context_joined"] += int(wallet_pair is not None)
            totals["chain_state_joined"] += int(chain_pair is not None)
            totals["market_fields_populated"] += sum(
                item["coverage"] == "complete" for item in row["market_features"].values())
            totals["wallet_fields_populated"] += sum(
                item["coverage"] == "complete" for item in row["wallet_features"].values())
            totals["causal_z_fields_populated"] += sum(
                item["coverage"] == "complete" for item in row["causal_z_features"].values())
    summary = {
        "schema_version": SCHEMA_VERSION + "-summary",
        "decision_count": total,
        "counts": dict(sorted(totals.items())),
        "decision_time_available_count": 0,
        "complete_market_snapshot_count": 0,
        "complete_wallet_snapshot_count": 0,
        "complete_causal_z_vector_count": 0,
        "historical_policy_decisions_performed": 0,
        "enter_authorizations": 0,
        "live_execution_enabled": False,
        "interpretation": "provenance map only; policy authorization not evaluated",
        "source_files": source_names,
    }
    Path(summary_path).write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n",
                                  encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decisions", required=True)
    parser.add_argument("--wallets", required=True)
    parser.add_argument("--chain-states", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--summary", required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.decisions, args.wallets, args.chain_states,
                           args.output, args.summary), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
