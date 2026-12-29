#!/usr/bin/env python3
"""Classify Run 15 creator-sell response states using only observed events.

Research-only. Uses native-SOL quote paths and original launch creator identity.
Receipt-time ordering is not chain execution ordering; same-slot events and
same-receipt-time events after the creator sell are excluded from flow.
Reserve-ratio prices are diagnostics, not executable prices or PnL.
"""
from __future__ import annotations
import argparse, json, statistics
from collections import defaultdict, Counter
from pathlib import Path

SOL = "11111111111111111111111111111111"
RUN_ID = 52605413809

def read(path):
    with Path(path).open(encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, 1):
            if line.strip():
                try: row = json.loads(line)
                except json.JSONDecodeError as exc: raise ValueError(f"{path}:{line_no}: {exc}") from exc
                if not isinstance(row, dict): raise ValueError(f"{path}:{line_no}: expected object")
                yield row

def q(values, p):
    values = sorted(float(x) for x in values if x is not None)
    if not values: return None
    pos=(len(values)-1)*p; lo=int(pos); hi=min(lo+1,len(values)-1)
    return values[lo]+(values[hi]-values[lo])*(pos-lo)

def stats(values):
    values=[float(x) for x in values if x is not None]
    return {"n":len(values),"median":statistics.median(values) if values else None,
            "mean":statistics.mean(values) if values else None,
            "p10":q(values,.1),"positive_pct":100*sum(x>0 for x in values)/len(values) if values else None}

def valid_trade(row, decisions):
    if row.get("mint") not in decisions or row.get("mayhem_mode") is not False:
        return False
    if row.get("status") != "successful" or row.get("quote_mint") != SOL:
        return False
    if type(row.get("is_buy")) is not bool or not isinstance(row.get("user"), str):
        return False
    try:
        vs=int(row.get("virtual_sol_reserves") or 0); vt=int(row.get("virtual_token_reserves") or 0)
        amount=int(row.get("sol_amount") or 0); elapsed=int(row.get("elapsed_ms"))
    except (TypeError,ValueError): return False
    if vs<=0 or vt<=0 or amount<0 or elapsed<0: return False
    row["_ms"]=elapsed; row["_price"]=vs/vt; row["_sol"]=amount/1e9
    return True

def classify_state(flow_0_5, flow_5_15, reserve_change):
    if flow_0_5 <= 0:
        return "creator_sell_nonpositive_immediate_flow"
    if flow_5_15 <= 0:
        return "creator_sell_immediate_absorption_fades"
    if reserve_change is None:
        return "creator_sell_sustained_flow_reserve_unobserved"
    if reserve_change >= 0:
        return "creator_sell_sustained_flow_stable_or_improving_reserve"
    return "creator_sell_sustained_flow_deteriorating_reserve"

def external_flow(events, creator, payer, sell, lo_ms, hi_ms):
    chosen=[e for e in events if sell["_ms"]+lo_ms < e["_ms"] <= sell["_ms"]+hi_ms
            and e.get("slot") != sell.get("slot")
            and isinstance(e.get("user"), str) and e.get("user") not in {creator,payer}]
    net=sum(e["_sol"]*(1 if e.get("is_buy") is True else -1) for e in chosen)
    buyers=len({e.get("user") for e in chosen if e.get("is_buy") is True and e.get("user")})
    return net,len(chosen),buyers

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session_dir",type=Path); parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args(); root=args.session_dir
    launches={x["mint"]:x for x in read(root/"launches.jsonl") if x.get("mayhem_mode") is False}
    decisions={x["mint"]:x for x in read(root/"events.jsonl") if x.get("type")=="launch_filter_decision"}
    trades=defaultdict(list)
    for row in read(root/"trade_events.jsonl"):
        if valid_trade(row,decisions): trades[row["mint"]].append(row)
    for events in trades.values():
        events.sort(key=lambda e:(e["_ms"],int(e.get("slot") or 0),int(e.get("instruction_index") or 0),int(e.get("inner_instruction_index") or 0)))
    rows=[]; excluded=Counter()
    for mint,decision in decisions.items():
        launch=launches.get(mint); events=trades.get(mint,[])
        if not launch or not events: excluded["missing_launch_or_valid_sol_events"]+=1; continue
        creator=launch.get("creator_arg") or launch.get("creator")
        payer=launch.get("create_payer") or launch.get("create_user")
        if not creator: excluded["missing_original_creator"]+=1; continue
        base=[e for e in events if e["_ms"]<=10_000]
        if not base: excluded["missing_10s_reference"]+=1; continue
        reference=base[-1]["_price"]
        creator_sells=[e for e in base if e.get("user")==creator and e.get("is_buy") is False]
        first_sell_ms=min((e["_ms"] for e in creator_sells), default=None)
        first_sells=[e for e in creator_sells if e["_ms"]==first_sell_ms] if first_sell_ms is not None else []
        row={"mint":mint,"passed":decision.get("passed"),"creator_sell_within_10s":bool(creator_sells),
             "reference_elapsed_ms":base[-1]["_ms"],"return_60s_pct":None,"return_300s_pct":None}
        if len(first_sells)>1:
            row.update({"state":"creator_sell_first_receipt_time_ambiguous",
                        "creator_sell_elapsed_ms":first_sell_ms,
                        "external_net_sol_0_5s":None,"external_net_sol_5_15s":None,
                        "external_net_sol_15_30s":None,"reserve_proxy_change_sell_to_15s_pct":None})
        elif creator_sells:
            sell=first_sells[0]
            f05,n05,b05=external_flow(events,creator,payer,sell,0,5000)
            f515,n515,b515=external_flow(events,creator,payer,sell,5000,15000)
            f1530,n1530,b1530=external_flow(events,creator,payer,sell,15000,30000)
            post15=[e for e in events if sell["_ms"]<e["_ms"]<=sell["_ms"]+15000 and e.get("slot")!=sell.get("slot")]
            reserve_change=(post15[-1]["_price"]/sell["_price"]-1)*100 if post15 and events[-1]["_ms"]>=sell["_ms"]+15000 else None
            state=classify_state(f05,f515,reserve_change)
            row.update({"state":state,"creator_sell_elapsed_ms":sell["_ms"],"creator_sell_sol":sell["_sol"],
                        "external_net_sol_0_5s":f05,"external_events_0_5s":n05,"external_buyers_0_5s":b05,
                        "external_net_sol_5_15s":f515,"external_events_5_15s":n515,"external_buyers_5_15s":b515,
                        "external_net_sol_15_30s":f1530,"external_events_15_30s":n1530,"external_buyers_15_30s":b1530,
                        "reserve_proxy_change_sell_to_15s_pct":reserve_change,
                        "reserve_15s_horizon_observed":bool(post15 and events[-1]["_ms"]>=sell["_ms"]+15000)})
        else:
            row.update({"state":"no_creator_sell_within_10s","external_net_sol_0_5s":None,
                        "external_net_sol_5_15s":None,"external_net_sol_15_30s":None,
                        "reserve_proxy_change_sell_to_15s_pct":None})
        for horizon in (60_000,300_000):
            if events[-1]["_ms"]>=horizon:
                eligible=[e for e in events if e["_ms"]<=horizon]
                row[f"return_{horizon//1000}s_pct"]=(eligible[-1]["_price"]/reference-1)*100
        rows.append(row)
    def outcome_slice(subset):
        return {"return_60s_pct":stats([r["return_60s_pct"] for r in subset]),
                "return_300s_pct":stats([r["return_300s_pct"] for r in subset])}
    groups={}
    for state in sorted({r["state"] for r in rows}):
        subset=[r for r in rows if r["state"]==state]
        groups[state]={"n":len(subset),"passed_n":sum(r["passed"] is True for r in subset),
                       "rejected_n":sum(r["passed"] is False for r in subset),
                       "return_60s_pct":stats([r["return_60s_pct"] for r in subset]),
                       "return_300s_pct":stats([r["return_300s_pct"] for r in subset]),
                       "external_net_sol_0_5s":stats([r["external_net_sol_0_5s"] for r in subset]),
                       "external_net_sol_5_15s":stats([r["external_net_sol_5_15s"] for r in subset]),
                       "external_net_sol_15_30s":stats([r["external_net_sol_15_30s"] for r in subset]),
                       "reserve_proxy_change_sell_to_15s_pct":stats([r["reserve_proxy_change_sell_to_15s_pct"] for r in subset]),
                       "passed_outcomes":outcome_slice([r for r in subset if r["passed"] is True]),
                       "rejected_outcomes":outcome_slice([r for r in subset if r["passed"] is False])}
    out={"schema_version":"pumpfun-run15-creator-sell-state-transition-audit-v1","research_only":True,
         "run_id":RUN_ID,"method":{"creator":"original launch creator_arg, fallback creator; create payer excluded from external flow",
         "quote":"native-SOL sentinel only","clock":"collector elapsed_ms receipt time, not chain execution time",
         "ordering":"events strictly later in receipt time and not in creator-sell slot; transaction_index unavailable; tied first-creator-sell receipt times are classified ambiguous",
         "reserve_price":"virtual_sol_reserves / virtual_token_reserves; not executable price or PnL",
         "outcomes":"last observed reserve-ratio state at or before 60s/300s relative to last state at or before 10s; only if an event exists at/after the horizon",
         "classification":"first creator sell within 10s; positive net external SOL in 0-5s and 5-15s; reserve change from creator sell to last distinct-slot event at/before +15s"},
         "cohort":{"filter_decisions":len(decisions),"non_mayhem_launches":len(launches),"valid_sol_trade_mints":len(trades),
                   "included_mints":len(rows),"excluded":dict(excluded)},"groups":groups,"rows":rows}
    args.output.write_text(json.dumps(out,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({"cohort":out["cohort"],"groups":groups},indent=2,sort_keys=True))
if __name__=="__main__": main()
