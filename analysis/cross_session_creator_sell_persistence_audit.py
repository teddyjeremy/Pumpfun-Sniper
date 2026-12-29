#!/usr/bin/env python3
"""Cross-session exact-chain replay of external responses after creator net selling.

Uses paired decision examples and exact reserve-chain states from Run 13 and
Session 5. Cumulative creator net sell and external net SOL are computed only
through each decision's own chain position. The first two later external events
are identified by changes in cumulative external net SOL. Outcomes are
constant-product reserve quote proxies with the recorded protocol+creator fee
schedule; network fees, slippage and execution latency are excluded.
"""
from __future__ import annotations
import argparse, json, statistics
from collections import defaultdict, Counter
from pathlib import Path


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, 1):
            if line.strip():
                try: row=json.loads(line)
                except json.JSONDecodeError as exc: raise ValueError(f"{path}:{line_no}: {exc}") from exc
                if not isinstance(row,dict): raise ValueError(f"{path}:{line_no}: expected object")
                yield row

def sell_fee_adjusted_bps(decision, successor):
    entry_fee=decision.get("entry_fee_bps"); exit_fee=successor.get("fee_bps")
    tokens=decision.get("fee_adjusted_entry_token_quote"); stake=decision.get("stake_lamports")
    if entry_fee is None or exit_fee is None or tokens is None or not stake: return None
    token_amount=int(tokens); sol_reserves=int(successor["post_virtual_sol_reserves"])
    token_reserves=int(successor["post_virtual_token_reserves"])
    if token_amount<=0 or sol_reserves<=0 or token_reserves<=0: return None
    gross=token_amount*sol_reserves//(token_reserves+token_amount)
    net=gross*(10_000-int(exit_fee))//10_000
    return (net-int(stake))*10_000/int(stake)

def external_sequence_label(first_delta, second_delta):
    return ("buy" if first_delta > 0 else "sell") + "_then_" + ("buy" if second_delta > 0 else "sell")

def reserve_change_pct(before, after):
    a=before.get("entry_state_post_reserves"); b=after.get("entry_state_post_reserves")
    if not (isinstance(a,list) and len(a)==2 and isinstance(b,list) and len(b)==2): return None
    if min(a[0],a[1],b[0],b[1])<=0: return None
    return ((b[0]/b[1])/(a[0]/a[1])-1)*100

def stats(values):
    xs=sorted(float(v) for v in values if v is not None)
    if not xs: return {"n":0,"median":None,"mean":None,"p10":None,"positive_pct":None}
    p=0.1*(len(xs)-1); lo=int(p); hi=min(lo+1,len(xs)-1)
    return {"n":len(xs),"median":statistics.median(xs),"mean":statistics.mean(xs),
            "p10":xs[lo]+(xs[hi]-xs[lo])*(p-lo),
            "positive_pct":100*sum(v>0 for v in xs)/len(xs)}

def analyze_session(session_id, decisions_path, states_path):
    states={(r.get("chain_component_id"),r.get("chain_position")):r
            for r in read_jsonl(states_path)}
    components=defaultdict(list)
    total=0
    for row in read_jsonl(decisions_path):
        total+=1
        cid=row.get("as_of_chain_component_id")
        # The first reconstructed linear component is the consistent per-mint sample.
        if isinstance(cid,str) and cid.endswith(":1"):
            components[cid].append(row)
    rows=[]; coverage=Counter()
    for cid, decisions in components.items():
        decisions.sort(key=lambda d:d.get("as_of_chain_position",-1))
        crossing_index=None; previous_creator_net=0.0
        for index,decision in enumerate(decisions):
            value=(decision.get("features") or {}).get("launch_creator_net_sell_sol")
            if value is None: continue
            if value>0 and previous_creator_net<=0:
                crossing_index=index; break
            previous_creator_net=value
        if crossing_index is None:
            coverage["no_positive_creator_net_sell_crossing"]+=1; continue
        creator_sell_state=decisions[crossing_index]
        creator_features=creator_sell_state.get("features") or {}
        baseline_external=creator_features.get("external_net_sol")
        if baseline_external is None:
            coverage["creator_cross_external_flow_missing"]+=1; continue
        external_states=[]; previous_external=baseline_external
        for decision in decisions[crossing_index+1:]:
            value=(decision.get("features") or {}).get("external_net_sol")
            if value is None: continue
            delta=value-previous_external
            if abs(delta)>1e-12:
                external_states.append((decision,delta))
                previous_external=value
                if len(external_states)==2: break
        if not external_states:
            coverage["no_first_external_event_after_creator_sell"]+=1; continue
        if len(external_states)<2:
            coverage["no_second_external_event_after_creator_sell"]+=1; continue
        first,first_delta=external_states[0]; second,second_delta=external_states[1]
        first_state=states.get((cid,first.get("as_of_chain_position",-1)+1))
        second_state=states.get((cid,second.get("as_of_chain_position",-1)+1))
        first_edge=sell_fee_adjusted_bps(first,first_state) if first_state else None
        second_edge=sell_fee_adjusted_bps(second,second_state) if second_state else None
        if first_edge is None: coverage["first_response_successor_fee_unresolved"]+=1
        if second_edge is None: coverage["second_response_successor_fee_unresolved"]+=1
        sequence=external_sequence_label(first_delta,second_delta)
        rows.append({
            "session_id":session_id,"mint":creator_sell_state.get("mint"),
            "creator_sell_crossing_position":creator_sell_state.get("as_of_chain_position"),
            "creator_net_sell_sol_at_crossing":creator_features.get("launch_creator_net_sell_sol"),
            "first_external_delta_sol":first_delta,"second_external_delta_sol":second_delta,
            "external_sequence":sequence,
            "reserve_change_creator_sell_to_first_external_pct":reserve_change_pct(creator_sell_state,first),
            "reserve_change_first_to_second_external_pct":reserve_change_pct(first,second),
            "fee_adjusted_first_successor_bps_after_first_external":first_edge,
            "fee_adjusted_first_successor_bps_after_second_external":second_edge,
            "paired_edge_change_bps":(second_edge-first_edge if first_edge is not None and second_edge is not None else None),
        })
    groups={}
    for sequence in sorted({r["external_sequence"] for r in rows}):
        subset=[r for r in rows if r["external_sequence"]==sequence]
        groups[sequence]={"mints":len(subset),
            "reserve_change_creator_sell_to_first_external_pct":stats([r["reserve_change_creator_sell_to_first_external_pct"] for r in subset]),
            "reserve_change_first_to_second_external_pct":stats([r["reserve_change_first_to_second_external_pct"] for r in subset]),
            "fee_adjusted_first_successor_bps_after_first_external":stats([r["fee_adjusted_first_successor_bps_after_first_external"] for r in subset]),
            "fee_adjusted_first_successor_bps_after_second_external":stats([r["fee_adjusted_first_successor_bps_after_second_external"] for r in subset]),
            "paired_edge_change_bps":stats([r["paired_edge_change_bps"] for r in subset])}
    return {"session_id":session_id,"decision_count":total,"first_component_mints":len(components),
            "creator_sell_response_mints_with_two_external_events":len(rows),
            "coverage_exclusions":dict(coverage),"groups":groups,"rows":rows}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run13-dir",type=Path,required=True)
    p.add_argument("--session5-dir",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    sessions=[analyze_session("run13",a.run13_dir/"decision_examples.jsonl",a.run13_dir/"chain_states.jsonl"),
              analyze_session("session5",a.session5_dir/"decision_examples.jsonl",a.session5_dir/"chain_states.jsonl")]
    combined={}
    for sequence in sorted({k for s in sessions for k in s["groups"]}):
        subset=[r for s in sessions for r in s["rows"] if r["external_sequence"]==sequence]
        combined[sequence]={"mints":len(subset),
            "fee_adjusted_first_successor_bps_after_first_external":stats([r["fee_adjusted_first_successor_bps_after_first_external"] for r in subset]),
            "fee_adjusted_first_successor_bps_after_second_external":stats([r["fee_adjusted_first_successor_bps_after_second_external"] for r in subset]),
            "paired_edge_change_bps":stats([r["paired_edge_change_bps"] for r in subset])}
    out={"schema_version":"pumpfun-cross-session-creator-sell-persistence-audit-v1",
         "research_only":True,"sessions":sessions,"combined_sequence_summary":combined,
         "method":{"creator_state":"first decision in first linear component where cumulative launch_creator_net_sell_sol crosses from <=0 to >0",
         "external_event":"first and second later exact-chain states where cumulative external_net_sol changes; sign of each delta classifies external buy or sell",
         "outcome":"first successor constant-product reserve quote, with recorded protocol+creator fee schedules on both legs; no network fee, priority fee, slippage or latency",
         "ordering":"exact reconstructed linear reserve-chain position, not wall-clock; ambiguous reserve components were already excluded upstream",
         "interpretation":"descriptive cross-session replication; no strategy authorization or threshold fitting"}}
    a.output.write_text(json.dumps(out,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({"sessions":[{"session_id":s["session_id"],"first_component_mints":s["first_component_mints"],
          "usable_mints":s["creator_sell_response_mints_with_two_external_events"],"coverage_exclusions":s["coverage_exclusions"],"groups":s["groups"]} for s in sessions],
          "combined":combined},indent=2,sort_keys=True))
if __name__=="__main__": main()
