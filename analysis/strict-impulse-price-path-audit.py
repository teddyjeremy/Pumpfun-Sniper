#!/usr/bin/env python3
"""Strict first-500ms impulse screen and first-10s price-path audit."""
import argparse, json, statistics
from collections import Counter

def load_trades(z):
    return sorted([t for t in z.get("trades", [])
        if t.get("mayhem_mode") is False and t.get("spot_price_sol", 0) > 0],
        key=lambda t: t.get("elapsed_ms", 0))

def screen(z):
    ts=[t for t in load_trades(z) if t.get("elapsed_ms",0)<=500]
    ext=[t for t in ts if not t.get("is_creator_trade")]
    sigs={}
    for t in ext: sigs.setdefault(t.get("signature"),[]).append(t)
    buys={s:g for s,g in sigs.items() if any(t.get("is_buy") is True for t in g)}
    sells={s:g for s,g in sigs.items() if any(t.get("is_buy") is False for t in g)}
    bt=[t for g in buys.values() for t in g if t.get("is_buy") is True]
    wallets={t.get("trader_wallet") for t in bt if t.get("trader_wallet")}
    wvol={}
    for t in bt:
        w=t.get("trader_wallet")
        if w: wvol[w]=wvol.get(w,0)+float(t.get("sol_amount") or 0)
    vol=sum(float(t.get("sol_amount") or 0) for t in bt)
    largest=max(wvol.values(),default=0)
    creator=sum(float(t.get("sol_amount") or 0) for t in ts
                if t.get("is_creator_trade") and t.get("is_buy") is True)
    ok=(len(buys)>=5 and len(wallets)>=4 and len(sells)==0 and vol>=8
        and largest>=4 and vol>0 and largest/vol>=.40 and creator<=1)
    return ok, {"buy_txs":len(buys),"buyers":len(wallets),"sell_txs":len(sells),
        "buy_sol":vol,"largest_sol":largest,"creator_buy_sol":creator}

def simulate(z, delay):
    ts=[t for t in load_trades(z) if not t.get("is_creator_trade")]
    entry=next((t for t in ts if t.get("is_buy") is True and
                t.get("elapsed_ms",0)>=500+delay),None)
    if not entry: return None
    ep=entry["spot_price_sol"]; et=entry["elapsed_ms"]
    xp=ts[-1]["spot_price_sol"]; xt=ts[-1]["elapsed_ms"]; outcome="TIME"
    for t in ts:
        if t["elapsed_ms"]<=et: continue
        move=(t["spot_price_sol"]/ep-1)*100
        if move>=15: outcome,xp,xt="TP",t["spot_price_sol"],t["elapsed_ms"]; break
        if move<=-8: outcome,xp,xt="SL",t["spot_price_sol"],t["elapsed_ms"]; break
    gross=(xp/ep-1)*100
    return {"outcome":outcome,"entry_ms":et,"exit_ms":xt,
            "gross_pct":gross,"net_pct":gross-2.5}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("price_movement_profile_json")
    p.add_argument("--out")
    a=p.parse_args()
    data=json.load(open(a.price_movement_profile_json,encoding="utf-8"))
    rows=[]
    for z in data["per_launch"]:
        ok,features=screen(z)
        if ok:
            rows.append({"mint":z["mint"],"screen":features,
                "simulations":{str(d):simulate(z,d) for d in (0,100,250,500)}})
    result={"candidate_passes":len(rows),"rows":rows,
      "assumptions":"First external buy at/after 500ms+delay; reserve-derived spot marks; first +15%/-8% crossing; 2.5pp round-trip fee proxy. Not executable swap simulation."}
    out=json.dumps(result,indent=2)
    if a.out: open(a.out,"w",encoding="utf-8").write(out)
    print(out)
if __name__=="__main__": main()
