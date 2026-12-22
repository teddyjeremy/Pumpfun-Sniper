#!/usr/bin/env python3
"""Dynamic first-10s regime replay. Research only; no transactions are sent."""
import argparse, collections, json, math, statistics
LAMPORTS, TOKEN_SCALE = 1_000_000_000, 1_000_000

def jsonl(path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip(): yield json.loads(line)

def load_profile(path):
    d=json.load(open(path,encoding="utf-8")); out=[]
    for launch in d.get("per_launch",[]):
        ev=[]
        for z in launch.get("trades",[]):
            if z.get("mayhem_mode") is not False: continue
            try:
                t=float(z["elapsed_ms"]); x=float(z["virtual_sol_reserves_sol"]); y=float(z["virtual_token_reserves"])
                sol=float(z["sol_amount"]); tok=float(z["token_amount"]); buy=bool(z["is_buy"])
                if not 0<=t<10000 or min(x,y)<=0: continue
                ev.append(dict(t=t,buy=buy,sol=sol,xpre=x-sol if buy else x+sol,ypre=y+tok if buy else y-tok,
                    xpost=x,ypost=y,fbps=int(z.get("fee_bps") or 0),cbps=int(z.get("creator_fee_bps") or 0),
                    wallet=z.get("trader_wallet"),creator=z.get("creator_wallet"),sig=z.get("signature"),
                    ix=z.get("instruction_index"),inner=z.get("inner_instruction_index")))
            except (KeyError,TypeError,ValueError): pass
        if ev: out.append((launch.get("mint"),ev))
    return out

def load_events(path):
    d=collections.defaultdict(list)
    for z in jsonl(path):
        if z.get("status")!="successful" or z.get("mayhem_mode") is not False: continue
        try:
            t=float(z["elapsed_ms"]); x=int(z["virtual_sol_reserves"])/LAMPORTS
            y=int(z["virtual_token_reserves"])/TOKEN_SCALE; sol=int(z["sol_amount"])/LAMPORTS
            tok=int(z["token_amount"])/TOKEN_SCALE; buy=bool(z["is_buy"])
            if not 0<=t<10000 or min(x,y)<=0: continue
            d[z["mint"]].append(dict(t=t,buy=buy,sol=sol,xpre=x-sol if buy else x+sol,ypre=y+tok if buy else y-tok,
                xpost=x,ypost=y,fbps=int(z.get("fee_basis_points") or 0),cbps=int(z.get("creator_fee_basis_points") or 0),
                wallet=z.get("user"),creator=z.get("creator"),sig=z.get("signature"),
                ix=z.get("instruction_index"),inner=z.get("inner_instruction_index")))
        except (KeyError,TypeError,ValueError): pass
    return list(d.items())

def safe(raw):
    by=collections.defaultdict(list)
    for e in raw: by[e["t"]].append(e)
    out=[]
    for t,es in by.items():
        # Exclude receipt-time collisions across signatures; same-signature instructions are ordered by ix.
        if len({e.get("sig") for e in es})>1: continue
        out.append(sorted(es,key=lambda e:(e.get("ix") or -1,e.get("inner") or -1))[-1])
    return sorted(out,key=lambda e:e["t"])

def sigm(x): return 1/(1+math.exp(-max(-30,min(30,x))))

def features(raw):
    e=safe([x for x in raw if x["t"]<=2000])
    if len(e)<3:return None
    creator=next((x["creator"] for x in e if x.get("creator")),None)
    ext=[x for x in e if x.get("wallet") and x["wallet"]!=creator]
    buys=[x for x in ext if x["buy"]]; sells=[x for x in ext if not x["buy"]]
    if not buys:return None
    first,last=e[0],e[-1]
    if min(first["xpost"],first["ypost"],last["xpost"],last["ypost"])<=0:return None
    ret=(last["xpost"]/last["ypost"])/(first["xpost"]/first["ypost"])-1
    depth=max(first["xpost"],1e-9); bv=sum(x["sol"] for x in buys); sv=sum(x["sol"] for x in sells)
    wallets=collections.Counter()
    for x in buys: wallets[x["wallet"]]+=x["sol"]
    late=[x for x in ext if 1500<x["t"]<=2000]; early=[x for x in ext if x["t"]<=1500]
    ln=sum(x["sol"] if x["buy"] else -x["sol"] for x in late)
    en=sum(x["sol"] if x["buy"] else -x["sol"] for x in early)
    return dict(ret=ret,net=(bv-sv)/depth,sell=sv/depth,buyers=len(wallets),
        top=max(wallets.values(),default=0)/max(bv,1e-12),late=ln/depth,accel=(ln-en/3)/depth)

def classify(f):
    breadth=min(1,f["buyers"]/4); decentral=max(0,1-f["top"])
    sell_health=max(0,1-min(1,f["sell"]/.06))
    flow=sigm((f["net"]-.018)/.018); price=sigm((f["ret"]-.035)/.065)
    late=sigm((f["late"]-.004)/.012); accel=sigm(f["accel"]/.015)
    scores=[]
    if f["ret"]>=.12 and f["net"]>=.025 and f["buyers"]>=3:
        scores.append(("expansion",.34*flow+.25*price+.20*breadth+.11*decentral+.10*sell_health))
    if .015<=f["ret"]<.12 and f["net"]>=.012 and f["buyers"]>=2:
        scores.append(("controlled",.36*flow+.20*price+.22*breadth+.12*decentral+.10*sell_health))
    if f["ret"]<.04 and f["late"]>.008 and f["accel"]>0 and f["buyers"]>=2:
        scores.append(("second_wave",.32*late+.24*accel+.18*breadth+.14*decentral+.12*sell_health))
    if not scores:return "no_trade",0
    state,score=max(scores,key=lambda x:x[1])
    return (state,score) if score>=.56 and f["top"]<=.88 and f["sell"]<=.08 else ("no_trade",score)

def fee(n,bps): return (n*bps+9999)//10000 if bps else 0
def buy_tokens(spend,x,y,pbps,cbps):
    net=spend*10000//(10000+pbps+cbps); costs=fee(net,pbps)+fee(net,cbps)
    if net+costs>spend: net-=net+costs-spend
    return (net-1)*y//(x+net-1) if net>1 and x>0 and y>0 else None
def sell_tokens(tokens,e):
    gross=tokens*round(e["xpost"]*LAMPORTS)//(round(e["ypost"]*TOKEN_SCALE)+tokens)
    return max(0,gross-fee(gross,e["fbps"])-fee(gross,e["cbps"]))

def run(data,label):
    stake=round(LAMPORTS/58); rows=[]; diag=collections.Counter()
    for mint,raw in data:
        raw=[e for e in raw if e["xpre"]>0 and e["ypre"]>0 and e["xpost"]>0 and e["ypost"]>0]
        f=features(raw)
        if not f: diag["insufficient_features"]+=1; continue
        state,score=classify(f); diag[state]+=1
        if state=="no_trade": continue
        ev=safe(raw); creator=next((e["creator"] for e in ev if e.get("creator")),None)
        entries=[e for e in ev if e["t"]>=2100 and e["buy"] and e.get("wallet") and e["wallet"]!=creator]
        if not entries: diag["no_entry"]+=1; continue
        ent=entries[0]; tokens=buy_tokens(stake,round(ent["xpre"]*LAMPORTS),round(ent["ypre"]*TOKEN_SCALE),ent["fbps"],ent["cbps"])
        if not tokens: diag["bad_entry"]+=1; continue
        exitrow=None
        for e in ev:
            if e["t"]<=ent["t"]:continue
            proceeds=sell_tokens(tokens,e); ret=(proceeds-130000)/stake-1
            if ret>=.08: exitrow=(e,"TP",ret); break
            if ret<=-.05: exitrow=(e,"SL",ret); break
        if exitrow is None:
            later=[e for e in ev if e["t"]>ent["t"]]
            if not later: diag["no_exit_mark"]+=1; continue
            e=later[-1]; exitrow=(e,"TIME",(sell_tokens(tokens,e)-130000)/stake-1)
        e,kind,ret=exitrow
        rows.append(dict(session=label,mint=mint,state=state,score=score,entry_ms=ent["t"],exit_ms=e["t"],exit=kind,
            net_pct=ret*100,relative_net=f["net"],price_change_pct=f["ret"]*100,buyers=f["buyers"],top_wallet_share=f["top"],relative_sell=f["sell"]))
    v=[x["net_pct"] for x in rows]
    summary=dict(session=label,launches=len(data),entries=len(rows),mean_pct=statistics.mean(v) if v else None,
        median_pct=statistics.median(v) if v else None,positive_pct=100*sum(x>0 for x in v)/len(v) if v else None,
        worst_pct=min(v) if v else None,tp=sum(x["exit"]=="TP" for x in rows),sl=sum(x["exit"]=="SL" for x in rows),
        time=sum(x["exit"]=="TIME" for x in rows),states={})
    for state in ("expansion","controlled","second_wave"):
        a=[x["net_pct"] for x in rows if x["state"]==state]
        summary["states"][state]=dict(n=len(a),mean_pct=statistics.mean(a) if a else None,
            median_pct=statistics.median(a) if a else None,positive_pct=100*sum(x>0 for x in a)/len(a) if a else None)
    return summary,rows,dict(diag)

def main():
    p=argparse.ArgumentParser();p.add_argument("--dec21-profile");p.add_argument("--dec22-early");p.add_argument("--dec22-new");p.add_argument("--out",default="dynamic-regime-results.json");a=p.parse_args()
    sessions=[]
    if a.dec21_profile:sessions.append(("dec21",load_profile(a.dec21_profile)))
    if a.dec22_early:sessions.append(("dec22_early",load_events(a.dec22_early)))
    if a.dec22_new:sessions.append(("dec22_new",load_events(a.dec22_new)))
    result={"strategy":"dynamic-regime-v0.1","research_only":True,"assumptions":{"feature_window_ms":2000,"entry_after_ms":2100,"stake_usd":1,"sol_usd":58,"network_fee_lamports_per_side":65000,"tp_pct":8,"sl_pct":5,"mayhem_excluded":True,"same-time_cross-signature_events_excluded":True},"sessions":[],"diagnostics":{},"trades":[]}
    for label,data in sessions:
        s,r,d=run(data,label);result["sessions"].append(s);result["diagnostics"][label]=d;result["trades"]+=r
    with open(a.out,"w") as f:json.dump(result,f,indent=2)
    print(json.dumps({"sessions":result["sessions"],"diagnostics":result["diagnostics"]},indent=2))
if __name__=="__main__":main()
