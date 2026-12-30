#!/usr/bin/env python3
"""Run16 entry-quality ranking diagnostic; retrospective research only."""
import argparse,json,statistics
from collections import defaultdict
from pathlib import Path
FEE=65000
def load(p):
    with open(p,encoding="utf-8") as f:
        for line in f:
            if line.strip(): yield json.loads(line)
def quote(t,s,k,fee):
    try:
        t,s,k,fee=map(int,(t,s,k,fee))
        if min(t,s,k)<=0 or not 0<=fee<10000:return None
        return (t*s//(k+t))*(10000-fee)//10000
    except (TypeError,ValueError):return None
def metric(ts):
    v=[x["net_bps"] for x in ts if x["net_bps"] is not None];w=sum(x>0 for x in v);l=len(v)-w
    return {"signals":len(ts),"resolved":len(v),"unresolved":len(ts)-len(v),"wins":w,"losses":l,
      "win_loss_ratio":round(w/l,3) if l else None,"win_rate_pct":round(w/len(v)*100,2) if v else None,
      "mean_net_pct":round(statistics.mean(v)/100,2) if v else None,"median_net_pct":round(statistics.median(v)/100,2) if v else None,
      "ge_50pct":sum(x>=5000 for x in v)}
def ranks(v):
    ix=sorted(range(len(v)),key=lambda i:(v[i],i));r=[0.0]*len(v)
    for n,i in enumerate(ix):r[i]=n/(len(v)-1) if len(v)>1 else 0
    return r
def run(dp,sp):
    D=defaultdict(dict);S=defaultdict(dict)
    for d in load(dp):
        c,p=d.get("as_of_chain_component_id"),d.get("as_of_chain_position")
        if c and isinstance(p,int):D[c][p]=d
    for s in load(sp):S[s["chain_component_id"]][int(s["chain_position"])]=s
    first={}
    for c,st in S.items():
        if 0 not in st:continue
        m=st[0]["mint"];key=(int(st[0]["slot"]),c)
        if m not in first or key<first[m][0]:first[m]=(key,c)
    ts=[]
    for m,(_,c) in first.items():
        d,s1=D[c].get(1),S[c].get(1)
        if not d or not s1:continue
        f=d.get("features",{});res=d.get("entry_state_post_reserves") or [];flow=f.get("external_net_sol")
        if len(res)!=2 or not res[0] or not isinstance(flow,(int,float)):continue
        pressure=flow/(res[0]/1e9)
        if pressure<=.10:continue
        ex=None;xp=None
        for q in sorted(p for p in D[c] if p>1):
            ef=D[c][q].get("features",{})
            if ef.get("recent_5_event_external_count")==5 and isinstance(ef.get("recent_5_event_external_net_sol"),(int,float)) and ef["recent_5_event_external_net_sol"]<=0 and isinstance(ef.get("recent_5_event_external_sell_count"),int) and ef["recent_5_event_external_sell_count"]>=2 and q in S[c]:
                ex=S[c][q];xp=q;break
        net=None
        if ex:
            out=quote(d.get("fee_adjusted_entry_token_quote"),ex.get("post_virtual_sol_reserves"),ex.get("post_virtual_token_reserves"),ex.get("fee_bps"));stake=d.get("stake_lamports")
            if out is not None and isinstance(stake,int) and stake>0:net=(out-stake)*10000/stake-2*FEE*10000/stake
        ts.append({"mint":m,"entry_slot":int(s1["slot"]),"exit_slot":int(ex["slot"]) if ex else None,"net_bps":net,
          "pressure":pressure,"buy_sol":f.get("external_buy_sol",0),"momentum":f.get("reserve_spot_price_change",0),
          "buyers":f.get("unique_external_buyers",0),"top_buyer_share":f.get("top_buyer_share",1),
          "creator_net_sell":f.get("launch_creator_net_sell_sol",0)})
    ts.sort(key=lambda t:(t["entry_slot"],t["mint"]))
    feats={"pressure":[t["pressure"] for t in ts],"buyer_count":[t["buyers"] for t in ts],
      "external_buy_sol":[t["buy_sol"] for t in ts],"reserve_momentum":[t["momentum"] for t in ts],
      "lower_creator_selling":[-t["creator_net_sell"] for t in ts]}
    rr={k:ranks(v) for k,v in feats.items()}
    scores={"pressure_only":rr["pressure"],"buyer_count_only":rr["buyer_count"],
      "pressure_buy_momentum":[(rr["pressure"][i]+rr["external_buy_sol"][i]+rr["reserve_momentum"][i])/3 for i in range(len(ts))],
      "pressure_buy_momentum_creator":[(rr["pressure"][i]+rr["external_buy_sol"][i]+rr["reserve_momentum"][i]+rr["lower_creator_selling"][i])/4 for i in range(len(ts))]}
    diag={}
    for name,sc in scores.items():
        order=sorted(range(len(ts)),key=lambda i:(-sc[i],ts[i]["mint"]))
        diag[name]={"top_k":{str(k):metric([ts[i] for i in order[:k]]) for k in (10,15,20,25,30,35,40)},
          "warning":"Same-cohort retrospective top-k only; in-sample, tie-sensitive, not deployable."}
    active=[];accepted=[];blocked=[]
    for t in ts:
        active=[a for a in active if a["exit_slot"] is None or a["exit_slot"]>=t["entry_slot"]]
        if len(active)>=3:blocked.append(t)
        else:accepted.append(t);active.append(t)
    return {"schema":"run16-entry-quality-ranking-diagnostic-v1",
      "assumptions":{"pressure_gt":0.10,"entry_position":1,"exit":"first later exact five-event window with net external SOL <=0 and at least two external sells",
        "execution":"constant-product reserve quote proxy; 65,000 lamports network fee each side",
        "ranking":"entry-known fields only; top-k comparison is retrospective and cannot be used as a live selection policy"},
      "all_strict_pressure":metric(ts),"chronological_max3":metric(accepted),"chronological_max3_blocked":metric(blocked),
      "ranking_diagnostics":diag,"trades":ts}
def main():
    p=argparse.ArgumentParser();p.add_argument("--decisions",required=True);p.add_argument("--states",required=True);p.add_argument("--out",required=True);a=p.parse_args()
    r=run(a.decisions,a.states);Path(a.out).write_text(json.dumps(r,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in r.items() if k!="trades"},indent=2))
if __name__=="__main__":main()
