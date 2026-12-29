"""Paired causal feature / future-reserve-path dataset builder.

Research only. Uses immutable archived TradeEvents and exact reserve continuity.
No receipt-time ordering, no non-SOL quote reserves, no fabricated labels.
The output stores each chain state once; each decision points to all later states
in its own linear component. This avoids materializing an O(n^2) label file.
"""
import argparse
import json
from collections import defaultdict, deque
from pathlib import Path

LAMPORTS = 1_000_000_000
SOL_QUOTE_MINT = "11111111111111111111111111111111"
DEFAULT_STAKE_LAMPORTS = 17_241_379
EXAMPLE_SCHEMA = "pumpfun-chain-paired-example-v1"
STATE_SCHEMA = "pumpfun-chain-state-v1"


def as_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def read_jsonl(path):
    with open(path, encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if line.strip():
                yield line_no, json.loads(line)


def load_launch_metadata(path):
    metadata = {}
    for _, row in read_jsonl(path):
        mint = row.get("mint")
        if not mint or row.get("mayhem_mode") is not False:
            continue
        if mint in metadata:
            raise ValueError("duplicate normal-mode launch record for " + mint)
        metadata[mint] = {
            "creator_arg": row.get("creator_arg") or row.get("creator"),
            "launch_received_at": row.get("notification_received_at"),
            "launch_slot": as_int(row.get("slot")),
        }
    return metadata


def load_events(path):
    events = []
    excluded_non_sol = 0
    excluded_unknown_quote = 0
    excluded_non_normal = 0
    successful_rows_seen = 0
    excluded_invalid_reserve_rows = 0
    for line_no, row in read_jsonl(path):
        if row.get("status") != "successful":
            continue
        successful_rows_seen += 1
        if row.get("mayhem_mode") is not False:
            excluded_non_normal += 1
            continue
        quote_mint = row.get("quote_mint")
        if quote_mint != SOL_QUOTE_MINT:
            if quote_mint:
                excluded_non_sol += 1
            else:
                excluded_unknown_quote += 1
            continue
        x, y, sol, token = map(as_int, (
            row.get("virtual_sol_reserves"), row.get("virtual_token_reserves"),
            row.get("sol_amount"), row.get("token_amount")))
        if None in (x, y, sol, token):
            excluded_invalid_reserve_rows += 1
            continue
        pre = (x - sol, y + token) if row.get("is_buy") else (x + sol, y - token)
        post = (x, y)
        if sol <= 0 or token <= 0 or min(*pre, *post) <= 0:
            excluded_invalid_reserve_rows += 1
            continue
        row["_input_line"] = line_no
        row["_pre_state"] = pre
        row["_post_state"] = post
        events.append(row)

    seen = {}
    unique = []
    duplicate_conflicts = []
    for row in events:
        key = (row.get("mint"), row.get("signature"),
               row.get("instruction_index"), row.get("inner_instruction_index"))
        prior = seen.get(key)
        if prior is None:
            seen[key] = row
            unique.append(row)
        elif (prior["_pre_state"], prior["_post_state"], prior.get("is_buy"),
              prior.get("sol_amount"), prior.get("token_amount")) != (
              row["_pre_state"], row["_post_state"], row.get("is_buy"),
              row.get("sol_amount"), row.get("token_amount")):
            duplicate_conflicts.append({
                "key": list(key), "first_line": prior["_input_line"],
                "conflict_line": row["_input_line"]})
    coverage = {
        "successful_rows_seen": successful_rows_seen,
        "eligible_sol_rows_before_dedup": len(events),
        "excluded_non_sol_quote_rows": excluded_non_sol,
        "excluded_unknown_quote_rows": excluded_unknown_quote,
        "excluded_non_normal_mode_rows": excluded_non_normal,
        "excluded_invalid_or_nonpositive_reserve_rows": excluded_invalid_reserve_rows,
        "duplicate_conflicts": len(duplicate_conflicts),
    }
    return unique, duplicate_conflicts, coverage


def reconstruct_linear_components(events):
    by_mint = defaultdict(list)
    for index, row in enumerate(events):
        by_mint[row.get("mint")].append(index)
    components = []
    ambiguous_count = 0
    isolated_count = 0
    edge_count = 0
    for mint, indices in by_mint.items():
        premap = defaultdict(list)
        for index in indices:
            premap[events[index]["_pre_state"]].append(index)
        outgoing = defaultdict(list)
        incoming = defaultdict(list)
        for index in indices:
            for successor in premap.get(events[index]["_post_state"], []):
                if successor != index:
                    outgoing[index].append(successor)
                    incoming[successor].append(index)
                    edge_count += 1
        adjacency = defaultdict(set)
        for index, successors in outgoing.items():
            for successor in successors:
                adjacency[index].add(successor)
                adjacency[successor].add(index)
        visited = set()
        component_number = 0
        for seed in indices:
            if seed in visited:
                continue
            queue = [seed]
            visited.add(seed)
            members = []
            while queue:
                current = queue.pop()
                members.append(current)
                for neighbor in adjacency[current]:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        queue.append(neighbor)
            component_number += 1
            branch = any(len(outgoing[index]) > 1 or len(incoming[index]) > 1
                         for index in members)
            roots = [index for index in members if not incoming[index]]
            indegree = {index: len(incoming[index]) for index in members}
            work = deque(roots)
            visited_count = 0
            while work:
                current = work.popleft()
                visited_count += 1
                for successor in outgoing[current]:
                    indegree[successor] -= 1
                    if indegree[successor] == 0:
                        work.append(successor)
            cyclic = visited_count < len(members)
            ordered = []
            if not branch and not cyclic and len(roots) == 1:
                current = roots[0]
                path_seen = set()
                while current not in path_seen:
                    path_seen.add(current)
                    ordered.append(current)
                    if len(outgoing[current]) != 1:
                        break
                    current = outgoing[current][0]
            component_id = f"{mint}:{component_number}"
            if not branch and not cyclic and len(ordered) == len(members):
                components.append((component_id, [events[index] for index in ordered]))
            else:
                ambiguous_count += 1
            if len(members) == 1:
                isolated_count += 1
    return components, {
        "linear_components": len(components),
        "ambiguous_components": ambiguous_count,
        "isolated_components": isolated_count,
        "exact_reserve_edges": edge_count,
    }


def event_fee_bps(row):
    protocol = as_int(row.get("fee_basis_points"))
    creator = as_int(row.get("creator_fee_basis_points"))
    if protocol is None or creator is None or protocol < 0 or creator < 0:
        return None
    total = protocol + creator
    return total if total < 10_000 else None


def buy_tokens(stake_lamports, sol_reserves, token_reserves, fee_bps=None):
    """Constant-product buy quote. Fee is applied only when explicitly supplied."""
    if stake_lamports <= 0 or sol_reserves <= 0 or token_reserves <= 0:
        return None
    spend = stake_lamports
    if fee_bps is not None:
        spend = spend * 10_000 // (10_000 + fee_bps)
    if spend <= 0:
        return None
    return spend * token_reserves // (sol_reserves + spend)


def sell_lamports(token_amount, sol_reserves, token_reserves, fee_bps=None):
    if token_amount <= 0 or sol_reserves <= 0 or token_reserves <= 0:
        return None
    gross = token_amount * sol_reserves // (token_reserves + token_amount)
    if fee_bps is None:
        return gross
    return gross * (10_000 - fee_bps) // 10_000


def causal_features(chain, position, launch_creator):
    history = chain[:position + 1]
    external = []
    creator_buys = 0
    creator_sells = 0
    for row in history:
        wallet = row.get("user")
        amount = as_int(row.get("sol_amount")) or 0
        is_buy = bool(row.get("is_buy"))
        is_launch_creator = bool(launch_creator and wallet == launch_creator)
        event_creator = row.get("trade_event_creator") or row.get("creator")
        is_event_creator = bool(wallet and event_creator and wallet == event_creator)
        if is_launch_creator:
            if is_buy:
                creator_buys += amount
            else:
                creator_sells += amount
        if wallet and not is_launch_creator and not is_event_creator:
            external.append((wallet, amount, is_buy))
    buyer_amounts = defaultdict(int)
    buy_amount = 0
    sell_amount = 0
    for wallet, amount, is_buy in external:
        if is_buy:
            buyer_amounts[wallet] += amount
            buy_amount += amount
        else:
            sell_amount += amount
    recent = external[-5:]
    recent_net = sum(amount if is_buy else -amount
                     for _, amount, is_buy in recent)
    recent_buy_count = sum(1 for _, _, is_buy in recent if is_buy)
    recent_sell_count = sum(1 for _, _, is_buy in recent if not is_buy)
    recent_external_count = len(recent)
    x, y = chain[position]["_post_state"]
    first_x, first_y = chain[0]["_pre_state"]
    spot_change = ((x / y) / (first_x / first_y) - 1.0
                   if min(x, y, first_x, first_y) > 0 else None)
    total_buyer_amount = sum(buyer_amounts.values())
    return {
        "external_buy_sol": buy_amount / LAMPORTS,
        "external_sell_sol": sell_amount / LAMPORTS,
        "external_net_sol": (buy_amount - sell_amount) / LAMPORTS,
        "unique_external_buyers": len(buyer_amounts),
        "top_buyer_share": (max(buyer_amounts.values(), default=0) / total_buyer_amount
                            if total_buyer_amount else 0.0),
        "recent_5_event_external_net_sol": recent_net / LAMPORTS,
        "recent_5_event_external_buy_count": recent_buy_count,
        "recent_5_event_external_sell_count": recent_sell_count,
        "recent_5_event_external_count": recent_external_count,
        "launch_creator_net_sell_sol": (creator_sells - creator_buys) / LAMPORTS,
        "reserve_spot_price_change": spot_change,
        "chain_events_seen": position + 1,
        "external_wallets": sorted({wallet for wallet, _, _ in external}),
    }


def build_dataset(components, launch_metadata, output_dir,
                  stake_lamports=DEFAULT_STAKE_LAMPORTS, session_id="run13",
                  session_index=13):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    decisions_path = output_dir / "decision_examples.jsonl"
    states_path = output_dir / "chain_states.jsonl"
    summary = {
        "decision_examples": 0, "resolved_decisions": 0,
        "unresolved_decisions": 0, "chain_states": 0,
        "future_successor_pairs": 0, "missing_entry_fee": 0,
        "missing_creator_identity": 0, "missing_future_fee_states": 0,
    }
    with decisions_path.open("w", encoding="utf-8") as decisions, \
         states_path.open("w", encoding="utf-8") as states:
        for component_id, chain in components:
            mint = chain[0].get("mint")
            metadata = launch_metadata.get(mint, {})
            launch_creator = metadata.get("creator_arg")
            for position, event in enumerate(chain):
                x, y = event["_post_state"]
                fee = event_fee_bps(event)
                gross_tokens = buy_tokens(stake_lamports, x, y)
                fee_adjusted_tokens = (buy_tokens(stake_lamports, x, y, fee)
                                       if fee is not None else None)
                state_id = f"{component_id}:{position}"
                state_record = {
                    "schema_version": STATE_SCHEMA,
                    "state_id": state_id,
                    "chain_component_id": component_id,
                    "chain_position": position,
                    "mint": mint,
                    "slot": as_int(event.get("slot")),
                    "signature": event.get("signature"),
                    "instruction_index": as_int(event.get("instruction_index")),
                    "inner_instruction_index": as_int(event.get("inner_instruction_index")),
                    "post_virtual_sol_reserves": x,
                    "post_virtual_token_reserves": y,
                    "fee_bps": fee,
                }
                states.write(json.dumps(state_record, separators=(",", ":")) + "\n")
                future_count = len(chain) - position - 1
                decision_id = (
                    f"{component_id}:{position}:{event.get('signature')}:"
                    f"{event.get('instruction_index')}:{event.get('inner_instruction_index')}")
                feature_values = causal_features(chain, position, launch_creator)
                external_wallets = feature_values.pop("external_wallets")
                decision = {
                    "schema_version": EXAMPLE_SCHEMA,
                    "session_id": session_id,
                    "session_index": session_index,
                    "mint": mint,
                    "decision_id": decision_id,
                    "as_of_chain_component_id": component_id,
                    "as_of_chain_position": position,
                    "as_of_slot": as_int(event.get("slot")),
                    "as_of_signature": event.get("signature"),
                    "as_of_instruction_index": as_int(event.get("instruction_index")),
                    "as_of_inner_instruction_index": as_int(event.get("inner_instruction_index")),
                    "feature_basis": "exact_linear_reserve_chain_order",
                    "feature_schema_version": 1,
                    "features": feature_values,
                    "external_wallets": external_wallets,
                    "launch_creator": launch_creator,
                    "entry_fee_bps": fee,
                    "stake_lamports": stake_lamports,
                    "entry_state_post_reserves": [x, y],
                    "gross_entry_token_quote": gross_tokens,
                    "fee_adjusted_entry_token_quote": fee_adjusted_tokens,
                    "label_status": "resolved" if future_count else "unresolved",
                    "future_path_ref": {
                        "chain_component_id": component_id,
                        "first_position_exclusive": position,
                        "last_position_inclusive": len(chain) - 1,
                        "state_count": future_count,
                    },
                    "quote_model": "constant_product_reserve_quote_proxy",
                    "limitations": [
                        "Observed exact reserve-chain order only; not global transaction ordering.",
                        "Reserve quote is a constant-product approximation, not an official SDK quote or signed fill.",
                        "Gross labels exclude protocol/creator fees, network fees, slippage haircuts and delay adverse selection.",
                        "Fee-only net labels require both entry and future-state fee schedules; missing fees remain unresolved.",
                        "All observed future successors are retained; there is no maximum holding-time cutoff.",
                    ],
                }
                decisions.write(json.dumps(decision, separators=(",", ":")) + "\n")
                summary["decision_examples"] += 1
                summary["chain_states"] += 1
                summary["future_successor_pairs"] += future_count
                if future_count:
                    summary["resolved_decisions"] += 1
                else:
                    summary["unresolved_decisions"] += 1
                if fee is None:
                    summary["missing_entry_fee"] += 1
                if not launch_creator:
                    summary["missing_creator_identity"] += 1
                summary["missing_future_fee_states"] += sum(
                    1 for future in chain[position + 1:]
                    if event_fee_bps(future) is None)
    summary.update({
        "decision_examples_path": str(decisions_path),
        "chain_states_path": str(states_path),
        "stake_lamports": stake_lamports,
        "session_id": session_id,
        "session_index": session_index,
    })
    (output_dir / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def evaluate_future_state(decision, future_state):
    """Calculate gross and fee-only net quote outcomes for one referenced successor."""
    if decision.get("as_of_chain_component_id") != future_state.get("chain_component_id"):
        return {"status": "abstain", "reason": "cross_component_state"}
    future_position = as_int(future_state.get("chain_position"))
    decision_position = as_int(decision.get("as_of_chain_position"))
    future_ref = decision.get("future_path_ref") or {}
    last_position = as_int(future_ref.get("last_position_inclusive"))
    if (future_position is None or decision_position is None
            or future_position <= decision_position
            or (last_position is not None and future_position > last_position)):
        return {"status": "abstain", "reason": "not_a_future_successor"}
    x, y = decision["entry_state_post_reserves"]
    fx = as_int(future_state.get("post_virtual_sol_reserves"))
    fy = as_int(future_state.get("post_virtual_token_reserves"))
    gross_tokens = as_int(decision.get("gross_entry_token_quote"))
    gross_out = sell_lamports(gross_tokens, fx, fy) if gross_tokens else None
    stake = as_int(decision.get("stake_lamports"))
    gross_bps = ((gross_out - stake) * 10_000 / stake
                 if gross_out is not None and stake else None)
    entry_fee = as_int(decision.get("entry_fee_bps"))
    exit_fee = as_int(future_state.get("fee_bps"))
    fee_tokens = as_int(decision.get("fee_adjusted_entry_token_quote"))
    net_out = (sell_lamports(fee_tokens, fx, fy, exit_fee)
               if fee_tokens and entry_fee is not None and exit_fee is not None else None)
    net_bps = ((net_out - stake) * 10_000 / stake
               if net_out is not None and stake else None)
    return {
        "status": "resolved" if gross_bps is not None else "unresolved",
        "gross_edge_bps": gross_bps,
        "fee_only_net_edge_bps": net_bps,
        "fee_only_net_status": "resolved" if net_bps is not None else "unresolved",
        "entry_fee_bps": entry_fee,
        "exit_fee_bps": exit_fee,
        "future_chain_position": future_state["chain_position"],
        "future_slot": future_state.get("slot"),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--trade-events", required=True, type=Path)
    parser.add_argument("--launches", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--stake-lamports", type=int, default=DEFAULT_STAKE_LAMPORTS)
    parser.add_argument("--session-id", default="run13")
    parser.add_argument("--session-index", type=int, default=13)
    args = parser.parse_args()
    events, conflicts, input_coverage = load_events(args.trade_events)
    components, chain_coverage = reconstruct_linear_components(events)
    metadata = load_launch_metadata(args.launches)
    summary = build_dataset(
        components, metadata, args.output_dir, args.stake_lamports,
        args.session_id, args.session_index)
    summary["input_coverage"] = input_coverage
    summary["chain_coverage"] = chain_coverage
    summary["duplicate_conflicts"] = len(conflicts)
    summary["input_unique_events"] = len(events)
    (args.output_dir / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
