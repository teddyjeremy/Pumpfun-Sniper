"""Build provenance-preserving source contexts from paired Pump.fun archives.

This adapter deliberately does not manufacture the strict market/wallet v1
contracts. It joins raw source evidence and leaves unsupported fields unknown.
"""
import argparse
import json
from collections import Counter
from pathlib import Path

SCHEMA_VERSION = "pumpfun-integrated-source-context-v1"


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, 1):
            if line.strip():
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError(f"{path}:{line_no}: expected JSON object")
                yield line_no, row


def _unique_index(path, key_fn, label):
    index = {}
    for line_no, row in read_jsonl(path):
        key = key_fn(row)
        if key is None or key == "":
            raise ValueError(f"{path}:{line_no}: missing {label} key")
        if key in index:
            raise ValueError(f"{path}:{line_no}: duplicate {label} key {key}")
        index[key] = row
    return index


def _chain_key(row):
    mint = row.get("mint")
    component = row.get("chain_component_id", row.get("as_of_chain_component_id"))
    position = row.get("chain_position", row.get("as_of_chain_position"))
    if not isinstance(mint, str) or not isinstance(component, str):
        return None
    if not isinstance(position, int) or isinstance(position, bool) or position < 0:
        return None
    return mint, component, position


def _assert_bound(row, decision, label):
    for left, right in (
        ("mint", "mint"),
        ("as_of_slot", "as_of_slot"),
        ("as_of_chain_component_id", "as_of_chain_component_id"),
        ("as_of_chain_position", "as_of_chain_position"),
    ):
        if left in row and row.get(left) != decision.get(right):
            raise ValueError(f"{label} decision binding mismatch: {left}")


def build_source_contexts(decisions_path, chain_states_path, wallets_path,
                          microstructure_path, output_path, summary_path):
    states = _unique_index(chain_states_path, _chain_key, "reserve-state")
    wallets = _unique_index(wallets_path, lambda r: r.get("decision_id"), "wallet decision")
    micro = _unique_index(microstructure_path, lambda r: r.get("decision_id"),
                          "microstructure decision")
    source_counts = Counter()
    wallet_counts = Counter()
    total = state_matches = wallet_matches = micro_matches = 0
    missing_state = missing_wallet = missing_micro = 0
    seen_decisions = set()

    with Path(output_path).open("w", encoding="utf-8") as output:
        for line_no, decision in read_jsonl(decisions_path):
            decision_id = decision.get("decision_id")
            if not isinstance(decision_id, str) or not decision_id:
                raise ValueError(f"{decisions_path}:{line_no}: missing decision_id")
            if decision_id in seen_decisions:
                raise ValueError(f"{decisions_path}:{line_no}: duplicate decision_id {decision_id}")
            seen_decisions.add(decision_id)
            features = decision.get("features")
            if not isinstance(features, dict):
                features = {}
            source_counts.update(k for k, v in features.items() if v is not None)

            key = _chain_key(decision)
            state = states.get(key) if key else None
            wallet = wallets.get(decision_id)
            micro_row = micro.get(decision_id)
            for row, label in ((wallet, "wallet"), (micro_row, "microstructure")):
                if row is not None:
                    _assert_bound(row, decision, label)

            if state is not None:
                state_matches += 1
            else:
                missing_state += 1
            if wallet is not None:
                wallet_matches += 1
                wallet_counts.update(k for k, v in wallet.items() if v is not None)
            else:
                missing_wallet += 1
            if micro_row is not None:
                micro_matches += 1
            else:
                missing_micro += 1

            reserve = None
            if state is not None:
                reserve = {
                    "schema_version": state.get("schema_version"),
                    "state_id": state.get("state_id"),
                    "chain_component_id": state.get("chain_component_id"),
                    "chain_position": state.get("chain_position"),
                    "slot": state.get("slot"),
                    "signature": state.get("signature"),
                    "instruction_index": state.get("instruction_index"),
                    "inner_instruction_index": state.get("inner_instruction_index"),
                    "post_virtual_sol_reserves_lamports": state.get("post_virtual_sol_reserves"),
                    "post_virtual_token_reserves_raw": state.get("post_virtual_token_reserves"),
                    "fee_bps": state.get("fee_bps"),
                }
            row = {
                "schema_version": SCHEMA_VERSION,
                "decision_id": decision_id,
                "mint": decision.get("mint"),
                "session_id": decision.get("session_id"),
                "session_index": decision.get("session_index"),
                "as_of_slot": decision.get("as_of_slot"),
                "as_of_signature": decision.get("as_of_signature"),
                "as_of_instruction_index": decision.get("as_of_instruction_index"),
                "as_of_inner_instruction_index": decision.get("as_of_inner_instruction_index"),
                "as_of_chain_component_id": decision.get("as_of_chain_component_id"),
                "as_of_chain_position": decision.get("as_of_chain_position"),
                "source_feature_schema": decision.get("schema_version"),
                "market_source_features": features,
                "reserve_state": reserve,
                "wallet_source_context": wallet,
                "microstructure_source_context": micro_row,
                "typed_market_snapshot_v1": "not_constructed",
                "typed_wallet_snapshot_v1": "not_constructed",
                "limitations": [
                    "Raw source context is not a validated market_snapshot_v1 or wallet_snapshot_v1.",
                    "Missing values remain null; no USD conversion, launch age, graph or sniper identity is inferred.",
                    "Reserve state is joined only by exact mint, chain component and chain position.",
                    "Microstructure and wallet context are joined by decision_id and checked against decision bindings.",
                ],
            }
            output.write(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n")
            total += 1

    summary = {
        "schema_version": SCHEMA_VERSION + "-summary",
        "decision_count": total,
        "reserve_state_match_count": state_matches,
        "wallet_context_match_count": wallet_matches,
        "microstructure_match_count": micro_matches,
        "reserve_state_missing_count": missing_state,
        "wallet_context_missing_count": missing_wallet,
        "microstructure_missing_count": missing_micro,
        "source_feature_field_counts": dict(sorted(source_counts.items())),
        "wallet_context_field_counts": dict(sorted(wallet_counts.items())),
        "typed_market_snapshots_constructed": 0,
        "typed_wallet_snapshots_constructed": 0,
        "policy_decisions_performed": 0,
        "live_execution_enabled": False,
    }
    Path(summary_path).write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n",
                                  encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decisions", required=True)
    parser.add_argument("--chain-states", required=True)
    parser.add_argument("--wallets", required=True)
    parser.add_argument("--microstructure", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--summary", required=True)
    args = parser.parse_args()
    print(json.dumps(build_source_contexts(
        args.decisions, args.chain_states, args.wallets, args.microstructure,
        args.output, args.summary), indent=2))


if __name__ == "__main__":
    main()
