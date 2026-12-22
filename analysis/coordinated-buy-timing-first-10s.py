#!/usr/bin/env python3
"""Measure first-10s external buy arrival and repeat-buy timing from reconstructed_tape.jsonl."""
import argparse, collections, json, statistics

def quant(xs):
    xs=sorted(xs)
    if not xs:return {"n":0}
    def q(p): return xs[round((len(xs)-1)*p)]
    return {"n":len(xs),"median_ms":q(.5),"p10_ms":q(.1),"p25_ms":q(.25),
            "p75_ms":q(.75),"p90_ms":q(.9),
            **{f"pct_le_{v}ms":100*sum(x<=v for x in xs)/len(xs) for v in (10,50,100,250,500,1000)}}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("tape_jsonl")
    ap.add_argument("--out")
    args=ap.parse_args()
    rows=[]; creator={}
    with open(args.tape_jsonl,encoding="utf-8") as f:
        for line in f:
            x=json.loads(line)
            if "create" in x.get("classification",[]):
                for ix in x.get("trade_instructions",[]):
                    a=ix.get("decoded",{}).get("args",{})
                    if a.get("mint")==x.get("mint") and a.get("creator"):
                        creator[x["mint"]]=a["creator"]; break
            if x.get("status")!="successful" or not 0<=float(x.get("elapsed_ms",-1))<=10000: continue
            for ix in x.get("trade_instructions",[]):
                a=ix.get("decoded",{}).get("args",{})
                if a.get("mint")!=x.get("mint") or a.get("is_buy") is not True or a.get("mayhem_mode") is True: continue
                w=a.get("user")
                if not w or w==creator.get(x["mint"]): continue
                rows.append({"mint":x["mint"],"wallet":w,"t":float(x["elapsed_ms"]),
                             "slot":x.get("slot"),"sig":x.get("signature")})
    by=collections.defaultdict(list)
    seen=set()
    for x in rows:
        k=(x["mint"],x["wallet"],x["sig"])
        if k not in seen: seen.add(k); by[x["mint"]].append(x)
    firsts={}; inter=[]; first_second=[]; first_times=[]; second_abs=[]; same_slot=[]; diff_slot=[]
    repeat_delays=[]; repeated_wallet_mints=0; pairs=collections.defaultdict(list)
    active=0
    for mint,ts in by.items():
        ts.sort(key=lambda x:(x["t"],x["slot"] or 0,x["sig"] or ""))
        wallet_first={}
        for x in ts: wallet_first.setdefault(x["wallet"],x)
        seq=sorted(wallet_first.values(),key=lambda x:(x["t"],x["slot"] or 0,x["sig"] or ""))
        if not seq: continue
        active+=1; first_times.append(seq[0]["t"])
        if len(seq)>1:
            first_second.append(seq[1]["t"]-seq[0]["t"]); second_abs.append(seq[1]["t"])
        for a,b in zip(seq,seq[1:]):
            gap=b["t"]-a["t"]; inter.append(gap)
            (same_slot if a["slot"]==b["slot"] else diff_slot).append(gap)
        for i,a in enumerate(seq):
            for b in seq[i+1:]:
                pair=tuple(sorted((a["wallet"],b["wallet"])))
                pairs[pair].append(abs(a["t"]-b["t"]))
        wallet_events=collections.defaultdict(list)
        for x in ts: wallet_events[x["wallet"]].append(x)
        for wallet,arr in wallet_events.items():
            if len(arr)>1:
                repeated_wallet_mints+=1
                repeat_delays.extend(x["t"]-arr[0]["t"] for x in arr[1:])
    pair_obs=[g for vals in pairs.values() if len(vals)>=2 for g in vals]
    result={
      "buy_events":len(rows),"mint_keys":len(by),"active_mints":active,
      "first_buyer_arrival":quant(first_times),
      "first_to_second_distinct_wallet_gap":quant(first_second),
      "second_wallet_absolute_launch_age":quant(second_abs),
      "adjacent_first_buyer_gaps":quant(inter),
      "adjacent_first_buyer_same_slot":quant(same_slot),
      "adjacent_first_buyer_different_slot":quant(diff_slot),
      "repeat_wallet_buy_delays":quant(repeat_delays),
      "wallet_mint_cases_with_repeat_buys":repeated_wallet_mints,
      "repeated_wallet_pairs_count":sum(len(v)>=2 for v in pairs.values()),
      "repeated_pair_launch_gap_observations":quant(pair_obs),
      "caveat":"Receipt-time gaps, not chain-time; no transaction index or bundle metadata. Co-occurrence is not proof of coordination."
    }
    out=json.dumps(result,indent=2)
    if args.out: open(args.out,"w",encoding="utf-8").write(out)
    print(out)
if __name__=="__main__": main()
