#!/usr/bin/env python3
"""Decode token-account inventory snapshots as diagnostics, never as circulating supply.

The RPC inventory is useful for identifying token-account owners and raw balances.
It is not independently proven complete, and token-account owner is not the same
as beneficial owner. Therefore this adapter cannot emit a distribution PASS or
a circulating-supply estimate.
"""
from __future__ import annotations
import argparse, base64, json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from analysis.security_fixture_decoder import decode_token_account


def read_jsonl(path):
    p = Path(path)
    if not p.exists():
        return []
    rows = []
    for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{n}: invalid JSON: {exc}") from exc
    return rows


def epoch(value):
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return None
        return dt.timestamp()
    except ValueError:
        return None


def decode_inventory_account(row):
    encoded = row.get("data_base64")
    if not isinstance(encoded, str):
        return None
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, TypeError):
        return None
    decoded = decode_token_account({
        "owner": row.get("account_program_owner"),
        "data": [encoded, "base64"],
        "space": row.get("data_length", len(raw)),
    })
    if decoded.get("status") not in {"decoded_base_only", "decoded"}:
        return None
    try:
        amount = int(decoded["amount_raw"])
    except (KeyError, TypeError, ValueError):
        return None
    return {
        "token_account": row.get("address"),
        "token_program": row.get("token_program"),
        "account_program_owner": row.get("account_program_owner"),
        "token_owner": decoded.get("token_owner"),
        "amount_raw": str(amount),
        "delegate_state": decoded.get("delegate", {}).get("state") if isinstance(decoded.get("delegate"), dict) else None,
        "close_authority_state": decoded.get("close_authority", {}).get("state") if isinstance(decoded.get("close_authority"), dict) else None,
        "data_length": len(raw),
    }


def apply_asof_account_updates(snapshot, updates, decision_at, decision_slot):
    """Apply the latest observed account notification before the decision boundary.

    This only updates accounts discovered in the initial inventory. It cannot
    discover later-created token accounts or prove notification completeness.
    """
    by_account = defaultdict(list)
    for row in updates:
        if row.get("mint") != snapshot.get("mint") or row.get("role") != "holder_token_account":
            continue
        account = row.get("account")
        received = epoch(row.get("received_at"))
        slot = row.get("context_slot", row.get("slot"))
        if not isinstance(account, str) or received is None or received > decision_at:
            continue
        snapshot_slot = snapshot.get("rpc_context_slot")
        if (not isinstance(slot, int) or isinstance(slot, bool) or slot > decision_slot
                or not isinstance(snapshot_slot, int) or slot < snapshot_slot):
            continue
        by_account[account].append(row)

    accounts = {x.get("address"): dict(x) for x in snapshot.get("accounts", [])
                if isinstance(x, dict) and isinstance(x.get("address"), str)}
    applied, ambiguous, missing = 0, 0, 0
    for address, rows in by_account.items():
        rows.sort(key=lambda x: (x.get("context_slot", x.get("slot")), epoch(x.get("received_at"))))
        latest_slot = rows[-1].get("context_slot", rows[-1].get("slot"))
        same_slot = [x for x in rows if x.get("context_slot", x.get("slot")) == latest_slot]
        fingerprints = {
            json.dumps(x.get("value"), sort_keys=True, separators=(",", ":"))
            for x in same_slot
        }
        if len(fingerprints) > 1:
            ambiguous += 1
            continue
        update = same_slot[-1]
        value = update.get("value")
        if update.get("status") != "present" or not isinstance(value, dict):
            missing += 1
            continue
        data = value.get("data_base64")
        if not isinstance(data, str):
            ambiguous += 1
            continue
        accounts[address] = {
            "address": address,
            "token_program": "token-2022" if value.get("owner") == "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb" else "spl_token",
            "account_program_owner": value.get("owner"),
            "lamports": value.get("lamports"),
            "data_base64": data,
            "data_length": len(base64.b64decode(data)),
            "update_context_slot": latest_slot,
            "update_received_at": update.get("received_at"),
        }
        applied += 1
    return list(accounts.values()), {
        "account_updates_applied": applied,
        "account_updates_ambiguous": ambiguous,
        "account_updates_missing_or_closed": missing,
        "accounts_with_updates": len(by_account),
    }


def discover_transfer_accounts(snapshot, transfer_events, decision_at, decision_slot, historical_transfers=None):
    """Find token-account addresses seen in observed mint transfers after the baseline.

    This is address discovery only. It never changes balances because the
    transfer tape is not complete and may omit ordinary SPL transfers.
    """
    baseline_slot = snapshot.get("rpc_context_slot")
    baseline_accounts = {
        row.get("address") for row in snapshot.get("accounts", [])
        if isinstance(row, dict) and isinstance(row.get("address"), str)
    }
    found = {}
    for row in transfer_events:
        if row.get("mint") != snapshot.get("mint") or row.get("transaction_status") != "successful":
            continue
        received = epoch(row.get("received_at"))
        slot = row.get("slot")
        if received is None or received > decision_at:
            continue
        if (not isinstance(slot, int) or isinstance(slot, bool)
                or not isinstance(decision_slot, int) or slot > decision_slot
                or not isinstance(baseline_slot, int) or slot <= baseline_slot):
            continue
        signature = row.get("signature")
        for field, owner_field, direction in (
            ("from_token_account", "from_user_account", "source"),
            ("to_token_account", "to_user_account", "destination"),
        ):
            account = row.get(field)
            if not isinstance(account, str) or not account or account in baseline_accounts:
                continue
            item = found.setdefault(account, {
                "token_account": account, "owner_candidates": set(),
                "first_seen_slot": slot, "first_seen_signature": signature,
                "directions": set(), "observed_transfer_rows": 0,
            })
            owner = row.get(owner_field)
            if isinstance(owner, str) and owner:
                item["owner_candidates"].add(owner)
            item["first_seen_slot"] = min(item["first_seen_slot"], slot)
            item["directions"].add(direction)
            item["observed_transfer_rows"] += 1
    output = []
    for account, item in sorted(found.items()):
        owners = sorted(item.pop("owner_candidates"))
        output.append({
            **item,
            "observed_token_account_authority": owners[0] if len(owners) == 1 else None,
            "owner_attribution_status": "single_provider_owner_value_observed" if len(owners) == 1 else "unknown_or_conflicting",
            "directions": sorted(item["directions"]),
        })
    for row in historical_transfers or []:
        if (row.get("mint") != snapshot.get("mint")
                or row.get("history_scan_complete") is not True
                or not str(row.get("source", "")).startswith("helius_parsed_events_scan")):
            continue
        slot = row.get("slot")
        block_time = row.get("block_time")
        # Same-slot order relative to the local decision boundary is unknown.
        if (not isinstance(slot, int) or isinstance(slot, bool)
                or not isinstance(decision_slot, int) or slot >= decision_slot
                or not isinstance(baseline_slot, int) or slot <= baseline_slot
                or not isinstance(block_time, (int, float)) or block_time > decision_at):
            continue
        for field, owner_field, direction in (
            ("from_token_account", "from_user_account", "source"),
            ("to_token_account", "to_user_account", "destination"),
        ):
            account = row.get(field)
            if not isinstance(account, str) or not account or account in baseline_accounts:
                continue
            item = found.setdefault(account, {
                "token_account": account, "owner_candidates": set(),
                "first_seen_slot": slot, "first_seen_signature": row.get("signature"),
                "directions": set(), "observed_transfer_rows": 0,
                "historical_scan_rows": 0,
            })
            owner = row.get(owner_field)
            if isinstance(owner, str) and owner:
                item["owner_candidates"].add(owner)
            item["first_seen_slot"] = min(item["first_seen_slot"], slot)
            item["directions"].add(direction)
            item["observed_transfer_rows"] += 1
            item["historical_scan_rows"] += 1
    return output


def build_holder_inventory_audit(snapshots, decisions, launches=None, account_updates=None, holder_transfers=None, holder_history_transfers=None):
    decision_by_mint = {x.get("mint"): x for x in decisions if isinstance(x.get("mint"), str)}
    launch_by_mint = {x.get("mint"): x for x in (launches or []) if isinstance(x.get("mint"), str)}
    output, rejects = [], defaultdict(int)
    account_updates = account_updates or []
    holder_transfers = holder_transfers or []
    holder_history_transfers = holder_history_transfers or []
    for snap in snapshots:
        mint = snap.get("mint")
        decision = decision_by_mint.get(mint)
        if not decision:
            rejects["decision_missing"] += 1
            continue
        observed, decided = epoch(snap.get("observed_at")), epoch(decision.get("decision_at"))
        decision_slot = decision.get("decision_slot")
        context = snap.get("rpc_context_slot")
        if observed is None or decided is None or observed > decided:
            rejects["inventory_not_observed_by_decision_time"] += 1
            continue
        if not isinstance(context, int) or isinstance(context, bool) or not isinstance(decision_slot, int) or context > decision_slot:
            rejects["inventory_context_after_or_uncomparable_to_decision"] += 1
            continue
        if snap.get("context_slots_match") is not True or snap.get("status") != "captured_diagnostic":
            rejects["program_snapshots_not_comparable"] += 1
            continue
        accounts_asof, update_audit = apply_asof_account_updates(
            snap, account_updates, decided, decision_slot
        )
        transfer_discoveries = discover_transfer_accounts(snap, holder_transfers, decided, decision_slot, holder_history_transfers)
        decoded, malformed = [], 0
        seen = set()
        for account in accounts_asof:
            if not isinstance(account, dict):
                malformed += 1
                continue
            address = account.get("address")
            if not isinstance(address, str) or address in seen:
                malformed += 1
                continue
            seen.add(address)
            item = decode_inventory_account(account)
            if item is None:
                malformed += 1
                continue
            if item["token_account"] and item["token_owner"]:
                decoded.append(item)
            else:
                malformed += 1
        owner_totals = defaultdict(int)
        owner_accounts = defaultdict(int)
        for item in decoded:
            owner_totals[item["token_owner"]] += int(item["amount_raw"])
            owner_accounts[item["token_owner"]] += 1
        launch = launch_by_mint.get(mint, {})
        creator = launch.get("creator_arg") or launch.get("creator")
        curve = launch.get("bonding_curve")
        curve_ata = launch.get("associated_bonding_curve")
        curve_owner_balance = owner_totals.get(curve, 0) if curve else 0
        creator_balance = owner_totals.get(creator, 0) if creator else 0
        observed_total = sum(owner_totals.values())
        observed_non_curve = sum(
            int(item["amount_raw"]) for item in decoded
            if item["token_account"] != curve_ata and item["token_owner"] != curve
        )
        ranked = sorted(
            ((owner, balance) for owner, balance in owner_totals.items() if owner != curve),
            key=lambda pair: (-pair[1], pair[0])
        )
        ranked_non_curve_total = sum(balance for _, balance in ranked)
        top1 = ranked[0][1] if ranked else 0
        top5 = sum(balance for _, balance in ranked[:5])
        output.append({
            "schema_version": "pumpfun-holder-inventory-diagnostic-v1",
            "mint": mint,
            "observed_at": snap.get("observed_at"),
            "observed_slot": context,
            "decision_at": decision.get("decision_at"),
            "decision_slot": decision_slot,
            "snapshot_id": snap.get("capture_id"),
            "token_accounts_returned": len(snap.get("accounts", [])),
            **update_audit,
            "transfer_discovered_token_account_count": len(transfer_discoveries),
            "transfer_discovered_token_accounts": transfer_discoveries,
            "token_accounts_decoded": len(decoded),
            "malformed_or_duplicate_accounts": malformed,
            "unique_token_account_owners": len(owner_totals),
            "observed_total_token_balance_raw": str(observed_total),
            "observed_curve_authority_balance_raw": str(curve_owner_balance),
            "observed_non_curve_token_balance_raw": str(observed_non_curve),
            "immutable_launch_creator": creator,
            "observed_creator_authority_balance_raw": str(creator_balance),
            "observed_creator_share_of_non_curve_balance": (
                creator_balance / ranked_non_curve_total if creator and ranked_non_curve_total else None
            ),
            "observed_top1_non_curve_authority_share": (
                top1 / ranked_non_curve_total if ranked_non_curve_total else None
            ),
            "observed_top5_non_curve_authority_share": (
                top5 / ranked_non_curve_total if ranked_non_curve_total else None
            ),
            "holder_accounts": decoded,
            "owner_balance_summary": [
                {"token_owner": owner, "token_account_count": owner_accounts[owner],
                 "aggregate_balance_raw": str(balance)}
                for owner, balance in ranked
            ],
            "inventory_completeness": "unknown",
            "beneficial_ownership_status": "unknown",
            "creator_distribution_status": "unknown",
            "circulating_supply_status": "unknown",
            "market_cap_usd": None,
            "evidence_class": "point_in_time_token_account_inventory_diagnostic",
            "limitations": [
                "All balance and concentration metrics are lower-bound diagnostics over the returned account rows only.",
                "RPC getProgramAccounts enumeration has no independent proof here that provider output was not truncated.",
                "The SPL token-account owner field identifies an authority, not ultimate beneficial ownership; the creator metric is an exact authority match only.",
                "Transfer observations may reveal later-used token-account addresses, but do not prove account creation time or initial balance.",
                "The transfer tape only includes transactions delivered through the Pump.fun/PumpSwap Parsed Streams subscription; ordinary SPL transfers outside those transactions are absent.",
                "Transfer-discovered accounts are not added to balance or concentration totals because complete transfer history and account initialization evidence are unavailable.",
                "The latest received notification is not proof that no intermediate notification or update was missed; stream and account-subscription coverage remain unproven.",
                "Locked, treasury, vesting, creator, fee-recipient and other non-circulating balances are not classified.",
                "No distribution PASS, circulating supply or USD market cap is inferred.",
            ],
        })
    return output, {
        "schema_version": "pumpfun-holder-inventory-audit-v1",
        "snapshots_seen": len(snapshots),
        "diagnostic_rows_written": len(output),
        "rejected_snapshots": sum(rejects.values()),
        "rejection_reasons": dict(sorted(rejects.items())),
        "distribution_pass_rows": 0,
        "circulating_supply_rows": 0,
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--snapshots", required=True)
    p.add_argument("--events", required=True)
    p.add_argument("--launches")
    p.add_argument("--account-updates")
    p.add_argument("--holder-transfers")
    p.add_argument("--holder-history-transfers")
    p.add_argument("--out", required=True)
    p.add_argument("--audit-out", required=True)
    a = p.parse_args()
    events = read_jsonl(a.events)
    decisions = [x for x in events if x.get("type") == "launch_filter_decision"]
    rows, audit = build_holder_inventory_audit(
        read_jsonl(a.snapshots), decisions,
        read_jsonl(a.launches) if a.launches else [],
        read_jsonl(a.account_updates) if a.account_updates else [],
        read_jsonl(a.holder_transfers) if a.holder_transfers else [],
        read_jsonl(a.holder_history_transfers) if a.holder_history_transfers else [],
    )
    Path(a.out).write_text("".join(json.dumps(x, separators=(",", ":")) + "\n" for x in rows), encoding="utf-8")
    Path(a.audit_out).write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()
