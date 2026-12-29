#!/usr/bin/env python3
"""Run #15 creator-sell absorption audit. Research-only; no execution or fitting."""
import argparse, json, statistics
from collections import defaultdict
from pathlib import Path

SOL = "11111111111111111111111111111111"

def read(path):
    with Path(path).open(encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if line.strip():
                try: yield json.loads(line)
                except json.JSONDecodeError as e: raise ValueError(f"{path}:{n}: {e}")

def summary(xs):
    xs = [float(x) for x in xs if x is not None]
    if not xs: return {"n": 0, "median": None, "mean": None, "p10": None, "p90": None}
    a = sorted(xs)
    def q(p):
        z = (len(a)-1)*p; i = int(z); j = min(i+1, len(a)-1)
        return a[i] + (a[j]-a[i])*(z-i)
    return {"n":len(a), "median":statistics.median(a), "mean":statistics.mean(a),
            "p10":q(.1), "p90":q(.9)}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("session_dir", type=Path)
    p.add_argument("--output", type=Path)
    a=p.parse_args(); root=a.session_dir
    launches={x["mint"]:x for x in read(root/"launches.jsonl") if x.get("mayhem_mode") is False}
    decisions={x["mint"]:x for x in read(root/"events.jsonl") if x.get("type")=="launch_filter_decision"}
    trades=defaultdict(list)
    for t in read(root/"trade_events.jsonl"):
        if (t.get("mint") not in decisions or t.get("mayhem_mode") is not False
            or t.get("status")!="successful" or t.get("quote_mint")!=SOL): continue
        try:
            vs=int(t.get("virtual_sol_reserves") or 0); vt=int(t.get("virtual_token_reserves") or 0)
            if vs<=0 or vt<=0: continue
            t["_s"]=float(t.get("elapsed_ms") or 0)/1000
            t["_p"]=vs/vt
            t["_sol"]=int(t.get("sol_amount") or 0)/1e9
        except (TypeError,ValueError): continue
        trades[t["mint"]].append(t)
    for ts in trades.values():
        ts.sort(key=lambda t:(t["_s"],int(t.get("slot") or 0),
                              int(t.get("instruction_index") or 0),
                              int(t.get("inner_instruction_index") or 0)))
    rows=[]
    for mint, decision in decisions.items():
        l=launches.get(mint); ts=trades.get(mint,[])
        if not l or not ts: continue
        creator=l.get("creator_arg") or l.get("creator")
        payer=l.get("create_payer") or l.get("create_user")
        if not creator: continue
        w=[t for t in ts if 0<=t["_s"]<=10]
        sells=[t for t in w if t.get("user")==creator and t.get("is_buy") is False]
        ref=[t for t in w if t["_s"]<=10]
        if not ref: continue
        r={"mint":mint,"passed":decision.get("passed"),"creator_sell_10s":bool(sells),
           "creator_sell_sol_10s":sum(t["_sol"] for t in sells),
           "external_buy_sol_10s":sum(t["_sol"] for t in w if t.get("user") not in {creator,payer} and t.get("is_buy") is True),
           "external_sell_sol_10s":sum(t["_sol"] for t in w if t.get("user") not in {creator,payer} and t.get("is_buy") is False),
           "external_net_sol_10s":sum(t["_sol"]*(1 if t.get("is_buy") else -1) for t in w if t.get("user") not in {creator,payer}),
           "external_unique_buyers_10s":len({t["user"] for t in w if t.get("user") not in {creator,payer} and t.get("is_buy") is True})}
        if sells:
            s=sells[0]
            # Exclude same-slot events: transaction_index is absent, so intra-slot order is unknown.
            post=[t for t in ts if t["_s"]>s["_s"] and t.get("slot")!=s.get("slot")
                  and t["_s"]<=s["_s"]+5 and t.get("user") not in {creator,payer}]
            reserve=int(s.get("virtual_sol_reserves") or 0)/1e9
            r.update({"first_creator_sell_s":s["_s"],"first_creator_sell_sol":s["_sol"],
              "creator_sell_pct_post_reserve":s["_sol"]/reserve*100 if reserve>0 else None,
              "post_sell_external_events_5s":len(post),
              "post_sell_external_net_sol_5s":sum(t["_sol"]*(1 if t.get("is_buy") else -1) for t in post),
              "post_sell_external_buyers_5s":len({t["user"] for t in post if t.get("is_buy") is True}),
              "post_sell_price_change_5s_pct":(post[-1]["_p"]/s["_p"]-1)*100 if post else None})
        else:
            r.update({"first_creator_sell_s":None,"first_creator_sell_sol":None,
              "creator_sell_pct_post_reserve":None,"post_sell_external_events_5s":None,
              "post_sell_external_net_sol_5s":None,"post_sell_external_buyers_5s":None,
              "post_sell_price_change_5s_pct":None})
        for h in (30,60,300,600,900,1800):
            if ts[-1]["_s"]>=h:
                prior=[t for t in ts if t["_s"]<=h]
                r[f"return_{h}s_pct"]=(prior[-1]["_p"]/ref[-1]["_p"]-1)*100 if prior else None
            else: r[f"return_{h}s_pct"]=None
        rows.append(r)
    out={"research_only":True,"run_id":52605413809,
      "method":{"creator":"original launch creator_arg, with create payer separately excluded from external flow",
        "quote":"native-SOL sentinel only","price":"virtual SOL reserves / virtual token reserves proxy, not executable PnL",
        "time":"local confirmed notification receipt elapsed_ms",
        "post_sell":"strictly later receipt time, different slot; same-slot events excluded because transaction_index is absent",
        "horizons":"last event at or before horizon, only when at least one event exists at/after horizon"},
      "cohort":{"filter_decisions":len(decisions),"non_mayhem_launches":len(launches),
        "usable_sol_reserve_paths":len(rows),"passed":sum(x["passed"] is True for x in rows),
        "rejected":sum(x["passed"] is False for x in rows)},"groups":{},"rows":rows}
    for label, group in (("passed",[x for x in rows if x["passed"] is True]),
                         ("rejected",[x for x in rows if x["passed"] is False])):
        sells=[x for x in group if x["creator_sell_10s"]]
        out["groups"][label]={"n":len(group),"creator_sell_within_10s":len(sells),
          "external_net_sol_10s":summary(x["external_net_sol_10s"] for x in group),
          "external_unique_buyers_10s":summary(x["external_unique_buyers_10s"] for x in group),
          "creator_sell_sol_10s":summary(x["creator_sell_sol_10s"] for x in sells),
          "creator_sell_pct_post_reserve":summary(x["creator_sell_pct_post_reserve"] for x in sells),
          "post_sell_external_net_sol_5s":summary(x["post_sell_external_net_sol_5s"] for x in sells),
          "post_sell_external_buyers_5s":summary(x["post_sell_external_buyers_5s"] for x in sells),
          "post_sell_price_change_5s_pct":summary(x["post_sell_price_change_5s_pct"] for x in sells),
          "positive_post_sell_net_flow_pct":100*sum((x.get("post_sell_external_net_sol_5s") or 0)>0 for x in sells)/len(sells) if sells else None,
          "positive_post_sell_price_change_pct":100*sum(x["post_sell_price_change_5s_pct"]>0 for x in sells if x.get("post_sell_price_change_5s_pct") is not None)/sum(x.get("post_sell_price_change_5s_pct") is not None for x in sells) if any(x.get("post_sell_price_change_5s_pct") is not None for x in sells) else None,
          "reserve_proxy_returns":{str(h):summary(x[f"return_{h}s_pct"] for x in group) for h in (30,60,300,600,900,1800)}}
    rendered=json.dumps(out,indent=2)+"\n"
    if a.output: a.output.write_text(rendered,encoding="utf-8")
    print(rendered)

if __name__=="__main__": main()
