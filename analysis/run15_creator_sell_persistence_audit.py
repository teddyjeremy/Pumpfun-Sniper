#!/usr/bin/env python3
"""Run #15 persistence check after the first original-creator sell; research-only."""
import argparse, json, statistics
from collections import defaultdict
from pathlib import Path
SOL="11111111111111111111111111111111"

def lines(path):
    with Path(path).open(encoding="utf-8") as f:
        for line in f:
            if line.strip(): yield json.loads(line)

def stats(v):
    v=[float(x) for x in v if x is not None]
    return {"n":len(v),"median":statistics.median(v) if v else None,
            "mean":statistics.mean(v) if v else None,
            "positive_pct":100*sum(x>0 for x in v)/len(v) if v else None}

def main():
    p=argparse.ArgumentParser(); p.add_argument("session_dir",type=Path); p.add_argument("--output",type=Path)
    a=p.parse_args(); root=a.session_dir
    launches={x["mint"]:x for x in lines(root/"launches.jsonl") if x.get("mayhem_mode") is False}
    decisions={x["mint"]:x for x in lines(root/"events.jsonl") if x.get("type")=="launch_filter_decision"}
    by=defaultdict(list)
    for t in lines(root/"trade_events.jsonl"):
        if t.get("mint") not in decisions or t.get("mayhem_mode") is not False or t.get("status")!="successful" or t.get("quote_mint")!=SOL: continue
        try:
            vs=int(t.get("virtual_sol_reserves") or 0); vt=int(t.get("virtual_token_reserves") or 0)
            if vs<=0 or vt<=0: continue
            t["_s"]=float(t.get("elapsed_ms") or 0)/1000; t["_p"]=vs/vt; t["_sol"]=int(t.get("sol_amount") or 0)/1e9
        except (TypeError,ValueError): continue
        by[t["mint"]].append(t)
    groups=defaultdict(list)
    for mint,ts in by.items():
        l=launches.get(mint)
        if not l: continue
        creator=l.get("creator_arg") or l.get("creator"); payer=l.get("create_payer") or l.get("create_user")
        if not creator: continue
        ts.sort(key=lambda t:(t["_s"],int(t.get("slot") or 0),int(t.get("instruction_index") or 0),int(t.get("inner_instruction_index") or 0)))
        sells=[t for t in ts if t["_s"]<=10 and t.get("user")==creator and t.get("is_buy") is False]
        if not sells: continue
        s=sells[0]
        def flow(lo,hi):
            es=[t for t in ts if t["_s"]>s["_s"]+lo and t["_s"]<=s["_s"]+hi and t.get("slot")!=s.get("slot") and t.get("user") not in {creator,payer}]
            return sum(t["_sol"]*(1 if t.get("is_buy") else -1) for t in es),len(es),len({t["user"] for t in es if t.get("is_buy") is True})
        f05,e05,b05=flow(0,5); f515,e515,b515=flow(5,15); f1530,e1530,b1530=flow(15,30)
        ref=[t for t in ts if t["_s"]<=10]
        if not ref: continue
        r={"passed":decisions[mint].get("passed"),"flow_0_5":f05,"events_0_5":e05,"buyers_0_5":b05,
           "flow_5_15":f515,"events_5_15":e515,"buyers_5_15":b515,
           "flow_15_30":f1530,"events_15_30":e1530,"buyers_15_30":b1530}
        for h in (60,300):
            if ts[-1]["_s"]>=h:
                prior=[t for t in ts if t["_s"]<=h]
                r[f"return_{h}s_pct"]=(prior[-1]["_p"]/ref[-1]["_p"]-1)*100 if prior else None
            else: r[f"return_{h}s_pct"]=None
        key=("passed" if r["passed"] is True else "rejected")+"_"
        key+=("positive_0_5_and_5_15" if f05>0 and f515>0 else
              "positive_0_5_then_nonpositive_5_15" if f05>0 else
              "nonpositive_0_5")
        groups[key].append(r)
    out={"research_only":True,"run_id":52605413809,
      "method":"First original creator sell within 10s; external SOL net flow in 0-5s, 5-15s and 15-30s after it. Same-slot events excluded. Returns are SOL reserve proxies from last state <=10s to last state <=60s/300s, only when an event exists at/after horizon.",
      "groups":{}}
    for k,rs in groups.items():
        out["groups"][k]={"n":len(rs),"flow_0_5_sol":stats([r["flow_0_5"] for r in rs]),
          "flow_5_15_sol":stats([r["flow_5_15"] for r in rs]),
          "flow_15_30_sol":stats([r["flow_15_30"] for r in rs]),
          "return_60s_pct":stats([r["return_60s_pct"] for r in rs]),
          "return_300s_pct":stats([r["return_300s_pct"] for r in rs])}
    rendered=json.dumps(out,indent=2)+"\n"
    if a.output: a.output.write_text(rendered,encoding="utf-8")
    print(rendered)
if __name__=="__main__": main()
