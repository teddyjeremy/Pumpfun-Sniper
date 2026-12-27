#!/usr/bin/env python3
"""Audit creator/external/ambiguous identity attribution in v3/v5 trigger windows."""
import argparse
import importlib.util
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

BASE_PATH = Path(__file__).with_name("strict-chain-curve-replay.py")
SPEC = importlib.util.spec_from_file_location("strict_chain_curve_replay", BASE_PATH)
BASE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BASE)


def classify_window(events, raw_by_line, candidate_creator_wallets=None, launch_creator_wallet=None):
    """Compare legacy, row-level and component-filtered external-flow attribution."""
    candidate_creator_wallets = {str(x) for x in (candidate_creator_wallets or set())}
    totals = {
        "event_count": 0, "buy_count": 0, "sell_count": 0,
        "creator_buy_count": 0, "creator_sell_count": 0,
        "creator_identity_variant_buy_count": 0, "creator_identity_variant_sell_count": 0,
        "confirmed_external_buy_count": 0, "confirmed_external_sell_count": 0,
        "ambiguous_creator_buy_count": 0, "ambiguous_creator_sell_count": 0,
        "unattributed_buy_count": 0, "unattributed_sell_count": 0,
        "creator_buy_lamports": 0, "creator_sell_lamports": 0,
        "creator_identity_variant_buy_lamports": 0, "creator_identity_variant_sell_lamports": 0,
        "confirmed_external_buy_lamports": 0, "confirmed_external_sell_lamports": 0,
        "ambiguous_creator_buy_lamports": 0, "ambiguous_creator_sell_lamports": 0,
        "unattributed_buy_lamports": 0, "unattributed_sell_lamports": 0,
        "legacy_external_flow_net_lamports": 0, "legacy_external_sell_count": 0,
        "confirmed_external_flow_net_lamports": 0, "row_level_external_sell_count": 0,
        "candidate_filtered_external_flow_net_lamports": 0,
        "candidate_filtered_external_sell_count": 0,
        "launch_creator_sell_count": 0,
        "launch_creator_sell_lamports": 0,
        "launch_external_flow_net_lamports": 0,
        "launch_external_sell_count": 0,
    }
    candidate_seller_volumes = defaultdict(int)
    row_level_seller_volumes = defaultdict(int)
    canonical_seller_volumes = defaultdict(int)
    creators = set()
    event_rows = []
    missing_raw = 0
    for event in events:
        totals["event_count"] += 1
        raw = raw_by_line.get(int(event.get("input_line", -1)))
        if raw is None:
            missing_raw += 1
            continue
        user, creator = raw.get("user"), raw.get("creator")
        try:
            amount = int(raw.get("sol_amount", 0))
        except (TypeError, ValueError):
            amount = 0
        is_buy = bool(raw.get("is_buy"))
        side = "buy" if is_buy else "sell"
        totals[f"{side}_count"] += 1
        if creator:
            creators.add(str(creator))

        # Exact legacy behavior: a present user differing from the row creator
        # is external, including rows whose creator field is missing.
        if user and user != creator:
            totals["legacy_external_flow_net_lamports"] += amount if is_buy else -amount
            if not is_buy:
                totals["legacy_external_sell_count"] += 1

        row_external = bool(user and creator and user != creator)
        launch_creator_is_creator = bool(
            user and launch_creator_wallet and str(user) == str(launch_creator_wallet))
        launch_creator_is_external = bool(
            user and launch_creator_wallet and str(user) != str(launch_creator_wallet))
        if launch_creator_is_creator and not is_buy:
            totals["launch_creator_sell_count"] += 1
            totals["launch_creator_sell_lamports"] += amount
        if launch_creator_is_external:
            totals["launch_external_flow_net_lamports"] += amount if is_buy else -amount
            if not is_buy:
                totals["launch_external_sell_count"] += 1
                canonical_seller_volumes[str(user)] += amount

        if not user:
            category = "unattributed"
        elif creator and str(user) == str(creator):
            category = "creator"
        elif launch_creator_is_creator or str(user) in candidate_creator_wallets:
            category = "creator_identity_variant"
        elif not creator:
            category = "ambiguous_creator"
        else:
            category = "confirmed_external"

        totals[f"{category}_{side}_count"] += 1
        totals[f"{category}_{side}_lamports"] += amount
        if row_external:
            totals["confirmed_external_flow_net_lamports"] += amount if is_buy else -amount
            if not is_buy:
                totals["row_level_external_sell_count"] += 1
                row_level_seller_volumes[str(user)] += amount
        if category == "confirmed_external":
            totals["candidate_filtered_external_flow_net_lamports"] += amount if is_buy else -amount
            if not is_buy:
                totals["candidate_filtered_external_sell_count"] += 1
                candidate_seller_volumes[str(user)] += amount
        event_rows.append({
            "input_line": int(event.get("input_line", -1)),
            "user": user, "creator": creator,
            "side": side, "sol_amount_lamports": amount,
            "identity_classification": category,
            "row_level_external": row_external,
            "candidate_creator_wallet": bool(user and str(user) in candidate_creator_wallets),
        })

    def seller_stats(volumes):
        total = sum(volumes.values())
        sorted_sellers = sorted(volumes.items(), key=lambda x: x[1], reverse=True)
        return {
            "unique_sellers": len(volumes),
            "repeat_sellers": sum(1 for _, n in volumes.items() if n > 1),
            "top_seller_share": sorted_sellers[0][1] / total if total else None,
            "sell_volume_lamports": total,
        }

    candidate_seller_stats = seller_stats(candidate_seller_volumes)
    row_level_seller_stats = seller_stats(row_level_seller_volumes)
    canonical_seller_stats = seller_stats(canonical_seller_volumes)
    return {
        **totals,
        "missing_raw_event_count": missing_raw,
        "creator_identity_variant_count": len(creators),
        "creator_identities": sorted(creators),
        "candidate_creator_wallets": sorted(candidate_creator_wallets),
        "launch_creator_wallet": launch_creator_wallet,
        "event_rows": event_rows,
        "candidate_filtered_external_seller_stats": candidate_seller_stats,
        "row_level_external_seller_stats": row_level_seller_stats,
        "launch_external_seller_stats": canonical_seller_stats,
        "legacy_flow_flag": (
            totals["legacy_external_flow_net_lamports"] <= 0
            and totals["legacy_external_sell_count"] >= 2),
        "confirmed_external_flow_flag": (
            totals["confirmed_external_flow_net_lamports"] <= 0
            and totals["row_level_external_sell_count"] >= 2),
        "candidate_filtered_flow_flag": (
            totals["candidate_filtered_external_flow_net_lamports"] <= 0
            and totals["candidate_filtered_external_sell_count"] >= 2),
        "launch_creator_flow_flag": (
            launch_creator_wallet is not None
            and totals["launch_external_flow_net_lamports"] <= 0
            and totals["launch_external_sell_count"] >= 2),
        "ambiguous_creator_sell_event_share_of_all_sell_events": (
            totals["ambiguous_creator_sell_count"] / totals["sell_count"]
            if totals["sell_count"] else None),
    }

def build_launch_creator_map(raw_by_line):
    """Use the creator field on the earliest observed create TradeEvent per mint."""
    create_rows = []
    for input_line, raw in raw_by_line.items():
        classification = raw.get("classification") or []
        if raw.get("is_create_transaction") or "create" in classification:
            mint, creator = raw.get("mint"), raw.get("creator")
            if mint and creator:
                slot = raw.get("slot")
                create_rows.append((
                    int(slot) if slot is not None else 2**63 - 1,
                    int(input_line), str(mint), str(creator),
                ))
    result = {}
    for _, _, mint, creator in sorted(create_rows):
        result.setdefault(mint, creator)
    return result


def creator_wallets_observed(chain_prefix, raw_by_line):
    """Return creator identities observed no later than this trigger prefix."""
    wallets = set()
    for event in chain_prefix:
        raw = raw_by_line.get(int(event.get("input_line", -1)))
        if raw and raw.get("creator"):
            wallets.add(str(raw["creator"]))
    return wallets


def component_identity_audit(chain, raw_by_line):
    creator_counts = Counter()
    creator_sells = Counter()
    creator_sequence = []
    creator_positions = defaultdict(list)
    mint_counts = Counter()
    missing_creator = 0
    missing_raw = 0
    mapped = 0
    mapped_rows = []
    for event in chain:
        raw = raw_by_line.get(int(event.get("input_line", -1)))
        if raw is None:
            missing_raw += 1
            continue
        mapped += 1
        mapped_rows.append((int(event.get("input_line", -1)), raw))
        creator = raw.get("creator")
        if creator:
            creator_key = str(creator)
            creator_counts[creator_key] += 1
            creator_sequence.append((len(creator_sequence), creator_key, raw.get("slot"), int(event.get("input_line", -1))))
            creator_positions[creator_key].append({
                "slot": raw.get("slot"), "input_line": int(event.get("input_line", -1)),
                "event_index": len(creator_sequence) - 1,
            })
        else:
            missing_creator += 1
        if raw.get("mint"):
            mint_counts[str(raw["mint"])] += 1
        if creator and raw.get("user") == creator and not raw.get("is_buy"):
            creator_sells[str(creator)] += 1

    known_creator_wallets = set(creator_counts)
    creator_wallet_user_events = 0
    creator_wallet_mismatch_external_events = 0
    creator_wallet_mismatch_external_sells = 0
    creator_wallet_mismatch_rows = []
    creator_wallets_seen_as_users = Counter()
    for _, raw in mapped_rows:
        user, creator = raw.get("user"), raw.get("creator")
        if user is None or str(user) not in known_creator_wallets:
            continue
        creator_wallet_user_events += 1
        creator_wallets_seen_as_users[str(user)] += 1
        if str(user) != str(creator):
            creator_wallet_mismatch_external_events += 1
            if not raw.get("is_buy"):
                creator_wallet_mismatch_external_sells += 1
            creator_wallet_mismatch_rows.append({
                "user": str(user), "event_creator": str(creator) if creator else None,
                "is_buy": bool(raw.get("is_buy")),
                "mint": raw.get("mint"),
                "sol_amount_lamports": int(raw.get("sol_amount", 0) or 0),
            })
    majority_creator = (
        max(creator_counts.items(), key=lambda item: item[1])[0]
        if creator_counts else None
    )
    creator_runs = []
    for _, creator_key, slot, input_line in creator_sequence:
        if not creator_runs or creator_runs[-1]["creator"] != creator_key:
            creator_runs.append({
                "creator": creator_key, "start_slot": slot, "end_slot": slot,
                "start_input_line": input_line, "end_input_line": input_line,
                "event_count": 1,
            })
        else:
            creator_runs[-1]["end_slot"] = slot
            creator_runs[-1]["end_input_line"] = input_line
            creator_runs[-1]["event_count"] += 1
    first_creator = creator_sequence[0][1] if creator_sequence else None
    variant_rows = []
    for input_line, raw in mapped_rows:
        creator = str(raw["creator"]) if raw.get("creator") else None
        if creator is not None and creator != majority_creator:
            variant_rows.append({
                "input_line": input_line,
                "user": raw.get("user"),
                "creator": creator,
                "is_buy": bool(raw.get("is_buy")),
                "sol_amount_lamports": int(raw.get("sol_amount", 0) or 0),
                "mint": raw.get("mint"),
                "signature": raw.get("signature"),
                "slot": raw.get("slot"),
                "transaction_index": raw.get("transaction_index", raw.get("tx_index")),
                "source": raw.get("source"),
                "event_type": raw.get("event_type", raw.get("type")),
            })
    return {
        "component_event_count": len(chain),
        "mapped_raw_event_count": mapped,
        "missing_raw_event_count": missing_raw,
        "missing_creator_event_count": missing_creator,
        "creator_identity_variant_count": len(creator_counts),
        "majority_creator_field_value": majority_creator,
        "first_creator_field_value": first_creator,
        "first_creator_is_majority": first_creator == majority_creator if first_creator else None,
        "creator_identity_transition_count": max(0, len(creator_runs) - 1),
        "creator_identity_ordered_runs": creator_runs,
        "creator_identity_slot_ranges": {
            key: {
                "first_seen_slot": min(
                    (x["slot"] for x in positions if x["slot"] is not None), default=None),
                "last_seen_slot": max(
                    (x["slot"] for x in positions if x["slot"] is not None), default=None),
                "first_event_index": min(x["event_index"] for x in positions),
                "last_event_index": max(x["event_index"] for x in positions),
                "event_count": len(positions),
            }
            for key, positions in creator_positions.items()
        },
        "majority_creator_field_event_share": (
            creator_counts[majority_creator] / sum(creator_counts.values())
            if majority_creator is not None and sum(creator_counts.values()) else None),
        "creator_identity_variant_event_rows": variant_rows,
        "creator_identity_event_counts": dict(sorted(creator_counts.items())),
        "creator_sell_counts_by_identity": dict(sorted(creator_sells.items())),
        "creator_wallets_seen_as_users": dict(sorted(creator_wallets_seen_as_users.items())),
        "creator_wallet_user_event_count": creator_wallet_user_events,
        "creator_wallet_mismatch_external_event_count": creator_wallet_mismatch_external_events,
        "creator_wallet_mismatch_external_sell_count": creator_wallet_mismatch_external_sells,
        "creator_wallet_mismatch_external_rows": creator_wallet_mismatch_rows,
        "mint_variant_count": len(mint_counts),
        "mint_event_counts": dict(sorted(mint_counts.items())),
    }


def load_chain_maps(path):
    by_line = {}
    for _, component in BASE.read_jsonl(path):
        if component.get("status") != "linear":
            continue
        events = component.get("events") or []
        for index, event in enumerate(events):
            by_line[int(event["input_line"])] = (component["component_id"], index, events)
    return by_line


def summarize(rows):
    triggered = [r for r in rows if r.get("trigger_index") is not None]
    windows = [r["flow_attribution"] for r in triggered if r.get("flow_attribution")]
    valid = [w for w in windows if w.get("missing_raw_event_count", 0) == 0]
    return {
        "triggered_trades": len(triggered),
        "triggered_trades_with_launch_creator_identity": sum(bool(r.get("launch_creator_wallet")) for r in triggered),
        "triggered_trades_without_launch_creator_identity": sum(not r.get("launch_creator_wallet") for r in triggered),
        "windows_reconstructed": len(windows),
        "windows_with_missing_raw_events": sum(w.get("missing_raw_event_count", 0) > 0 for w in windows),
        "legacy_flow_flag_count": sum(w["legacy_flow_flag"] for w in valid),
        "row_level_confirmed_external_flow_flag_count": sum(w["confirmed_external_flow_flag"] for w in valid),
        "candidate_filtered_external_flow_flag_count": sum(w["candidate_filtered_flow_flag"] for w in valid),
        "launch_creator_external_flow_flag_count": sum(w["launch_creator_flow_flag"] for w in valid),
        "row_level_flag_not_launch_creator_count": sum(
            w["confirmed_external_flow_flag"] and not w["launch_creator_flow_flag"] for w in valid),
        "candidate_filtered_flag_not_launch_creator_count": sum(
            w["candidate_filtered_flow_flag"] and not w["launch_creator_flow_flag"] for w in valid),
        "legacy_flag_not_row_level_confirmed_count": sum(
            w["legacy_flow_flag"] and not w["confirmed_external_flow_flag"] for w in valid),
        "row_level_flag_not_candidate_filtered_count": sum(
            w["confirmed_external_flow_flag"] and not w["candidate_filtered_flow_flag"] for w in valid),
        "legacy_flag_not_candidate_filtered_count": sum(
            w["legacy_flow_flag"] and not w["candidate_filtered_flow_flag"] for w in valid),
        "windows_with_ambiguous_creator_events": sum(
            w["ambiguous_creator_buy_count"] + w["ambiguous_creator_sell_count"] > 0 for w in valid),
        "windows_with_creator_sells": sum(w["creator_sell_count"] > 0 for w in valid),
        "windows_with_creator_identity_variant_sells": sum(
            w["creator_identity_variant_sell_count"] > 0 for w in valid),
        "windows_with_multiple_creator_identities": sum(w["creator_identity_variant_count"] > 1 for w in valid),
        "triggered_trades_in_multi_creator_components": sum(
            (r.get("component_creator_identity_variant_count") or 0) > 1 for r in triggered),
        "triggered_trades_in_components_with_creator_wallet_mismatch_sells": sum(
            (r.get("component_creator_wallet_mismatch_external_sell_count") or 0) > 0 for r in triggered),
        "total_ambiguous_creator_sells": sum(w["ambiguous_creator_sell_count"] for w in valid),
        "total_creator_sells": sum(w["creator_sell_count"] for w in valid),
        "total_creator_identity_variant_sells": sum(w["creator_identity_variant_sell_count"] for w in valid),
        "total_row_level_external_sells": sum(w["row_level_external_sell_count"] for w in valid),
        "total_candidate_filtered_external_sells": sum(w["candidate_filtered_external_sell_count"] for w in valid),
        "total_launch_creator_sells": sum(w["launch_creator_sell_count"] for w in valid),
        "total_launch_external_sells": sum(w["launch_external_sell_count"] for w in valid),
        "windows_with_launch_creator_sells": sum(w["launch_creator_sell_count"] > 0 for w in valid),
        "median_ambiguous_creator_sell_event_share": statistics.median(
            [w["ambiguous_creator_sell_event_share_of_all_sell_events"] for w in valid
             if w["ambiguous_creator_sell_event_share_of_all_sell_events"] is not None]) if any(
                 w["ambiguous_creator_sell_event_share_of_all_sell_events"] is not None for w in valid) else None,
        "median_candidate_filtered_external_unique_sellers": statistics.median(
            [w["candidate_filtered_external_seller_stats"]["unique_sellers"] for w in valid]) if valid else None,
        "median_candidate_filtered_repeat_external_sellers": statistics.median(
            [w["candidate_filtered_external_seller_stats"]["repeat_sellers"] for w in valid]) if valid else None,
        "median_candidate_filtered_top_external_seller_share": statistics.median(
            [w["candidate_filtered_external_seller_stats"]["top_seller_share"] for w in valid
             if w["candidate_filtered_external_seller_stats"]["top_seller_share"] is not None]) if any(
                 w["candidate_filtered_external_seller_stats"]["top_seller_share"] is not None for w in valid) else None,
        "median_launch_external_unique_sellers": statistics.median(
            [w["launch_external_seller_stats"]["unique_sellers"] for w in valid]) if valid else None,
        "median_launch_external_top_seller_share": statistics.median(
            [w["launch_external_seller_stats"]["top_seller_share"] for w in valid
             if w["launch_external_seller_stats"]["top_seller_share"] is not None]) if any(
                 w["launch_external_seller_stats"]["top_seller_share"] is not None for w in valid) else None,
    }

def build_audit(payload, raw_path, chain_path):
    # Preserve every original line number; filtering through load_raw would
    # drop events that still appear in a reconstructed reserve component.
    raw_by_line = {int(line): row for line, row in BASE.read_jsonl(raw_path)}
    launch_creator_by_mint = build_launch_creator_map(raw_by_line)
    chain_maps = load_chain_maps(chain_path)
    policies = {}
    component_identities = {}
    for policy in ("adaptive_combined_v3", "adaptive_combined_v5_fee_independent", "adaptive_combined_v6_launch_creator_aware"): 
        details = []
        for trade in payload["policies"][policy]["trades"]:
            trigger = trade.get("trigger") or {}
            trigger_index = trigger.get("trigger_index")
            entry_line = int(trade["entry_source_line"])
            chain_info = chain_maps.get(entry_line)
            attribution = None
            component_id = None
            if trigger_index is not None and chain_info is not None:
                component_id, entry_pos, chain = chain_info
                if component_id not in component_identities:
                    component_identities[component_id] = component_identity_audit(chain, raw_by_line)
                trigger_index = int(trigger_index)
                trigger_prefix = chain[:trigger_index + 1]
                window = chain[max(entry_pos + 1, trigger_index - 4):trigger_index + 1]
                candidate_creator_wallets = creator_wallets_observed(trigger_prefix, raw_by_line)
                launch_creator_wallet = launch_creator_by_mint.get(str(trade["mint"]))
                if launch_creator_wallet:
                    candidate_creator_wallets.add(launch_creator_wallet)
                attribution = classify_window(
                    window, raw_by_line, candidate_creator_wallets, launch_creator_wallet)
            details.append({
                "mint": trade["mint"], "entry_source_line": entry_line,
                "entry_slot": trade["entry_slot"], "status": trade.get("status"),
                "reason": trade.get("reason"),
                "trigger_index": trigger_index,
                "trigger_slot": trigger.get("trigger_slot"),
                "launch_creator_wallet": (
                    launch_creator_by_mint.get(str(trade["mint"]))
                    if trigger_index is not None else None),
                "component_id": component_id,
                "launch_creator_wallet": launch_creator_by_mint.get(str(trade["mint"])),
                "component_first_creator_matches_launch_creator": (
                    component_identities.get(component_id, {}).get("first_creator_field_value")
                    == launch_creator_by_mint.get(str(trade["mint"]))
                    if component_id is not None and launch_creator_by_mint.get(str(trade["mint"])) else None),
                "component_creator_identity_variant_count": (
                    component_identities.get(component_id, {}).get("creator_identity_variant_count")
                    if component_id is not None else None),
                "component_creator_wallet_mismatch_external_sell_count": (
                    component_identities.get(component_id, {}).get("creator_wallet_mismatch_external_sell_count")
                    if component_id is not None else None),
                "creator_wallets_observed_by_trigger_count": (
                    len(candidate_creator_wallets) if trigger_index is not None and chain_info is not None else None),
                "policy_flow_net_lamports": (
                    (trade.get("adaptive_state_history") or [{}])[-1].get(
                        "external_flow_net_lamports_last_5")),
                "policy_external_sell_count": (
                    (trade.get("adaptive_state_history") or [{}])[-1].get(
                        "external_sell_count_last_5")),
                "flow_attribution": attribution,
            })
        policies[policy] = {"summary": summarize(details), "trades": details}

    v3 = {(r["mint"], r["entry_source_line"]): r for r in policies["adaptive_combined_v3"]["trades"]}
    v5 = {(r["mint"], r["entry_source_line"]): r for r in policies["adaptive_combined_v5_fee_independent"]["trades"]}
    matched = []
    for key in sorted(set(v3) & set(v5)):
        a, b = v3[key], v5[key]
        fa, fb = a.get("flow_attribution") or {}, b.get("flow_attribution") or {}
        matched.append({
            "mint": key[0], "entry_source_line": key[1], "entry_slot": a["entry_slot"],
            "v3_reason": a["reason"], "v5_reason": b["reason"],
            "v3_legacy_flow_flag": fa.get("legacy_flow_flag"),
            "v5_legacy_flow_flag": fb.get("legacy_flow_flag"),
            "v3_confirmed_external_flow_flag": fa.get("confirmed_external_flow_flag"),
            "v5_confirmed_external_flow_flag": fb.get("confirmed_external_flow_flag"),
            "v3_candidate_filtered_flow_flag": fa.get("candidate_filtered_flow_flag"),
            "v5_candidate_filtered_flow_flag": fb.get("candidate_filtered_flow_flag"),
            "v3_launch_creator_flow_flag": fa.get("launch_creator_flow_flag"),
            "v5_launch_creator_flow_flag": fb.get("launch_creator_flow_flag"),
            "v3_launch_creator_sells": fa.get("launch_creator_sell_count"),
            "v5_launch_creator_sells": fb.get("launch_creator_sell_count"),
            "v3_ambiguous_creator_sells": fa.get("ambiguous_creator_sell_count"),
            "v5_ambiguous_creator_sells": fb.get("ambiguous_creator_sell_count"),
            "v3_creator_identity_variant_sells": fa.get("creator_identity_variant_sell_count"),
            "v5_creator_identity_variant_sells": fb.get("creator_identity_variant_sell_count"),
            "v3_component_creator_mismatch_sells": a.get("component_creator_wallet_mismatch_external_sell_count"),
            "v5_component_creator_mismatch_sells": b.get("component_creator_wallet_mismatch_external_sell_count"),
            "v3_creator_sells": fa.get("creator_sell_count"),
            "v5_creator_sells": fb.get("creator_sell_count"),
        })
    return {
        "metadata": {
            "research_only": True,
            "legacy_classifier": "user exists and user != creator is counted as external; missing creator is therefore implicitly external",
            "confirmed_external_classifier": "user and creator both present and user != creator",
            "creator_classifier": "user equals the TradeEvent creator field",
            "creator_identity_variant_classifier": "user equals the launch creator or a creator identity observed in the component prefix through the trigger, but differs from the current row creator",
            "launch_creator_source": "creator field on the earliest raw create TradeEvent for the mint; no future trade rows are used",
            "launch_creator_mints_with_create_event": len(launch_creator_by_mint),
            "ambiguous_classifier": "user present but creator missing and no creator identity match is available",
            "unattributed_classifier": "user missing",
            "window": "last five post-entry events ending at the policy trigger event",
            "limitations": [
                "the launch creator is anchored to the earliest create TradeEvent; later creator updates are retained as separate observed identities",
                "creator-field updates may be legitimate and are not, by themselves, proof of common control",
                "multiple creator IDs in a five-event window are flagged but not reconciled",
                "wallet addresses are observable pseudonyms, not proof of distinct beneficial owners",
                "flow windows are sampled at different trigger times under v3 and v5",
            ],
        },
        "policies": policies,
        "component_identity_audits": component_identities,
        "matched_entries": {"count": len(matched), "rows": matched},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--shadow", required=True)
    parser.add_argument("--trade-events", required=True)
    parser.add_argument("--reserve-chains", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    payload = json.loads(Path(args.shadow).read_text())
    result = build_audit(payload, args.trade_events, args.reserve_chains)
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v["summary"] for k, v in result["policies"].items()}, indent=2))


if __name__ == "__main__":
    main()
