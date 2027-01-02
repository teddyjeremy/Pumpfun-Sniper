"""Compare decoded token instruction deltas with raw transaction pre/post balances."""
from __future__ import annotations
from collections import defaultdict
from pathlib import Path
import argparse, json
from analysis.build_holder_inventory_diagnostics import read_jsonl

def _pubkey(value):
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return value.get("pubkey") or value.get("pubKey")
    return None

def _raw_identity_error(raw, signature, slot):
    if not isinstance(raw, dict):
        return "raw_transaction_missing"
    tx = raw.get("transaction")
    signatures = tx.get("signatures") if isinstance(tx, dict) else None
    if not isinstance(signatures, list) or not signatures or signatures[0] != signature:
        return "raw_transaction_signature_missing_or_mismatch"
    raw_slot = raw.get("slot")
    if not isinstance(raw_slot, int) or isinstance(raw_slot, bool):
        return "raw_transaction_slot_missing_or_invalid"
    if raw_slot != slot:
        return "raw_transaction_slot_mismatch"
    return None

def _balance_map(raw, mint):
    if not isinstance(raw, dict):
        return None, "raw_transaction_missing"
    meta = raw.get("meta")
    tx = raw.get("transaction")
    message = tx.get("message") if isinstance(tx, dict) else None
    keys = message.get("accountKeys") if isinstance(message, dict) else None
    if not isinstance(meta, dict) or not isinstance(keys, list):
        return None, "raw_transaction_meta_or_account_keys_missing"
    out = defaultdict(int)
    for field, sign in (("preTokenBalances", -1), ("postTokenBalances", 1)):
        rows = meta.get(field)
        if not isinstance(rows, list):
            return None, field + "_missing"
        seen_indices = set()
        for row in rows:
            if row.get("mint") != mint:
                continue
            index = row.get("accountIndex")
            if not isinstance(index, int) or isinstance(index, bool) or not 0 <= index < len(keys):
                return None, "token_balance_account_index_invalid"
            if index in seen_indices:
                return None, "duplicate_token_balance_account_index"
            seen_indices.add(index)
            account = _pubkey(keys[index])
            amount_text = row.get("uiTokenAmount", {}).get("amount")
            if not account or amount_text is None or not str(amount_text).isdigit():
                return None, "token_balance_account_or_raw_amount_invalid"
            out[account] += sign * int(amount_text)
    return dict(out), None

def _owner_map(raw, mint, field):
    meta = raw.get("meta") if isinstance(raw, dict) else None
    rows = meta.get(field) if isinstance(meta, dict) else None
    tx = raw.get("transaction") if isinstance(raw, dict) else None
    message = tx.get("message") if isinstance(tx, dict) else None
    keys = message.get("accountKeys") if isinstance(message, dict) else None
    if not isinstance(rows, list) or not isinstance(keys, list):
        return None, field + "_missing_for_authority_check"
    out = {}
    for row in rows:
        if row.get("mint") != mint:
            continue
        index = row.get("accountIndex")
        if not isinstance(index, int) or isinstance(index, bool) or not 0 <= index < len(keys):
            return None, "authority_token_balance_account_index_invalid"
        account = _pubkey(keys[index])
        owner = row.get("owner")
        if not account:
            return None, "authority_token_balance_account_missing"
        if owner is not None and (not isinstance(owner, str) or not owner):
            return None, "authority_token_balance_owner_invalid"
        if account in out and out[account] != owner:
            return None, "authority_token_balance_owner_conflict"
        out[account] = owner
    return out, None


def _validate_owner_authority_changes(raw, mint, rows):
    if not rows:
        return None
    pre, error = _owner_map(raw, mint, "preTokenBalances")
    if error:
        return error
    post, error = _owner_map(raw, mint, "postTokenBalances")
    if error:
        return error
    grouped = defaultdict(list)
    for row in rows:
        if row.get("authority_type") != "account_owner":
            return "unsupported_authority_type"
        if not all(isinstance(row.get(k), str) and row.get(k)
                   for k in ("token_account", "current_authority", "new_authority")):
            return "authority_change_fields_missing"
        if not isinstance(row.get("instruction_index"), int) or isinstance(row.get("instruction_index"), bool):
            return "authority_change_order_missing"
        inner = row.get("inner_instruction_index")
        if inner is not None and (not isinstance(inner, int) or isinstance(inner, bool)):
            return "authority_change_order_missing"
        grouped[row["token_account"]].append(row)
    for account, changes in grouped.items():
        if account not in pre or account not in post or pre[account] is None or post[account] is None:
            return "authority_change_pre_post_owner_unavailable"
        current = pre[account]
        changes.sort(key=lambda x: (x["instruction_index"],
                                    -1 if x.get("inner_instruction_index") is None else x["inner_instruction_index"]))
        for change in changes:
            if change["current_authority"] != current:
                return "authority_change_current_owner_mismatch"
            current = change["new_authority"]
        if post[account] != current:
            return "authority_change_post_owner_mismatch"
    return None

def _event_deltas(mint, signature, initializations, transfers, supply, closures):
    delta = defaultdict(int)
    rows = []
    for group in (initializations, transfers, supply, closures):
        rows.extend(x for x in group if x.get("mint") == mint and x.get("signature") == signature)
    for row in rows:
        name = row.get("instruction_name")
        if name in {"initialize_account", "initialize_account2", "initialize_account3", "close_account", "set_authority"}:
            continue
        if name in {"transfer", "transfer_checked"}:
            amount = row.get("amount_raw")
            source, destination = row.get("source_token_account"), row.get("destination_token_account")
            if not isinstance(amount, str) or not amount.isdigit() or not source or not destination:
                return None, "decoded_transfer_fields_invalid"
            delta[source] -= int(amount)
            delta[destination] += int(amount)
        elif name in {"mint_to", "mint_to_checked", "burn", "burn_checked"}:
            amount, account = row.get("amount_raw"), row.get("token_account")
            if not isinstance(amount, str) or not amount.isdigit() or not account:
                return None, "decoded_supply_mutation_fields_invalid"
            if row.get("direction") not in {"credit", "debit"}:
                return None, "decoded_supply_mutation_direction_invalid"
            delta[account] += int(amount) if row["direction"] == "credit" else -int(amount)
        else:
            return None, "unsupported_decoded_event:" + str(name)
    return dict(delta), None

def reconcile_transactions(transactions, audits, instruction_inventory, initializations, transfers, supply, closures, authority_changes=None):
    authority_changes = authority_changes or []
    complete = {x.get("mint") for x in audits if x.get("history_scan_complete") is True}
    out = []
    for tx in transactions:
        mint, signature = tx.get("mint"), tx.get("signature")
        if mint not in complete:
            continue
        tx_inventory = [x for x in instruction_inventory
                        if x.get("mint") == mint and x.get("signature") == signature]
        decoded_groups = (initializations, transfers, supply, closures, authority_changes)
        supported = {"initialize_account", "initialize_account2", "initialize_account3",
                     "transfer", "transfer_checked", "mint_to", "mint_to_checked",
                     "burn", "burn_checked", "close_account", "set_authority"}
        decoded_by_key = {}
        for group in decoded_groups:
            for row in group:
                if row.get("mint") == mint and row.get("signature") == signature:
                    key = (row.get("signature"), row.get("instruction_index"), row.get("inner_instruction_index"))
                    decoded_by_key.setdefault(key, []).append(row)
        inventory_error = None
        inventory_keys = {(x.get("signature"), x.get("instruction_index"), x.get("inner_instruction_index")) for x in tx_inventory}
        for group in decoded_groups:
            if any(x.get("mint") == mint and x.get("signature") == signature
                   and (x.get("signature"), x.get("instruction_index"), x.get("inner_instruction_index")) not in inventory_keys
                   for x in group):
                inventory_error = "orphan_decoded_token_instruction_event"
                break
        for row in tx_inventory:
            if inventory_error:
                break
            name = row.get("instruction_name")
            if name not in supported:
                inventory_error = "unsupported_or_undecoded_token_instruction:" + str(name)
                break
            key = (row.get("signature"), row.get("instruction_index"), row.get("inner_instruction_index"))
            if len(decoded_by_key.get(key, [])) != 1:
                inventory_error = "token_instruction_missing_unique_decoded_event:" + str(name)
                break
        if inventory_error:
            out.append({"mint":mint,"signature":signature,"slot":tx.get("slot"),
                "status":"blocked","reason":inventory_error})
            continue
        identity_error = _raw_identity_error(tx.get("rawTransaction"), signature, tx.get("slot"))
        if identity_error:
            out.append({"mint":mint,"signature":signature,"slot":tx.get("slot"),
                "status":"unavailable","reason":identity_error})
            continue
        actual, error = _balance_map(tx.get("rawTransaction"), mint)
        if error:
            out.append({"mint":mint,"signature":signature,"slot":tx.get("slot"),
                "status":"unavailable","reason":error})
            continue
        expected, event_error = _event_deltas(mint, signature, initializations, transfers, supply, closures)
        if event_error:
            out.append({"mint":mint,"signature":signature,"slot":tx.get("slot"),
                "status":"blocked","reason":event_error})
            continue
        tx_authority_changes = [x for x in authority_changes
                                if x.get("mint") == mint and x.get("signature") == signature]
        owner_error = _validate_owner_authority_changes(tx.get("rawTransaction"), mint, tx_authority_changes)
        if owner_error:
            out.append({"mint":mint,"signature":signature,"slot":tx.get("slot"),
                "status":"blocked" if owner_error.startswith("authority_change_") else "unavailable",
                "reason":owner_error})
            continue
        accounts = sorted(set(actual) | set(expected))
        differences = [{"token_account":account,
            "instruction_delta_raw":str(expected.get(account,0)),
            "transaction_meta_delta_raw":str(actual.get(account,0)),
            "difference_raw":str(actual.get(account,0)-expected.get(account,0))}
            for account in accounts if actual.get(account,0) != expected.get(account,0)]
        event_count = sum(1 for group in (initializations,transfers,supply,closures)
            for row in group if row.get("mint")==mint and row.get("signature")==signature)
        out.append({"mint":mint,"signature":signature,"slot":tx.get("slot"),
            "status":"match" if not differences else "mismatch",
            "accounts_compared":len(accounts),"mismatch_count":len(differences),
            "mismatches":differences[:100],"instruction_event_count":event_count,
            "source":"helius_raw_transaction_meta_pre_post_token_balances",
            "limitation":"Transaction-level net deltas do not prove complete holder enumeration or historical account coverage."})
    return out

def main():
    p=argparse.ArgumentParser()
    for name in ("transactions","scan_audit","instruction_inventory","initializations","transfers","supply_mutations","closures","authority_changes","out"):
        p.add_argument("--"+name.replace("_","-"),required=True)
    a=p.parse_args()
    rows=reconcile_transactions(read_jsonl(a.transactions),read_jsonl(a.scan_audit),
        read_jsonl(a.instruction_inventory),read_jsonl(a.initializations),read_jsonl(a.transfers),
        read_jsonl(a.supply_mutations),read_jsonl(a.closures),read_jsonl(a.authority_changes))
    Path(a.out).write_text("".join(json.dumps(x,separators=(",",":"))+"\n" for x in rows),encoding="utf-8")
    print(json.dumps({"transactions":len(rows),"matches":sum(x["status"]=="match" for x in rows),
        "mismatches":sum(x["status"]=="mismatch" for x in rows),
        "unavailable":sum(x["status"]=="unavailable" for x in rows),
        "blocked":sum(x["status"]=="blocked" for x in rows),
        "status":"independent_transaction_balance_consistency_audit"},indent=2))
if __name__=="__main__": main()
