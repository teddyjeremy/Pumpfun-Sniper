#!/usr/bin/env python3
"""Chronological Run16 strict-pressure capacity replay; reserve-proxy research only."""
import argparse,json,statistics
from collections import defaultdict,deque
from pathlib import Path
SLOT_SECONDS=.4
def read(p):
    with open(p,encoding="utf-8") as f:
        for line in f:
            if line.strip(): yield json.loads(line)
def quote(tokens,sol,token,fee):
    try:
        tokens,sol,token,fee=map(int,(tokens,sol,token,fee))
        if min(tokens,sol,token)<=0 or not 0<=fee<10000:return None
        return (tokens*sol//(token+tokens))*(10000-fee)//10000
    except (TypeError,ValueError):return None
def net(entry,state):
    out=quote(entry.get("fee_adjusted_entry_token_quote"),state.get("post_virtual_sol_reserves"),state.get("post_virtual_token_reserves"),state.get("fee_bps"))
    stake=entry.get("stake_lamports")
    if out is None or not isinstance(stake,int) or stake<=0:return None
    return (out-stake)*10000/stake-2*65000*10000/stake
def summary(ts):
    v=[t["net_bps"] for t in ts if t["net_bps"] is not None]
    w=sum(x>0 for x in v);l=len(v)-w
    return {"accepted":len(ts),"resolved":len(v),"unresolved":len(ts)-len(v),"wins":w,"losses":l,
      "win_loss_ratio":w/l if l else None,"win_rate":w/len(v) if v else None,
      "mean_net_pct":statistics.mean(v)/100 if v else None,"median_net_pct":statistics.median(v)/100 if v else None,
      "trades_ge_20pct":sum(x>=2000 for x in v),"trades_ge_30pct":sum(x>=3000 for x in v),
      "trades_ge_40pct":sum(x>=4000 for x in v),"trades_ge_50pct":sum(x>=5000 for x in v)}
def portfolio(candidates,max_concurrent,max_per_30m):
    active=[]; admitted=deque(); accepted=[]; blocked_capacity=blocked_unresolved=blocked_rate=peak=0
    for c in candidates:
        slot=c["entry_slot"]
        active=[x for x in active if x["exit_slot"] is None or x["exit_slot"]>=slot]
        while admitted and slot-admitted[0]>=4500:admitted.popleft()
        if len(admitted)>=max_per_30m:blocked_rate+=1;continue
        if len(active)>=max_concurrent:
            if any(x["exit_slot"] is None for x in active):blocked_unresolved+=1
            else:blocked_capacity+=1
            continue
        accepted.append(c);active.append(c);admitted.append(slot);peak=max(peak,len(active))
    return {"peak_concurrent":peak,"blocked_capacity":blocked_capacity,"blocked_unresolved":blocked_unresolved,
      "blocked_rate_limit":blocked_rate,"performance":summary(accepted),"accepted_trades":accepted}
def run(dp,sp,max_concurrent=3,max_age_seconds=300):
    states=defaultdict(dict)
    for s in read(sp):states[s["chain_component_id"]][int(s["chain_position"])]=s
    decisions=defaultdict(dict);earliest={}
    for d in read(dp):
        c=d.get("as_of_chain_component_id");p=d.get("as_of_chain_position");m=d.get("mint")
        if not c or not isinstance(p,int) or not m:continue
        decisions[c][p]=d;first=states.get(c,{}).get(0)
        if first:
            k=(int(first.get("slot",2**63-1)),c)
            if m not in earliest or k<earliest[m][0]:earliest[m]=(k,c)
    candidates=[];strict=0
    for m,(_,c) in earliest.items():
        d=decisions[c].get(1);s0=states[c].get(0);s1=states[c].get(1)
        if not d or not s0 or not s1:continue
        reserves=d.get("entry_state_post_reserves") or [];flow=d.get("features",{}).get("external_net_sol")
        if len(reserves)!=2 or not reserves[0] or not isinstance(flow,(int,float)):continue
        pressure=flow/(reserves[0]/1e9)
        if pressure<=.10:continue
        strict+=1;entry_slot=int(s1["slot"]);age=max(0,entry_slot-int(s0["slot"]))*SLOT_SECONDS
        if age>max_age_seconds:continue
        ex=None;xp=None
        for q in sorted(x for x in decisions[c] if x>1):
            f=decisions[c][q].get("features",{})
            if f.get("recent_5_event_external_count")==5 and isinstance(f.get("recent_5_event_external_net_sol"),(int,float)) and f["recent_5_event_external_net_sol"]<=0 and isinstance(f.get("recent_5_event_external_sell_count"),int) and f["recent_5_event_external_sell_count"]>=2 and q in states[c]:
                ex=states[c][q];xp=q;break
        candidates.append({"mint":m,"entry_slot":entry_slot,"age_seconds_estimate":age,"pressure_ratio":pressure,
          "exit_slot":int(ex["slot"]) if ex else None,"exit_pos":xp,"net_bps":net(d,ex) if ex else None})
    candidates.sort(key=lambda x:(x["entry_slot"],x["mint"]))
    scenarios=[]
    for rate in (10**9,10,5):
        r=portfolio(candidates,max_concurrent,rate)
        scenarios.append({"max_entries_per_30m":None if rate==10**9 else rate,
          "peak_concurrent":r["peak_concurrent"],"blocked_capacity":r["blocked_capacity"],
          "blocked_unresolved":r["blocked_unresolved"],"blocked_rate_limit":r["blocked_rate_limit"],
          "performance":r["performance"]})
    base=portfolio(candidates,max_concurrent,10**9)
    return {"schema":"run16-strict-pressure-chronological-capacity-v1",
      "assumptions":{"pressure_ratio_strictly_gt":.10,"entry_position":1,"max_concurrent":max_concurrent,
       "max_entry_age_seconds":max_age_seconds,"slot_seconds_assumed":SLOT_SECONDS,
       "rolling_30m_slots":4500,"same_slot_order":"unknown; deterministic mint sort",
       "unresolved_positions":"remain open and consume capacity through replay end",
       "exit":"first later exact 5-event window with net external SOL <=0 and at least 2 external sells",
       "execution":"constant-product reserve quote proxy; 65,000 lamports network fee each side; not SDK fills"},
      "candidate_counts":{"strict_pressure_before_age_gate":strict,"after_age_gate":len(candidates)},
      "signal_only":summary(candidates),"max3_concurrent":{k:v for k,v in base.items() if k!="accepted_trades"},
      "scenario_sweep":scenarios,
      "trades":[{k:t[k] for k in ("mint","entry_slot","exit_slot","age_seconds_estimate","pressure_ratio","exit_pos","net_bps")} for t in base["accepted_trades"]]}
def main():
    p=argparse.ArgumentParser();p.add_argument("--decisions",required=True);p.add_argument("--states",required=True);p.add_argument("--out",required=True)
    p.add_argument("--max-concurrent",type=int,default=3);p.add_argument("--max-age-seconds",type=float,default=300);a=p.parse_args()
    r=run(a.decisions,a.states,a.max_concurrent,a.max_age_seconds);Path(a.out).write_text(json.dumps(r,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in r.items() if k!="trades"},indent=2))
if __name__=="__main__":main()
