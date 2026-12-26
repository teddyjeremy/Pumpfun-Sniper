#!/usr/bin/env python3
"""Build first-observed trade indexes for wallet and wallet/mint relationships."""
import argparse
import json


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--trade-events",required=True)
    ap.add_argument("--output",required=True)
    args=ap.parse_args()
    wallets={}
    wallet_mints={}
    rows=0
    with open(args.trade_events,encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                r=json.loads(line)
            except json.JSONDecodeError:
                continue
            if r.get("status")!="successful" or not r.get("user") or not r.get("mint"):
                continue
            try:
                slot=int(r["slot"])
            except (KeyError,TypeError,ValueError):
                continue
            rows+=1
            wallet=r["user"]
            mint=r["mint"]
            signature=r.get("signature")
            receipt=r.get("received_at") or ""
            item={
                "first_trade_slot":slot,
                "first_trade_signature":signature,
                "first_trade_action":"buy" if r.get("is_buy") else "sell",
                "first_trade_receipt_time":receipt,
                "transaction_index":r.get("transaction_index"),
            }
            prior=wallets.get(wallet)
            if prior is None or (slot,receipt,signature or "") < (
                prior["first_trade_slot"],prior["first_trade_receipt_time"],prior.get("first_trade_signature") or ""):
                wallets[wallet]=item
            key=(wallet,mint)
            prior=wallet_mints.get(key)
            if prior is None or (slot,receipt,signature or "") < (
                prior["first_trade_slot"],prior["first_trade_receipt_time"],prior.get("first_trade_signature") or ""):
                wallet_mints[key]=item
    result={
        "trade_event_rows_considered":rows,
        "unique_wallets":len(wallets),
        "unique_wallet_mint_pairs":len(wallet_mints),
        "ordering_note":"first observed by slot then local receipt time; transaction_index is null in the archived TradeEvents",
        "wallets":wallets,
        "wallet_mints":[{"wallet":w,"mint":m,**v} for (w,m),v in wallet_mints.items()],
    }
    with open(args.output,"w",encoding="utf-8") as f:
        json.dump(result,f,separators=(",",":"))
    print(json.dumps({k:v for k,v in result.items() if k not in {"wallets","wallet_mints"}},indent=2))


if __name__ == "__main__":
    main()
