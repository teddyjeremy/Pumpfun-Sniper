"""Audit archive readiness for the integrated rule policy without fabricating inputs.

Consumes paired causal decisions and strict-slot wallet context. It does not
construct market/security/execution/utility evidence or run policy decisions.
Every input decision receives an explicit availability report.
"""
import argparse
import json
from collections import Counter
from pathlib import Path

from analysis.dynamic_strategy_wallet_source_adapter import (
    classify_source_wallet_intelligence,
)
from analysis.dynamic_strategy_market_source_adapter import (
    classify_source_market_diagnostics,
)
from analysis.security_evidence_point_in_time import classify_security_evidence
from analysis.dynamic_strategy_execution_source_adapter import classify_decision_event_transaction_fee
from analysis.dynamic_strategy_fee_environment_diagnostics import (
    build_fee_environment_index, build_fee_environment_slot_index,
    classify_prior_fee_environment,
)

MARKET_REQUIRED = {
    "market_cap_usd", "volume_since_launch_usd", "volume_last_30s_usd",
    "normalized_external_net_sol_flow", "price_change_30s",
    "recent_5_buy_count", "recent_5_sell_count", "quote_reserve_raw",
    "token_reserve_raw", "curve_progress", "top_buyer_share",
}
WALLET_V1_REQUIRED = {
    "creator_prior_launch_count", "linked_creator_wallet_count",
    "wallet_graph_cluster_count", "creator_sell_pressure_ratio",
    "early_wallet_concentration", "top_buyer_share", "known_sniper_buy_share",
    "fresh_wallet_buy_share", "repeat_wallet_buy_share",
    "cross_mint_history_coverage", "creator_net_sell_sol",
}
Z_REQUIRED = {
    "net_buy_depth", "buy_acceleration", "unique_buyer_rate",
    "effective_buyers", "price_impact", "sell_depth",
}
GATE_TYPES = ("security_evidence", "execution_evidence", "portfolio_evidence")
UTILITY_TYPES = ("utility_evidence", "continuation_utility_evidence")


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, 1):
            if line.strip():
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError(f"{path}:{line_no}: expected object")
                yield line_no, row


def index_wallets(path):
    rows = {}
    for line_no, row in read_jsonl(path):
        key = row.get("decision_id")
        if not key:
            raise ValueError(f"{path}:{line_no}: wallet row missing decision_id")
        if key in rows:
            raise ValueError(f"{path}:{line_no}: duplicate wallet decision_id {key}")
        rows[key] = row
    return rows


def _coverage(required, values):
    present = sorted(name for name in required if name in values and values[name] is not None)
    missing = sorted(required - set(present))
    return {"required_count": len(required), "present_count": len(present),
            "missing_count": len(missing), "present": present, "missing": missing,
            "status": "complete" if not missing else ("partial" if present else "unknown")}


def index_security_records(path):
    """Index security evidence by mint without collapsing repeated observations."""
    rows = {}
    for line_no, row in read_jsonl(path):
        mint = row.get("mint")
        if not isinstance(mint, str) or not mint:
            raise ValueError(f"{path}:{line_no}: security row missing mint")
        rows.setdefault(mint, []).append(row)
    return rows


def _select_security_record(records, decision_slot):
    if not records:
        return None
    if type(decision_slot) is not int or decision_slot < 0:
        return records[0]
    prior = [row for row in records
             if type(row.get("observed_slot")) is int
             and row["observed_slot"] <= decision_slot]
    if prior:
        return max(prior, key=lambda row: row["observed_slot"])
    future = [row for row in records
              if type(row.get("observed_slot")) is int
              and row["observed_slot"] > decision_slot]
    if future:
        return min(future, key=lambda row: row["observed_slot"])
    return records[0]


def index_trade_events(path):
    """Index exact trade-event identities; reject duplicate identity rows."""
    rows = {}
    for line_no, row in read_jsonl(path):
        key = (row.get("mint"), row.get("signature"),
               row.get("instruction_index"), row.get("inner_instruction_index"))
        if not isinstance(key[0], str) or not key[0] or not isinstance(key[1], str) or not key[1]:
            raise ValueError(f"{path}:{line_no}: trade event missing mint or signature")
        if type(key[2]) is not int or key[2] < 0:
            raise ValueError(f"{path}:{line_no}: trade event instruction_index invalid")
        if key in rows:
            raise ValueError(f"{path}:{line_no}: duplicate exact trade-event identity {key}")
        rows[key] = row
    return rows


def _entry_trade_event(decision, trade_events):
    key = (decision.get("mint"), decision.get("as_of_signature"),
           decision.get("as_of_instruction_index"),
           decision.get("as_of_inner_instruction_index"))
    if not isinstance(key[0], str) or not isinstance(key[1], str):
        return None
    if type(key[2]) is not int or key[2] < 0:
        return None
    return trade_events.get(key)


def audit_decision(decision, wallet, microstructure=None, security_records=None,
                   trade_event=None, fee_environment=None,
                   fee_environment_slot_index=None):
    features = decision.get("features") if isinstance(decision.get("features"), dict) else {}
    wallet_features = wallet or {}
    market = _coverage(MARKET_REQUIRED, features)
    wallet_v1 = _coverage(WALLET_V1_REQUIRED, wallet_features)
    micro = microstructure or {}
    z_values = micro.get("causal_z_features") if isinstance(micro.get("causal_z_features"), dict) else {}
    z = _coverage(Z_REQUIRED, z_values)
    gate_missing = [name for name in GATE_TYPES
                    if not isinstance(decision.get(name), dict)]
    utility_missing = [name for name in UTILITY_TYPES
                       if not isinstance(decision.get(name), dict)]
    extra = decision.get("entry_family_evidence")
    supplemental_missing = not isinstance(extra, dict)
    wallet_source = (
        classify_source_wallet_intelligence(
            wallet_features, decision_id=decision.get("decision_id"),
            mint=decision.get("mint"), decision_slot=decision.get("as_of_slot"))
        if wallet else {
            "status": "unknown",
            "reason_codes": ["wallet_source_context_missing"],
        }
    )
    market_source = classify_source_market_diagnostics(
        decision, decision_id=decision.get("decision_id"),
        mint=decision.get("mint"), decision_slot=decision.get("as_of_slot"))
    selected_security = _select_security_record(
        (security_records or {}).get(decision.get("mint"), []),
        decision.get("as_of_slot"))
    security_source = classify_security_evidence(
        selected_security, decision_id=decision.get("decision_id"),
        mint=decision.get("mint"), decision_slot=decision.get("as_of_slot"))
    decision_event_fee = classify_decision_event_transaction_fee(decision, trade_event)
    fee_environment_diagnostics = classify_prior_fee_environment(
        decision, fee_environment or {}, slot_index=fee_environment_slot_index)
    return {
        "schema_version": "pumpfun-integrated-archive-readiness-v1",
        "decision_id": decision.get("decision_id"),
        "mint": decision.get("mint"),
        "session_id": decision.get("session_id"),
        "session_index": decision.get("session_index"),
        "as_of_slot": decision.get("as_of_slot"),
        "as_of_chain_component_id": decision.get("as_of_chain_component_id"),
        "as_of_chain_position": decision.get("as_of_chain_position"),
        "source_feature_schema": decision.get("schema_version"),
        "market_source_schema": decision.get("schema_version"),
        "market_source_diagnostics": market_source,
        "security_source_diagnostics": security_source,
        "decision_event_fee_diagnostics": decision_event_fee,
        "prior_fee_environment_diagnostics": fee_environment_diagnostics,
        "available_source_features": sorted(
            name for name, value in features.items() if value is not None),
        "available_wallet_context_fields": sorted(
            name for name, value in wallet_features.items() if value is not None),
        "wallet_context_status": wallet_features.get("status"),
        "market_snapshot_v1": market,
        "wallet_snapshot_v1": wallet_v1,
        "wallet_source_schema": wallet_features.get("schema_version"),
        "wallet_source_diagnostics": wallet_source,
        "wallet_history_basis": wallet_features.get("history_basis"),
        "causal_z_features": z,
        "causal_z_coverage": micro.get("coverage", {}),
        "microstructure_source_schema": micro.get("schema_version"),
        "microstructure_joined": microstructure is not None,
        "supplemental_entry_family_evidence": (
            "present" if not supplemental_missing else "missing"),
        "missing_typed_gate_envelopes": gate_missing,
        "missing_utility_envelopes": utility_missing,
        "missing_required_evidence": sorted(
            (["market_snapshot_v1"] if market["status"] != "complete" else [])
            + (["wallet_snapshot_v1"] if wallet_v1["status"] != "complete" else [])
            + (["causal_z_features"] if z["status"] != "complete" else [])
            + (["entry_family_evidence"] if supplemental_missing else [])
            + gate_missing + utility_missing),
        "historical_policy_decision_performed": False,
        "decision_authorization": "not_evaluated",
        "limitations": [
            "Paired reserve-chain features are not a complete market snapshot.",
            "Strict-slot wallet context is not the versioned wallet-intelligence contract.",
            "No USD market cap, volume, event-time launch age or full causal z-vector is inferred.",
            "No security, executable quote, portfolio or independently approved utility evidence is fabricated.",
            "Missing archive evidence is reported as missing, not zero or a failed market signal.",
        ],
    }


def run_audit(decisions_path, wallets_path, output_path, summary_path,
              microstructure_path=None, security_path=None, trade_events_path=None):
    wallets = index_wallets(wallets_path)
    microstructure = index_wallets(microstructure_path) if microstructure_path else {}
    security_records = index_security_records(security_path) if security_path else {}
    trade_events = index_trade_events(trade_events_path) if trade_events_path else {}
    fee_environment_index, fee_environment_index_summary = (
        build_fee_environment_index(trade_events.values()) if trade_events_path else ({}, {
            "event_rows": 0, "unique_signatures_with_valid_fee": 0,
            "signatures_with_conflicting_fee_or_slot": 0,
            "rows_missing_signature": 0, "rows_missing_fee": 0,
            "rows_with_invalid_fee_or_slot": 0,
            "deduplication": "no trade-event source supplied",
        })
    )
    fee_environment_slot_index = build_fee_environment_slot_index(fee_environment_index)
    counts = Counter()
    total = 0
    matched_wallets = 0
    decision_ids = set()
    source_feature_counts = Counter()
    wallet_context_field_counts = Counter()
    market_source_status_counts = Counter()
    wallet_source_status_counts = Counter()
    security_source_status_counts = Counter()
    decision_event_fee_status_counts = Counter()
    prior_fee_environment_status_counts = Counter()
    with Path(output_path).open("w", encoding="utf-8") as output:
        for line_no, decision in read_jsonl(decisions_path):
            decision_id = decision.get("decision_id")
            decision_ids.add(decision_id)
            wallet = wallets.get(decision_id)
            matched_wallets += wallet is not None
            micro = microstructure.get(decision_id)
            features = decision.get("features")
            if isinstance(features, dict):
                source_feature_counts.update(
                    name for name, value in features.items() if value is not None)
            if wallet is not None:
                wallet_context_field_counts.update(
                    name for name, value in wallet.items() if value is not None)
            trade_event = _entry_trade_event(decision, trade_events)
            row = audit_decision(decision, wallet or {}, micro, security_records,
                                 trade_event, fee_environment_index,
                                 fee_environment_slot_index)
            market_source_status_counts.update([row["market_source_diagnostics"]["status"]])
            wallet_source_status_counts.update([row["wallet_source_diagnostics"]["status"]])
            security_source_status_counts.update([row["security_source_diagnostics"]["status"]])
            decision_event_fee_status_counts.update([row["decision_event_fee_diagnostics"]["status"]])
            prior_fee_environment_status_counts.update([row["prior_fee_environment_diagnostics"]["status"]])
            row["input_line"] = line_no
            output.write(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n")
            total += 1
            counts.update(row["missing_required_evidence"])
    summary = {
        "schema_version": "pumpfun-integrated-archive-readiness-summary-v2",
        "decision_count": total,
        "wallet_context_match_count": matched_wallets,
        "microstructure_match_count": sum(
            1 for row in microstructure.values()
            if row.get("decision_id") in decision_ids
        ),
        "wallet_context_missing_count": total - matched_wallets,
        "source_feature_field_counts": dict(sorted(source_feature_counts.items())),
        "wallet_context_field_counts": dict(sorted(wallet_context_field_counts.items())),
        "market_source_diagnostics_status_counts": dict(sorted(market_source_status_counts.items())),
        "wallet_source_diagnostics_status_counts": dict(sorted(wallet_source_status_counts.items())),
        "security_source_diagnostics_status_counts": dict(sorted(security_source_status_counts.items())),
        "decision_event_fee_status_counts": dict(sorted(decision_event_fee_status_counts.items())),
        "prior_fee_environment_status_counts": dict(sorted(prior_fee_environment_status_counts.items())),
        "prior_fee_environment_index": fee_environment_index_summary,
        "missing_evidence_decision_counts": dict(sorted(counts.items())),
        "historical_policy_decisions_performed": 0,
        "session6_accessed": False,
        "live_execution_enabled": False,
        "interpretation": "readiness audit only; no profitability or policy replay claim",
    }
    Path(summary_path).write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n",
                                  encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decisions", required=True)
    parser.add_argument("--wallets", required=True)
    parser.add_argument("--microstructure", required=True)
    parser.add_argument("--security-evidence", help="Optional security evidence JSONL; prior records remain unknown without an approved freshness policy.")
    parser.add_argument("--trade-events", help="Optional archived trade-event JSONL for decision-event transaction-fee diagnostics.")
    parser.add_argument("--output", required=True)
    parser.add_argument("--summary", required=True)
    args = parser.parse_args()
    print(json.dumps(run_audit(args.decisions, args.wallets, args.output, args.summary,
                               args.microstructure, args.security_evidence,
                               args.trade_events),
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
