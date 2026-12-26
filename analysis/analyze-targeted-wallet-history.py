#!/usr/bin/env python3
"""Decode targeted Helius full transactions into wallet transfer relationships.

Only successful transactions from the targeted backfill are processed. A direct
transfer is evidence of a flow, not proof of ownership or intent. Same-slot
ordering is resolved only when transactionIndex permits it.
"""
import argparse
import csv
import json
import os
from collections import defaultdict


ALPHABET="123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
SYSTEM_PROGRAM="11111111111111111111111111111111"
TOKEN_PROGRAMS={
    "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
    "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb",
}


def b58decode(value):
    number=0
    for char in value:
        number=number*58+ALPHABET.index(char)
    body=number.to_bytes((number.bit_length()+7)//8,"big") if number else b""
    return b"\x00"*(len(value)-len(value.lstrip("1")))+body


def as_int(value):
    try:
        return int(value)
    except (TypeError,ValueError):
        return None


def write_csv(path,rows,fields):
    with open(path,"w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def classify_order(slot,transaction_index,first):
    if first is None:
        return "recipient_not_in_trade_index"
    first_slot=first.get("first_trade_slot")
    if slot is None or first_slot is None:
        return "unknown_order"
    if slot < first_slot:
        return "strictly_pre_first_observed_trade"
    if slot > first_slot:
        return "after_first_observed_trade"
    first_index=as_int(first.get("first_transaction_index"))
    if transaction_index is not None and first_index is not None:
        if transaction_index < first_index:
            return "pre_first_trade_same_slot_by_transaction_index"
        if transaction_index > first_index:
            return "after_first_trade_same_slot_by_transaction_index"
    return "same_slot_order_ambiguous"


def account_key(keys,index):
    try:
        return keys[int(index)]
    except (TypeError,ValueError,IndexError):
        return None


def decode_transaction_transfers(record):
    tx_record=record.get("transaction_record") or {}
    transaction=tx_record.get("transaction") or {}
    message=transaction.get("message") or {}
    meta=tx_record.get("meta") or {}
    static_keys=message.get("accountKeys") or []
    loaded=meta.get("loadedAddresses") or {}
    keys=static_keys+(loaded.get("writable") or [])+(loaded.get("readonly") or [])
    pre={as_int(b.get("accountIndex")):b for b in meta.get("preTokenBalances") or []}
    post={as_int(b.get("accountIndex")):b for b in meta.get("postTokenBalances") or []}
    instructions=[]
    for outer,ix in enumerate(message.get("instructions") or []):
        instructions.append((outer,None,ix))
    for group in meta.get("innerInstructions") or []:
        outer=as_int(group.get("index"))
        for inner,ix in enumerate(group.get("instructions") or []):
            instructions.append((outer,inner,ix))

    fee_payer=static_keys[0] if static_keys else None
    signature=record.get("signature")
    slot=as_int(record.get("slot"))
    tx_index=as_int(record.get("transaction_index"))
    output=[]
    unresolved_token_owner=0

    for outer,inner,ix in instructions:
        program_id=account_key(keys,ix.get("programIdIndex"))
        accounts=ix.get("accounts") or []
        try:
            data=b58decode(ix.get("data") or "")
        except (ValueError,TypeError):
            continue
        if program_id==SYSTEM_PROGRAM and len(data)>=12 and int.from_bytes(data[:4],"little")==2 and len(accounts)>=2:
            sender=account_key(keys,accounts[0])
            recipient=account_key(keys,accounts[1])
            amount=int.from_bytes(data[4:12],"little")
            if sender and recipient and amount:
                output.append({
                    "kind":"native","sender":sender,"recipient":recipient,
                    "mint":None,"amount_lamports":amount,"raw_token_amount":None,
                    "decimals":None,"fee_payer":fee_payer,"slot":slot,
                    "transaction_index":tx_index,"signature":signature,
                    "outer_instruction_index":outer,"inner_instruction_index":inner,
                    "program_id":program_id,"instruction_tag":2,
                })
            continue

        if program_id not in TOKEN_PROGRAMS or not data:
            continue
        tag=data[0]
        sender=recipient=mint=None
        amount=decimals=None
        if tag==3 and len(data)>=9 and len(accounts)>=3:
            source_index=as_int(accounts[0])
            destination_index=as_int(accounts[1])
            authority_index=as_int(accounts[2])
            source_balance=pre.get(source_index) or post.get(source_index) or {}
            destination_balance=post.get(destination_index) or pre.get(destination_index) or {}
            sender=source_balance.get("owner") or account_key(keys,authority_index)
            recipient=destination_balance.get("owner")
            mint=source_balance.get("mint") or destination_balance.get("mint")
            amount=int.from_bytes(data[1:9],"little")
            decimals=(source_balance.get("uiTokenAmount") or destination_balance.get("uiTokenAmount") or {}).get("decimals")
        elif tag in (12,26) and len(data)>=10 and len(accounts)>=4:
            source_index=as_int(accounts[0])
            mint_index=as_int(accounts[1])
            destination_index=as_int(accounts[2])
            authority_index=as_int(accounts[3])
            source_balance=pre.get(source_index) or post.get(source_index) or {}
            destination_balance=post.get(destination_index) or pre.get(destination_index) or {}
            sender=source_balance.get("owner") or account_key(keys,authority_index)
            recipient=destination_balance.get("owner")
            mint=account_key(keys,mint_index)
            amount=int.from_bytes(data[1:9],"little")
            decimals=data[9]
        else:
            continue
        if not sender or not recipient:
            unresolved_token_owner+=1
            continue
        output.append({
            "kind":"token","sender":sender,"recipient":recipient,"mint":mint,
            "amount_lamports":None,"raw_token_amount":amount,"decimals":decimals,
            "fee_payer":fee_payer,"slot":slot,"transaction_index":tx_index,
            "signature":signature,"outer_instruction_index":outer,
            "inner_instruction_index":inner,"program_id":program_id,
            "instruction_tag":tag,
        })
    return output,unresolved_token_owner


def aggregate(rows,keys,amount_field):
    groups=defaultdict(list)
    for row in rows:
        groups[tuple(row.get(k) for k in keys)].append(row)
    result=[]
    for key,items in groups.items():
        slots=[r["slot"] for r in items if r.get("slot") is not None]
        signatures=sorted({r["signature"] for r in items if r.get("signature")})
        result.append({
            **dict(zip(keys,key)),
            "transfer_events":len(items),
            "distinct_signatures":len(signatures),
            "total_amount":sum(r.get(amount_field) or 0 for r in items),
            "first_slot":min(slots) if slots else None,
            "last_slot":max(slots) if slots else None,
            "signatures_sample":"|".join(signatures[:10]),
        })
    return result


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--transactions",required=True)
    ap.add_argument("--targets",required=True)
    ap.add_argument("--wallet-index",required=True)
    ap.add_argument("--output-dir",required=True)
    args=ap.parse_args()
    os.makedirs(args.output_dir,exist_ok=True)

    with open(args.targets,encoding="utf-8") as f:
        target_config=json.load(f)
    with open(args.wallet_index,encoding="utf-8") as f:
        index=json.load(f)
    target_roles={r["address"]:r.get("role") for r in target_config.get("targets",[])}
    wallets=index.get("wallets") or {}
    wallet_mints={(r["wallet"],r["mint"]):r for r in index.get("wallet_mints") or []}

    # First pass: resolve transaction indexes for first-observed TradeEvent signatures
    # when those signatures also occur in the targeted history response.
    first_signatures={r.get("first_trade_signature") for r in wallets.values() if r.get("first_trade_signature")}
    first_signatures.update(r.get("first_trade_signature") for r in wallet_mints.values() if r.get("first_trade_signature"))
    first_tx_indexes={}
    transaction_count=0
    with open(args.transactions,encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            transaction_count+=1
            record=json.loads(line)
            if record.get("signature") in first_signatures:
                first_tx_indexes[record["signature"]]=as_int(record.get("transaction_index"))
    for first in wallets.values():
        sig=first.get("first_trade_signature")
        if sig in first_tx_indexes:
            first["first_transaction_index"]=first_tx_indexes[sig]
    for first in wallet_mints.values():
        sig=first.get("first_trade_signature")
        if sig in first_tx_indexes:
            first["first_transaction_index"]=first_tx_indexes[sig]

    transfer_events=[]
    unresolved_token_owner=0
    transaction_count=0
    transactions_with_index=0
    with open(args.transactions,encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            record=json.loads(line)
            transaction_count+=1
            if as_int(record.get("transaction_index")) is not None:
                transactions_with_index+=1
            decoded,unresolved=decode_transaction_transfers(record)
            unresolved_token_owner+=unresolved
            queried=record.get("queried_wallets") or []
            for transfer in decoded:
                recipient=transfer["recipient"]
                if transfer["kind"]=="native":
                    first=wallets.get(recipient)
                    transfer["recipient_first_trade_slot"]=first.get("first_trade_slot") if first else None
                    transfer["recipient_first_trade_action"]=first.get("first_trade_action") if first else None
                    transfer["order_vs_recipient_first_trade"]=classify_order(
                        transfer.get("slot"),transfer.get("transaction_index"),first)
                else:
                    first=wallet_mints.get((recipient,transfer.get("mint")))
                    transfer["recipient_first_trade_slot"]=first.get("first_trade_slot") if first else None
                    transfer["recipient_first_trade_action"]=first.get("first_trade_action") if first else None
                    transfer["order_vs_recipient_first_trade"]=classify_order(
                        transfer.get("slot"),transfer.get("transaction_index"),first)
                transfer["sender_target_role"]=target_roles.get(transfer["sender"])
                transfer["recipient_target_role"]=target_roles.get(transfer["recipient"])
                transfer["queried_wallets"]="|".join(queried)
                if (transfer["sender"] in wallets or transfer["recipient"] in wallets
                        or transfer["sender"] in target_roles or transfer["recipient"] in target_roles):
                    transfer_events.append(transfer)

    pre_native=[r for r in transfer_events if r["kind"]=="native"
                and r["order_vs_recipient_first_trade"] in {
                    "strictly_pre_first_observed_trade","pre_first_trade_same_slot_by_transaction_index"}]
    pre_token=[r for r in transfer_events if r["kind"]=="token"
               and r["order_vs_recipient_first_trade"] in {
                   "strictly_pre_first_observed_trade","pre_first_trade_same_slot_by_transaction_index"}]
    same_slot=[r for r in transfer_events
               if r["order_vs_recipient_first_trade"]=="same_slot_order_ambiguous"]
    native_edges=aggregate(pre_native,["sender","recipient"],"amount_lamports")
    token_edges=aggregate(pre_token,["sender","recipient","mint"],"raw_token_amount")

    fields=["kind","sender","recipient","mint","amount_lamports","raw_token_amount","decimals",
            "fee_payer","slot","transaction_index","signature","outer_instruction_index",
            "inner_instruction_index","program_id","instruction_tag","recipient_first_trade_slot",
            "recipient_first_trade_action","order_vs_recipient_first_trade",
            "sender_target_role","recipient_target_role","queried_wallets"]
    write_csv(os.path.join(args.output_dir,"targeted_wallet_transfer_events.csv"),transfer_events,fields)
    write_csv(os.path.join(args.output_dir,"pretrade_native_transfer_edges.csv"),native_edges,
              ["sender","recipient","transfer_events","distinct_signatures","total_amount",
               "first_slot","last_slot","signatures_sample"])
    write_csv(os.path.join(args.output_dir,"pretrade_token_handoff_edges.csv"),token_edges,
              ["sender","recipient","mint","transfer_events","distinct_signatures","total_amount",
               "first_slot","last_slot","signatures_sample"])

    summary={
        "targeted_history_transactions":transaction_count,
        "transactions_with_transaction_index":transactions_with_index,
        "decoded_transfer_events_involving_known_traders":len(transfer_events),
        "decoded_native_transfer_events":sum(r["kind"]=="native" for r in transfer_events),
        "decoded_token_transfer_events":sum(r["kind"]=="token" for r in transfer_events),
        "pre_first_trade_native_transfer_events":len(pre_native),
        "pre_first_trade_native_transfer_edges":len(native_edges),
        "pre_first_trade_same_mint_token_transfer_events":len(pre_token),
        "pre_first_trade_same_mint_token_handoff_edges":len(token_edges),
        "same_slot_ambiguous_transfer_events":len(same_slot),
        "token_transfers_with_unresolved_owner":unresolved_token_owner,
        "wallet_index_wallets":len(wallets),
        "wallet_index_wallet_mints":len(wallet_mints),
        "target_wallets":len(target_roles),
        "warnings":[
            "Native/token transfers are direct flow evidence, not proof of beneficial ownership or intent.",
            "First observed trade is ordered by slot then receipt time; transaction_index is absent in original TradeEvents.",
            "Same-slot ordering is resolved only when the first trade signature was found in the targeted history response.",
            "Targeted history is bounded to selected wallets and slot windows; absence is not evidence of no relationship.",
            "Token transfers are matched to owner addresses through pre/post token balances; unresolved owners are excluded from wallet-to-wallet edges."
        ]
    }
    with open(os.path.join(args.output_dir,"targeted_wallet_transfer_analysis_summary.json"),"w",encoding="utf-8") as f:
        json.dump(summary,f,indent=2)
    print(json.dumps(summary,indent=2))


if __name__=="__main__":
    main()
