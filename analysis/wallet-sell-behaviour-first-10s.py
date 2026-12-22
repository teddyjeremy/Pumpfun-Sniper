#!/usr/bin/env python3
"""Audit external wallet first-10s buy/sell behaviour from reconstructed_tape.jsonl."""
import argparse, collections, json, statistics

ap=argparse.ArgumentParser()
ap.add_argument("tape_jsonl")
args=ap.parse_args()
by=collections.defaultdict(list); creators={}; launch={}
for line in open(args.tape_jsonl,encoding="utf-8"):
    x=json.loads(line); mint=x.get("mint"); t=x.get("elapsed_ms")
    if not mint or t is None or x.get("status")!="successful" or not 0<=float(t)<=10000: continue
    if x.get("received_at"): launch[mint]=min(launch.get(mint,x["received_at"]),x["received_at"])
    for ix in x.get("trade_instructions",[]):
        a=ix.get("decoded",{}).get("args",{})
        if a.get("mint")!=mint or a.get("mayhem_mode") is True: continue
        if "create" in x.get("classification",[]) and a.get("creator"): creators[mint]=a["creator"]
        vs=float(a.get("virtual_sol_reserves",0) or 0); vt=float(a.get("virtual_token_reserves",0) or 0)
        if vs>0 and vt>0 and a.get("user"):
            by[mint].append({"t":float(t),"wallet":a["user"],"buy":a.get("is_buy") is True,
                "price":vs/vt,"sol":float(a.get("sol_amount",0) or 0)/1e9,
                "tokens":float(a.get("token_amount",0) or 0)/1e6})

obs=[]
for mint,events in by.items():
    events.sort(key=lambda e:e["t"])
    wallets=collections.defaultdict(list)
    for e in events:
        if e["wallet"]!=creators.get(mint): wallets[e["wallet"]].append(e)
    for wallet,arr in wallets.items():
        buys=[e for e in arr if e["buy"]]
        if not buys: continue
        first=buys[0]; held=0; first_sell=None; sold_fraction=None
        for e in arr:
            if e["t"]<first["t"]: continue
            if e["buy"]: held+=e["tokens"]
            else:
                sold_now=min(e["tokens"],held)
                if first_sell is None:
                    first_sell=e
                    sold_fraction=sold_now/max(held,1e-12)
                held=max(0,held-e["tokens"])
        later=[e for e in events if e["t"]>first["t"]]
        if not later: continue
        after_sell=[e["price"] for e in events if first_sell and e["t"]>first_sell["t"]]
        obs.append({"mint":mint,"wallet":wallet,"launch":launch.get(mint,""),"t":first["t"],
          "ret":(later[-1]["price"]/first["price"]-1)*100,
          "mfe":(max(e["price"] for e in later)/first["price"]-1)*100,
          "mae":(min(e["price"] for e in later)/first["price"]-1)*100,
          "sell_delay":first_sell["t"]-first["t"] if first_sell else None,
          "sell_fraction":sold_fraction,
          "sell_ret":(first_sell["price"]/first["price"]-1)*100 if first_sell else None,
          "post_sell_ret":(after_sell[-1]/first_sell["price"]-1)*100 if after_sell else None})
obs.sort(key=lambda x:(x["launch"],x["t"]))
def summary(name,arr):
    if not arr: print(name,{"n":0}); return
    print(name,{"n":len(arr),"mints":len({x["mint"] for x in arr}),
      "mean_ret_pct":round(statistics.mean(x["ret"] for x in arr),2),
      "median_ret_pct":round(statistics.median(x["ret"] for x in arr),2),
      "positive_pct":round(100*sum(x["ret"]>0 for x in arr)/len(arr),1),
      "median_mfe_pct":round(statistics.median(x["mfe"] for x in arr),2),
      "median_mae_pct":round(statistics.median(x["mae"] for x in arr),2)})
print("observations",len(obs),"wallets",len({x["wallet"] for x in obs}),"mints",len({x["mint"] for x in obs}))
summary("any first sell",[x for x in obs if x["sell_delay"] is not None])
summary("no sell in window",[x for x in obs if x["sell_delay"] is None])
summary("first sell <=500ms",[x for x in obs if x["sell_delay"] is not None and x["sell_delay"]<=500])
summary("first sell <=1s",[x for x in obs if x["sell_delay"] is not None and x["sell_delay"]<=1000])
summary("first sell >1s",[x for x in obs if x["sell_delay"] is not None and x["sell_delay"]>1000])
summary("first sell fraction <80%",[x for x in obs if x["sell_fraction"] is not None and x["sell_fraction"]<.8])
summary("first sell fraction >=80%",[x for x in obs if x["sell_fraction"] is not None and x["sell_fraction"]>=.8])
# Same-mint, near-simultaneous first-buy comparison controls for launch quality and much of launch-age bias.
pairs=[]
for mint in {x["mint"] for x in obs}:
    arr=[x for x in obs if x["mint"]==mint]
    sold=[x for x in arr if x["sell_delay"] is not None]
    held=[x for x in arr if x["sell_delay"] is None]
    for s in sold:
        for h in held:
            if abs(s["t"]-h["t"])<=250: pairs.append((s,h))
print("same_mint_first_buys_within_250ms_sold_vs_no_sell",{"pairs":len(pairs),
 "sold_mean_ret_pct":round(statistics.mean(s["ret"] for s,h in pairs),2) if pairs else None,
 "no_sell_mean_ret_pct":round(statistics.mean(h["ret"] for s,h in pairs),2) if pairs else None,
 "median_no_sell_minus_sold_pct":round(statistics.median(h["ret"]-s["ret"] for s,h in pairs),2) if pairs else None,
 "no_sell_better_pct":round(100*sum(h["ret"]>s["ret"] for s,h in pairs)/len(pairs),1) if pairs else None})
# Causal wallet history: score current signal only with previous observed first-sell behaviours.
history=collections.defaultdict(list); scored=[]
for x in obs:
    prior=history[x["wallet"]]
    if len(prior)>=2:
        delays=[z["sell_delay"] for z in prior if z["sell_delay"] is not None]
        fractions=[z["sell_fraction"] for z in prior if z["sell_fraction"] is not None]
        scored.append((x,len(prior),statistics.median(delays) if delays else None,
                       statistics.median(fractions) if fractions else None))
    prior.append(x)
for name,predicate in [
 ("prior median sell delay <=1s",lambda z:z[2] is not None and z[2]<=1000),
 ("prior median sell fraction >=80%",lambda z:z[3] is not None and z[3]>=.8),
 ("prior median sell delay >1s",lambda z:z[2] is not None and z[2]>1000)]:
    chosen={}
    for z in scored:
        if z[1]>=2 and predicate(z): chosen.setdefault(z[0]["mint"],z[0])
    summary("walkforward earliest per mint: "+name,list(chosen.values()))
