#!/usr/bin/env python3
"""Estimate first-10s wallet realised P&L and test its walk-forward predictive value."""
import argparse, collections, json, statistics
ap=argparse.ArgumentParser(); ap.add_argument("tape_jsonl"); args=ap.parse_args()
positions=collections.defaultdict(list); prices=collections.defaultdict(list); creators={}; launch={}
for line in open(args.tape_jsonl,encoding="utf-8"):
    x=json.loads(line); mint=x.get("mint"); t=x.get("elapsed_ms")
    if not mint or t is None or x.get("status")!="successful" or not 0<=float(t)<=10000: continue
    if x.get("received_at"): launch[mint]=min(launch.get(mint,x["received_at"]),x["received_at"])
    for ix in x.get("trade_instructions",[]):
        a=ix.get("decoded",{}).get("args",{})
        if a.get("mint")!=mint or a.get("mayhem_mode") is True: continue
        if "create" in x.get("classification",[]) and a.get("creator"): creators[mint]=a["creator"]
        w=a.get("user"); vs=float(a.get("virtual_sol_reserves",0) or 0); vt=float(a.get("virtual_token_reserves",0) or 0)
        if not w: continue
        if vs>0 and vt>0: prices[mint].append((float(t),w,a.get("is_buy") is True,vs/vt))
        positions[(mint,w)].append({"t":float(t),"buy":a.get("is_buy") is True,
          "sol":float(a.get("sol_amount",0) or 0)/1e9,"tokens":float(a.get("token_amount",0) or 0)/1e6})
# First-buy final-mark outcomes, one per wallet/mint.
market={}
for mint,events in prices.items():
    events.sort(key=lambda z:z[0]); seen=set()
    for i,(t,w,buy,price) in enumerate(events):
        if not buy or not w or w==creators.get(mint) or w in seen: continue
        seen.add(w); future=events[i+1:]
        if future: market[(mint,w)]=(future[-1][3]/price-1)*100
realized=[]
for (mint,w),events in positions.items():
    if w==creators.get(mint): continue
    events.sort(key=lambda e:e["t"]); qty=cost=profit=sold_cost=0.0; first_buy=None
    for e in events:
        if e["buy"]:
            if first_buy is None: first_buy=e
            qty+=e["tokens"]; cost+=e["sol"]
        elif qty>0 and e["tokens"]>0:
            sold=min(qty,e["tokens"]); basis=sold*(cost/qty); proceeds=e["sol"]*(sold/e["tokens"])
            profit+=proceeds-basis; sold_cost+=basis; qty-=sold; cost-=basis
    if first_buy and sold_cost>0 and (mint,w) in market:
        realized.append({"mint":mint,"wallet":w,"launch":launch.get(mint,""),
          "t":first_buy["t"],"realized_pct":100*profit/sold_cost,"realized_sol":profit,"next_spot_pct":market[(mint,w)]})
realized.sort(key=lambda x:(x["launch"],x["t"]))
print("realised_sell_positions",len(realized),"wallets",len({x["wallet"] for x in realized}),"mints",len({x["mint"] for x in realized}))
positive=[x for x in realized if x["realized_pct"]>0]; nonpositive=[x for x in realized if x["realized_pct"]<=0]
for name,arr in [("positive_realised",positive),("nonpositive_realised",nonpositive)]:
    print(name,{"n":len(arr),"mean_realised_pct":round(statistics.mean(x["realized_pct"] for x in arr),2),
      "median_realised_pct":round(statistics.median(x["realized_pct"] for x in arr),2),
      "sum_realised_sol":round(sum(x["realized_pct"]*0+x.get("realized_sol",0) for x in arr),4) if arr else 0})
history=collections.defaultdict(list); scored=[]
for x in realized:
    prior=history[x["wallet"]]
    if prior: scored.append((x,list(prior)))
    prior.append(x["realized_pct"])
for name,fn in [("prior mean realised >0",lambda h:statistics.mean(h)>0),
 ("prior mean realised >10%",lambda h:statistics.mean(h)>10),
 ("prior profitable rate >=60%",lambda h:sum(v>0 for v in h)/len(h)>=.6),
 ("prior mean realised <=0",lambda h:statistics.mean(h)<=0)]:
    arr=[x for x,h in scored if fn(h)]
    if arr: print(name,{"n":len(arr),"mean_next_spot_pct":round(statistics.mean(x["next_spot_pct"] for x in arr),2),
      "median_next_spot_pct":round(statistics.median(x["next_spot_pct"] for x in arr),2),
      "positive_next_pct":round(100*sum(x["next_spot_pct"]>0 for x in arr)/len(arr),1)})
