#!/usr/bin/env python3
"""Reproduce deep first-10s structure audit for Dec 21 and Dec 22 artifacts.

python analysis/deep-structure-audit.py --session-a coin_windows_10s.jsonl --session-b trade_events.jsonl
Uses receipt-time ordering and intentionally reports same-slot ambiguity.
"""
import argparse, json, statistics
from collections import defaultdict, Counter

def summary(x):
    if not x: return {"n": 0}
    return {"n":len(x), "mean":statistics.mean(x), "median":statistics.median(x),
            "positive_pct":100*sum(v>0 for v in x)/len(x), "worst":min(x)}

def load_a(path):
    out={}
    for line in open(path):
        w=json.loads(line); es=[]
        for ti,tx in enumerate(w.get("events", [])):
            if tx.get("status") != "successful": continue
            for ii,ix in enumerate(tx.get("trade_instructions", [])):
                a=(ix.get("decoded") or {}).get("args") or {}
                if a.get("mint") != w.get("mint") or a.get("mayhem_mode") is not False: continue
                try:
                    vs=float(a["virtual_sol_reserves"])/1e9; vt=float(a["virtual_token_reserves"])/1e6
                    if vs<=0 or vt<=0: continue
                    es.append(dict(t=float(tx.get("elapsed_ms",0)), p=vs/vt, vs=vs,
                        sol=float(a.get("sol_amount") or a.get("quote_amount") or 0)/1e9,
                        buy=bool(a.get("is_buy")), user=a.get("user"), creator=a.get("creator"),
                        slot=tx.get("slot"), order=(ti,ii)))
                except (KeyError,TypeError,ValueError): pass
        es.sort(key=lambda z:(z["t"],z["order"]))
        if es: out[w["mint"]]=es
    return out

def load_b(path):
    out=defaultdict(list)
    for line in open(path):
        a=json.loads(line)
        if a.get("status")!="successful" or a.get("mayhem_mode") is not False: continue
        try:
            vs=float(a["virtual_sol_reserves"])/1e9; vt=float(a["virtual_token_reserves"])/1e6
            if vs<=0 or vt<=0: continue
            out[a["mint"]].append(dict(t=float(a.get("elapsed_ms",0)),p=vs/vt,vs=vs,
                sol=float(a.get("sol_amount") or a.get("quote_amount") or 0)/1e9,
                buy=bool(a.get("is_buy")),user=a.get("user"),creator=a.get("creator"),
                slot=a.get("slot"),order=(a.get("slot") or 0,a.get("signature") or "")))
        except (KeyError,TypeError,ValueError): pass
    for es in out.values(): es.sort(key=lambda z:(z["t"],str(z["order"])))
    return dict(out)

def creator(es):
    return next((e.get("creator") for e in es if e.get("creator")),None)

def find_signal(es, quiet=False):
    cr=creator(es); ext=[e for e in es if e.get("user")!=cr]
    first2=[e for e in es if e["t"]<=2000]
    if not first2: return None
    ret2=(first2[-1]["p"]/es[0]["p"]-1)*100
    for i,x in enumerate(es):
        t=x["t"]
        if not 2000<=t<=8500: continue
        hist=[z for z in es if t-1000<z["t"]<t]
        recent=[z for z in ext if t-500<z["t"]<=t]
        buys=[z for z in recent if z["buy"]]
        net=sum(z["sol"] for z in buys)-sum(z["sol"] for z in recent if not z["buy"])
        threshold=.50 if quiet else .15
        if (not hist or x["p"]<max(z["p"] for z in hist)*1.005 or
            len(buys)<2 or len({z["user"] for z in buys if z.get("user")})<2 or net<threshold or
            (quiet and ret2>5)): continue
        entry=next((z for z in es[i+1:] if z["t"]>t and z["buy"] and z.get("user")!=cr),None)
        if entry is None: return None
        return x,entry,cr
    return None

def replay(es, sig, delay=0):
    x,entry,cr=sig
    ent=next((z for z in es if z["t"]>x["t"]+delay and z["buy"] and z.get("user")!=cr),None)
    if ent is None: return None
    for z in es:
        if z["t"]<=ent["t"]: continue
        r=(z["p"]/ent["p"]-1)*100
        if r>=8: return r-2.5
        if r<=-5: return r-2.5
    later=[z for z in es if z["t"]>ent["t"]]
    return (later[-1]["p"]/ent["p"]-1)*100-2.5 if later else None

def sell_impact(data):
    rows=[]
    for es in data.values():
        cr=creator(es)
        for i,e in enumerate(es):
            if e["buy"] or e.get("user")==cr or i==0: continue
            p=es[i-1]
            rows.append((e["sol"]/p["vs"]*100,(e["p"]/p["p"]-1)*100))
    bins=[]
    for lo,hi in [(0,.1),(.1,.5),(.5,1),(1,2),(2,5),(5,1e9)]:
        v=[impact for pressure,impact in rows if lo<=pressure<hi]
        bins.append((lo,hi,len(v),statistics.median(v) if v else None))
    return len(rows),bins

def main():
    p=argparse.ArgumentParser(); p.add_argument("--session-a",required=True); p.add_argument("--session-b",required=True); a=p.parse_args()
    for name,data in [("Dec21",load_a(a.session_a)),("Dec22",load_b(a.session_b))]:
        print("\n",name,"mints",len(data),"2plus marks",sum(len(v)>=2 for v in data.values()))
        for label,quiet in [("breakout",False),("quiet_start_second_wave",True)]:
            vals=[];same=[];diff=[]
            for es in data.values():
                sig=find_signal(es,quiet)
                if not sig: continue
                r=replay(es,sig)
                if r is None: continue
                vals.append(r)
                (same if sig[0].get("slot")==sig[1].get("slot") else diff).append(r)
            print(label,"all",summary(vals),"same_slot",summary(same),"different_slot",summary(diff))
            if label=="quiet_start_second_wave":
                for delay in (100,250,500):
                    d=[replay(es,sig,delay) for es in data.values() if (sig:=find_signal(es,True))]
                    print("delay_ms",delay,summary([v for v in d if v is not None]))
        n,bins=sell_impact(data);print("external_sells",n,"pressure_impact_bins",bins)

if __name__=="__main__": main()
