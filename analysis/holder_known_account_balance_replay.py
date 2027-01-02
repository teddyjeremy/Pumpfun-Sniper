#!/usr/bin/env python3
"""Conservative replay of known legacy SPL token-account balances.

This reconstructs only the accounts present in a baseline RPC snapshot or
subsequently initialized by a decoded SPL initialize_account instruction.
It is never a claim of complete mint-wide holder enumeration.
"""
from __future__ import annotations
from collections import defaultdict
from pathlib import Path
import argparse, json

from analysis.build_holder_inventory_diagnostics import decode_inventory_account, read_jsonl
from analysis.security_fixture_decoder import _b58decode

LEGACY_TOKEN = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
SUPPORTED = {
    "initialize_account", "initialize_account2", "initialize_account3",
    "transfer", "transfer_checked", "mint_to", "mint_to_checked",
    "burn", "burn_checked", "close_account", "set_authority",
}
MUTATION = {"transfer", "transfer_checked", "mint_to", "mint_to_checked",
            "burn", "burn_checked", "close_account", "initialize_account",
            "initialize_account2", "initialize_account3"}


def event_key(row):
    inner = row.get("inner_instruction_index")
    return (row.get("signature"), row.get("instruction_index"), inner)


def order_key(row):
    inner = row.get("inner_instruction_index")
    return (row["slot"], row["transaction_index"], row["instruction_index"],
            -1 if inner is None else inner)


def _valid_order(row):
    return (isinstance(row.get("slot"), int) and not isinstance(row.get("slot"), bool)
            and isinstance(row.get("transaction_index"), int) and not isinstance(row.get("transaction_index"), bool)
            and isinstance(row.get("instruction_index"), int) and not isinstance(row.get("instruction_index"), bool)
            and (row.get("inner_instruction_index") is None
                 or (isinstance(row.get("inner_instruction_index"), int)
                     and not isinstance(row.get("inner_instruction_index"), bool))))


def _index_unique(rows, kind):
    out = {}
    conflicts = []
    for row in rows:
        key = event_key(row)
        if key in out:
            if out[key] != row:
                conflicts.append({"kind": kind, "key": key})
        else:
            out[key] = row
    return out, conflicts


def replay_known_legacy_accounts(snapshot, scan_audit, decisions, launches,
                                 instruction_inventory, initializations,
                                 transfers, supply_mutations, closures,
                                 transaction_reconciliations=None,
                                 authority_changes=None, reconciliation_snapshot=None):
    mint = snapshot.get("mint")
    decision = next((x for x in decisions if x.get("mint") == mint), None)
    launch = next((x for x in launches if x.get("mint") == mint), None)
    reasons = []
    if not mint or not isinstance(decision, dict) or not isinstance(launch, dict):
        reasons.append("missing_mint_decision_or_launch")
    if scan_audit.get("mint") != mint or scan_audit.get("history_scan_complete") is not True:
        reasons.append("bounded_history_scan_not_terminal_clean")
    # A deterministic instruction replay is not accepted unless every transaction
    # returned by the bounded mint scan independently reconciles to raw pre/post
    # token balances. Missing raw payloads and mismatches are hard blockers.
    reconciliation_rows = [x for x in (transaction_reconciliations or [])
                           if x.get("mint") == mint]
    expected_transactions = scan_audit.get("matched_transactions")
    if (not isinstance(expected_transactions, int) or isinstance(expected_transactions, bool)
            or expected_transactions < 0):
        reasons.append("scan_transaction_count_missing_or_invalid")
    elif len(reconciliation_rows) != expected_transactions:
        reasons.append("transaction_reconciliation_count_incomplete")
    reconciliation_signatures = [x.get("signature") for x in reconciliation_rows]
    if (any(not isinstance(x, str) or not x for x in reconciliation_signatures)
            or len(set(reconciliation_signatures)) != len(reconciliation_signatures)):
        reasons.append("transaction_reconciliation_signature_missing_or_duplicate")
    if any(x.get("status") != "match" for x in reconciliation_rows):
        reasons.append("transaction_pre_post_balance_reconciliation_not_all_match")
    if any(not isinstance(x.get("slot"), int) or isinstance(x.get("slot"), bool)
           for x in reconciliation_rows):
        reasons.append("transaction_reconciliation_slot_missing")
    if snapshot.get("status") != "captured_diagnostic" or snapshot.get("context_slots_match") is not True:
        reasons.append("baseline_snapshot_not_coherent")
    decision_slot = decision.get("decision_slot") if decision else None
    if not isinstance(decision_slot, int) or isinstance(decision_slot, bool):
        reasons.append("decision_slot_missing")
    if not isinstance(snapshot.get("rpc_context_slot"), int) or isinstance(snapshot.get("rpc_context_slot"), bool):
        reasons.append("baseline_context_slot_missing")
    if not isinstance(snapshot.get("observed_at"), str) or not isinstance(decision.get("decision_at") if decision else None, str):
        reasons.append("baseline_or_decision_timestamp_missing")
    else:
        from datetime import datetime
        try:
            observed_at = datetime.fromisoformat(snapshot["observed_at"].replace("Z", "+00:00"))
            decision_at = datetime.fromisoformat(decision["decision_at"].replace("Z", "+00:00"))
            if observed_at.tzinfo is None or decision_at.tzinfo is None or observed_at > decision_at:
                reasons.append("baseline_snapshot_not_point_in_time")
        except ValueError:
            reasons.append("baseline_or_decision_timestamp_invalid")
    if (isinstance(decision_slot, int) and isinstance(snapshot.get("rpc_context_slot"), int)
            and snapshot["rpc_context_slot"] > decision_slot):
        reasons.append("baseline_context_after_decision")
    if launch and launch.get("mint") != mint:
        reasons.append("launch_mint_mismatch")

    authority_changes = authority_changes or []
    reconciliation_snapshot = reconciliation_snapshot or {}
    all_rows = [*instruction_inventory, *initializations, *transfers, *supply_mutations,
                *closures, *authority_changes]
    for row in all_rows:
        if row.get("mint") != mint:
            reasons.append("cross_mint_evidence_row")
            break
    inventory_by_key, duplicate_conflicts = _index_unique(instruction_inventory, "instruction_inventory")
    if duplicate_conflicts:
        reasons.append("conflicting_duplicate_instruction_inventory_rows")
    for row in instruction_inventory:
        if not _valid_order(row) or row.get("ordering_usable") is not True:
            reasons.append("token_instruction_order_incomplete")
            break
        if row.get("token_program") != LEGACY_TOKEN:
            reasons.append("token_2022_or_unknown_token_program_present")
            break
        name = row.get("instruction_name")
        if name not in SUPPORTED:
            reasons.append("unsupported_or_undecoded_token_instruction:" + str(name))
            break

    decoded_sets = {
        "initialize": _index_unique(initializations, "initialization"),
        "transfer": _index_unique(transfers, "transfer"),
        "supply": _index_unique(supply_mutations, "supply_mutation"),
        "close": _index_unique(closures, "closure"),
        "authority": _index_unique(authority_changes, "authority_change"),
    }
    for _, conflicts in decoded_sets.values():
        if conflicts:
            reasons.append("conflicting_duplicate_decoded_instruction_rows")

    expected = {
        "initialize_account": ("initialize", initializations),
        "initialize_account2": ("initialize", initializations),
        "initialize_account3": ("initialize", initializations),
        "transfer": ("transfer", transfers),
        "transfer_checked": ("transfer", transfers),
        "mint_to": ("supply", supply_mutations),
        "mint_to_checked": ("supply", supply_mutations),
        "burn": ("supply", supply_mutations),
        "burn_checked": ("supply", supply_mutations),
        "close_account": ("close", closures),
        "set_authority": ("authority", authority_changes),
    }
    for key, row in inventory_by_key.items():
        name = row.get("instruction_name")
        mapping = expected.get(name)
        if mapping is None:
            reasons.append("unsupported_or_undecoded_token_instruction:" + str(name))
            break
        _, decoded_rows = mapping
        match = next((x for x in decoded_rows if event_key(x) == key), None)
        if match is None:
            reasons.append("required_instruction_not_decoded:" + str(name))
            break
        if (match.get("slot") != row.get("slot")
                or match.get("transaction_index") != row.get("transaction_index")
                or match.get("token_program") != row.get("token_program")
                or (match.get("instruction_name") is not None
                    and match.get("instruction_name") != name)):
            reasons.append("decoded_event_metadata_conflicts_with_instruction_inventory")
            break
    inventory_keys = set(inventory_by_key)
    for kind, decoded_rows in [("initialization", initializations), ("transfer", transfers),
                               ("supply_mutation", supply_mutations), ("closure", closures),
                               ("authority_change", authority_changes)]:
        if any(event_key(row) not in inventory_keys for row in decoded_rows):
            reasons.append("orphan_decoded_" + kind + "_event")
            break

    # A token instruction outside the observed scan interval is not applicable.
    # The scan's slot bounds are baseline+1 through decision slot, inclusive.
    baseline_slot = snapshot.get("rpc_context_slot")
    if isinstance(baseline_slot, int) and isinstance(decision_slot, int):
        for row in instruction_inventory:
            if not baseline_slot < row["slot"] <= decision_slot:
                reasons.append("token_instruction_outside_replay_interval")
                break

    accounts = {}
    try:
        mint_bytes = _b58decode(mint)
    except Exception:
        mint_bytes = None
    if not isinstance(mint_bytes, bytes) or len(mint_bytes) != 32:
        reasons.append("mint_pubkey_invalid")
    for raw in snapshot.get("accounts", []):
        item = decode_inventory_account(raw) if isinstance(raw, dict) else None
        if item is None or item.get("token_program") != "spl_token":
            reasons.append("baseline_account_undecodable_or_nonlegacy")
            continue
        if item.get("account_program_owner") != LEGACY_TOKEN:
            reasons.append("baseline_account_program_mismatch")
            continue
        try:
            from base64 import b64decode
            raw_data = b64decode(raw["data_base64"], validate=True)
        except Exception:
            reasons.append("baseline_account_data_invalid")
            continue
        if mint_bytes is None or raw_data[:32] != mint_bytes:
            reasons.append("baseline_account_mint_mismatch")
            continue
        address = item.get("token_account")
        if not address or address in accounts:
            reasons.append("baseline_account_address_missing_or_duplicate")
            continue
        accounts[address] = {"mint": mint, "token_owner": item["token_owner"],
                             "amount": int(item["amount_raw"]), "active": True,
                             "token_program": LEGACY_TOKEN, "origin": "baseline_snapshot"}

    events = []
    for row in initializations:
        events.append(("initialize", row))
    for row in transfers:
        events.append(("transfer", row))
    for row in supply_mutations:
        events.append(("supply", row))
    for row in closures:
        events.append(("close", row))
    for row in authority_changes:
        events.append(("authority", row))
    events.sort(key=lambda pair: order_key(pair[1]))

    if not reasons:
        for kind, row in events:
            name = row.get("instruction_name")
            if kind == "initialize":
                if row.get("mint") != mint or row.get("token_program") != LEGACY_TOKEN:
                    reasons.append("initialization_mint_or_program_mismatch"); break
                address = row.get("token_account")
                if not address or address in accounts and accounts[address]["active"]:
                    reasons.append("initialization_of_missing_or_active_account"); break
                accounts[address] = {"mint": mint, "token_owner": row.get("token_owner"),
                                     "amount": 0, "active": True,
                                     "token_program": LEGACY_TOKEN, "origin": "post_snapshot_initialization"}
                continue
            if kind == "transfer":
                if name == "transfer_checked" and row.get("mint_binding") != "explicit_instruction_mint":
                    reasons.append("checked_transfer_mint_binding_missing"); break
                source, dest = row.get("source_token_account"), row.get("destination_token_account")
                amount = int(row["amount_raw"])
                if source not in accounts or dest not in accounts:
                    reasons.append("transfer_references_unbound_token_account"); break
                if not accounts[source]["active"] or not accounts[dest]["active"]:
                    reasons.append("transfer_references_closed_account"); break
                if accounts[source]["token_program"] != row.get("token_program") or accounts[dest]["token_program"] != row.get("token_program"):
                    reasons.append("transfer_token_program_mismatch"); break
                if accounts[source]["amount"] < amount:
                    reasons.append("transfer_source_balance_underflow"); break
                accounts[source]["amount"] -= amount
                accounts[dest]["amount"] += amount
            elif kind == "supply":
                address = row.get("token_account")
                if address not in accounts or not accounts[address]["active"]:
                    reasons.append("mint_or_burn_references_unbound_account"); break
                if row.get("mint_binding") != "explicit_instruction_mint":
                    reasons.append("mint_or_burn_mint_binding_missing"); break
                amount = int(row["amount_raw"])
                if row.get("direction") == "credit":
                    accounts[address]["amount"] += amount
                elif row.get("direction") == "debit":
                    if accounts[address]["amount"] < amount:
                        reasons.append("burn_balance_underflow"); break
                    accounts[address]["amount"] -= amount
                else:
                    reasons.append("unknown_supply_mutation_direction"); break
            elif kind == "close":
                address = row.get("token_account")
                if address not in accounts or not accounts[address]["active"]:
                    reasons.append("close_references_unbound_or_closed_account"); break
                if accounts[address]["amount"] != 0:
                    reasons.append("close_observed_nonzero_balance"); break
                accounts[address]["active"] = False
            elif kind == "authority":
                address = row.get("token_account")
                if address not in accounts or not accounts[address]["active"]:
                    reasons.append("authority_change_references_unbound_or_closed_account"); break
                if row.get("authority_type") != "account_owner":
                    reasons.append("unsupported_authority_type"); break
                if not row.get("current_authority") or not row.get("new_authority"):
                    reasons.append("authority_change_owner_fields_missing"); break
                if accounts[address]["token_owner"] != row["current_authority"]:
                    reasons.append("authority_change_current_owner_mismatch"); break
                accounts[address]["token_owner"] = row["new_authority"]
            else:
                reasons.append("unhandled_event_kind"); break

    # Compare the reconstructed known-account ledger against a second,
    # independently captured mint-wide RPC inventory. The history scan must
    # terminate through the exact context slot returned by that snapshot.
    final_snapshot_slot = reconciliation_snapshot.get("rpc_context_slot")
    if (reconciliation_snapshot.get("snapshot_kind") != "post_decision_reconciliation"
            or reconciliation_snapshot.get("status") != "captured_diagnostic"
            or reconciliation_snapshot.get("context_slots_match") is not True
            or not isinstance(final_snapshot_slot, int)
            or final_snapshot_slot != scan_audit.get("reconciliation_context_slot")
            or scan_audit.get("reconciliation_snapshot_kind") != "post_decision_reconciliation"):
        reasons.append("independent_reconciliation_snapshot_missing_or_incoherent")
    if isinstance(final_snapshot_slot, int) and isinstance(baseline_slot, int) and final_snapshot_slot <= baseline_slot:
        reasons.append("independent_reconciliation_snapshot_not_after_baseline")
    if isinstance(final_snapshot_slot, int) and isinstance(decision_slot, int) and final_snapshot_slot < decision_slot:
        reasons.append("independent_reconciliation_snapshot_before_decision_slot")
    if (reconciliation_snapshot.get("decision_slot") != decision_slot
            or reconciliation_snapshot.get("mint") != mint):
        reasons.append("independent_reconciliation_snapshot_decision_or_mint_mismatch")
    if isinstance(reconciliation_snapshot.get("observed_at"), str) and decision:
        from datetime import datetime
        try:
            final_observed = datetime.fromisoformat(reconciliation_snapshot["observed_at"].replace("Z", "+00:00"))
            decision_time = datetime.fromisoformat(decision["decision_at"].replace("Z", "+00:00"))
            if final_observed.tzinfo is None or decision_time.tzinfo is None or final_observed < decision_time:
                reasons.append("independent_reconciliation_snapshot_time_invalid")
        except (ValueError, TypeError):
            reasons.append("independent_reconciliation_snapshot_time_invalid")
    else:
        reasons.append("independent_reconciliation_snapshot_time_missing")

    final_accounts = {}
    snapshot_comparison_status = "unknown_blocked"
    final_rows = reconciliation_snapshot.get("accounts")
    programs = reconciliation_snapshot.get("programs")
    if not isinstance(final_rows, list):
        reasons.append("independent_reconciliation_snapshot_accounts_missing_or_invalid")
        final_rows = []
    if not isinstance(programs, dict) or set(programs) != {"spl_token", "token_2022"}:
        reasons.append("independent_reconciliation_snapshot_program_inventory_missing")
    else:
        for program_name, program_id in (("spl_token", LEGACY_TOKEN),
                ("token_2022", "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb")):
            metadata = programs.get(program_name)
            if (not isinstance(metadata, dict)
                    or metadata.get("rpc_method") != "getProgramAccounts"
                    or not isinstance(metadata.get("context_slot"), int)
                    or metadata.get("context_slot") != final_snapshot_slot
                    or not isinstance(metadata.get("returned_account_count"), int)
                    or metadata.get("returned_account_count") < 0):
                reasons.append("independent_reconciliation_snapshot_program_metadata_invalid:" + program_name)
        if isinstance(final_rows, list):
            counts = {"spl_token": 0, "token_2022": 0}
            for raw in final_rows:
                if not isinstance(raw, dict):
                    reasons.append("independent_reconciliation_snapshot_account_row_invalid")
                    continue
                program_name = raw.get("token_program")
                if program_name not in counts:
                    reasons.append("independent_reconciliation_snapshot_unknown_token_program")
                    continue
                counts[program_name] += 1
            for program_name, count in counts.items():
                metadata = programs.get(program_name)
                if isinstance(metadata, dict) and metadata.get("returned_account_count") != count:
                    reasons.append("independent_reconciliation_snapshot_program_count_mismatch:" + program_name)
    for raw in final_rows:
        if not isinstance(raw, dict):
            continue
        if raw.get("token_program") != "spl_token":
            # A mint is owned by one token program. Never silently discard
            # Token-2022 or unknown rows while declaring legacy inventory matched.
            reasons.append("independent_reconciliation_snapshot_nonlegacy_account_present")
            continue
        item = decode_inventory_account(raw)
        if item is None or item.get("account_program_owner") != LEGACY_TOKEN:
            reasons.append("independent_reconciliation_snapshot_account_undecodable")
            continue
        try:
            from base64 import b64decode
            from hashlib import sha256
            raw_data = b64decode(raw["data_base64"], validate=True)
            if raw.get("data_length") != len(raw_data):
                raise ValueError("data_length_mismatch")
            digest = sha256(raw_data).hexdigest()
            if raw.get("data_sha256") != digest:
                raise ValueError("data_hash_mismatch")
            if len(raw_data) < 165:
                raise ValueError("token_account_data_too_short")
        except Exception:
            reasons.append("independent_reconciliation_snapshot_account_data_invalid_or_hash_mismatch")
            continue
        if mint_bytes is None or raw_data[:32] != mint_bytes:
            reasons.append("independent_reconciliation_snapshot_account_mint_mismatch")
            continue
        address = item.get("token_account")
        if not address or address in final_accounts:
            reasons.append("independent_reconciliation_snapshot_duplicate_or_missing_account")
            continue
        final_accounts[address] = item
    if not reasons:
        replayed_active = {address: account for address, account in accounts.items() if account["active"]}
        if set(replayed_active) != set(final_accounts):
            reasons.append("independent_reconciliation_snapshot_account_set_mismatch")
        for address in sorted(set(replayed_active) & set(final_accounts)):
            replayed = replayed_active[address]
            observed = final_accounts[address]
            if (replayed["amount"] != int(observed["amount_raw"])
                    or replayed["token_owner"] != observed["token_owner"]):
                reasons.append("independent_reconciliation_snapshot_balance_or_owner_mismatch")
                break
        if not reasons:
            snapshot_comparison_status = "all_known_legacy_accounts_match_independent_snapshot"

    by_owner = defaultdict(int)
    active_total = 0
    for account in accounts.values():
        if account["active"]:
            active_total += account["amount"]
            by_owner[account["token_owner"]] += account["amount"]
    success = not reasons
    return {
        "schema_version": "pumpfun-known-account-balance-replay-v1",
        "mint": mint,
        "replay_status": "replayed_known_accounts" if success else "unknown_blocked",
        "replay_reasons": sorted(set(reasons)),
        "baseline_context_slot": snapshot.get("rpc_context_slot"),
        "decision_slot": decision_slot,
        "reconciliation_snapshot_slot": final_snapshot_slot,
        "reconciliation_snapshot_accounts": len(final_accounts),
        "independent_snapshot_reconciliation_status": snapshot_comparison_status,
        "baseline_accounts": len(snapshot.get("accounts", [])),
        "instruction_count": len(instruction_inventory),
        "decoded_event_count": len(events),
        "transaction_reconciliation_count": len(reconciliation_rows),
        "transaction_reconciliation_status": (
            "all_scanned_transactions_match" if not any(
                reason.startswith("transaction_reconciliation")
                or reason == "scan_transaction_count_missing_or_invalid"
                for reason in reasons
            ) and not any(x.get("status") != "match" for x in reconciliation_rows)
            else "unknown_blocked"
        ),
        "active_known_accounts": sum(1 for x in accounts.values() if x["active"]),
        "closed_known_accounts": sum(1 for x in accounts.values() if not x["active"]),
        "known_account_balance_total_raw": str(active_total) if success else None,
        "known_account_owner_balances": [
            {"token_owner": owner, "balance_raw": str(value)}
            for owner, value in sorted(by_owner.items(), key=lambda x: (-x[1], x[0]))
        ] if success else [],
        "account_universe_completeness": "unknown",
        "beneficial_ownership_status": "unknown",
        "circulating_supply_status": "unknown",
        "production_distribution_gate": "blocked",
        "evidence_class": "conditional_known_token_account_balance_reconstruction",
        "limitations": [
            "Replay covers only baseline accounts plus accounts with decoded post-snapshot initialization.",
            "The bounded scan terminal marker is not proof of provider archive/parser completeness or complete token-account enumeration.",
            "Only legacy SPL Token is replayed; any Token-2022 instruction blocks the mint.",
            "Unknown token instructions, unsupported authority types, extensions and unsupported lifecycle instructions block replay.",
            "No beneficial ownership or circulating supply is inferred.",
            "A second coherent RPC inventory is compared at its context slot, but provider account-enumeration completeness remains unknown.",
        ],
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--snapshots", required=True)
    p.add_argument("--scan-audit", required=True)
    p.add_argument("--events", required=True)
    p.add_argument("--launches", required=True)
    p.add_argument("--instruction-inventory", required=True)
    p.add_argument("--initializations", required=True)
    p.add_argument("--transfers", required=True)
    p.add_argument("--supply-mutations", required=True)
    p.add_argument("--closures", required=True)
    p.add_argument("--transaction-reconciliation", required=True)
    p.add_argument("--authority-changes", required=True)
    p.add_argument("--reconciliation-snapshots", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    decisions = [x for x in read_jsonl(a.events) if x.get("type") == "launch_filter_decision"]
    rows = []
    by_mint = {x.get("mint"): x for x in read_jsonl(a.scan_audit)}
    grouped = lambda data: _group(read_jsonl(data))
    inputs = {name: grouped(path) for name, path in [
        ("inventory", a.instruction_inventory), ("initializations", a.initializations),
        ("transfers", a.transfers), ("supply", a.supply_mutations), ("closures", a.closures)]}
    reconciliations = grouped(a.transaction_reconciliation)
    authorities = grouped(a.authority_changes)
    reconciliation_snapshots = grouped(a.reconciliation_snapshots)
    for snap in read_jsonl(a.snapshots):
        mint = snap.get("mint")
        rows.append(replay_known_legacy_accounts(
            snap, by_mint.get(mint, {}), decisions, read_jsonl(a.launches),
            inputs["inventory"].get(mint, []), inputs["initializations"].get(mint, []),
            inputs["transfers"].get(mint, []), inputs["supply"].get(mint, []),
            inputs["closures"].get(mint, []), reconciliations.get(mint, []),
            authorities.get(mint, []), reconciliation_snapshots.get(mint, [{}])[0]))
    Path(a.out).write_text("".join(json.dumps(x, separators=(",", ":")) + "\n" for x in rows), encoding="utf-8")
    print(json.dumps({"mints": len(rows),
        "replayed_known_accounts": sum(x["replay_status"] == "replayed_known_accounts" for x in rows),
        "blocked": sum(x["replay_status"] != "replayed_known_accounts" for x in rows),
        "status": "conditional_known_account_reconstruction_only"}, indent=2))


def _group(rows):
    out = defaultdict(list)
    for row in rows:
        out[row.get("mint")].append(row)
    return out


if __name__ == "__main__":
    main()
