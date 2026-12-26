#!/usr/bin/env python3
"""Reconstruct Pump bonding-curve trade order from exact reserve transitions.

Receipt timestamps are never used to choose an edge. They are retained only as
availability/diagnostic metadata. Ambiguous branches and cycles are reported,
not greedily resolved.
"""
import argparse, json
from collections import defaultdict, Counter, deque
from pathlib import Path

def as_int(v):
    try: return int(v)
    except (TypeError, ValueError): return None

def load_events(path):
    events=[]
    with open(path, encoding="utf-8") as f:
        for line_no,line in enumerate(f,1):
            if not line.strip(): continue
            r=json.loads(line)
            if r.get("status") != "successful" or r.get("mayhem_mode") is True: continue
            x,y,sol,tok=map(as_int,(r.get("virtual_sol_reserves"),r.get("virtual_token_reserves"),r.get("sol_amount"),r.get("token_amount")))
            if None in (x,y,sol,tok): continue
            pre=(x-sol,y+tok) if r.get("is_buy") else (x+sol,y-tok)
            post=(x,y)
            if min(*pre,*post)<0: continue
            r["_line"]=line_no; r["_pre"]=pre; r["_post"]=post
            r["_eligible_price_transition"] = sol > 0 and tok > 0 and min(*pre,*post) > 0
            events.append(r)
    seen={}; unique=[]; duplicate_conflicts=[]
    for r in events:
        key=(r.get("mint"),r.get("signature"),r.get("instruction_index"),r.get("inner_instruction_index"))
        prior=seen.get(key)
        if prior is None:
            seen[key]=r; unique.append(r)
        elif (prior["_pre"],prior["_post"],prior.get("is_buy"),prior.get("sol_amount"),prior.get("token_amount")) != (r["_pre"],r["_post"],r.get("is_buy"),r.get("sol_amount"),r.get("token_amount")):
            duplicate_conflicts.append({"key":key,"first_line":prior["_line"],"conflict_line":r["_line"]})
    return unique, duplicate_conflicts

def reconstruct(events, tolerance=0):
    by_mint=defaultdict(list)
    for idx,r in enumerate(events):
        if r.get("_eligible_price_transition"): by_mint[r.get("mint")].append(idx)
    all_edges=[]; node_chain={}; component_details=[]
    for mint, ids in by_mint.items():
        premap=defaultdict(list)
        for j in ids: premap[events[j]["_pre"]].append(j)
        out=defaultdict(list); inc=defaultdict(list)
        for i in ids:
            px,py=events[i]["_post"]
            if tolerance==0: candidates=premap.get((px,py),[])
            else:
                candidates=[]
                for (qx,qy), js in premap.items():
                    if abs(px-qx)<=tolerance and abs(py-qy)<=tolerance: candidates.extend(js)
            for j in candidates:
                if i!=j: out[i].append(j); inc[j].append(i); all_edges.append((i,j))
        adj=defaultdict(set)
        for i,js in out.items():
            for j in js: adj[i].add(j); adj[j].add(i)
        seen=set(); comp_no=0
        for seed in ids:
            if seed in seen: continue
            q=[seed]; seen.add(seed); comp=[]
            while q:
                a=q.pop(); comp.append(a)
                for b in adj[a]:
                    if b not in seen: seen.add(b); q.append(b)
            comp_no+=1
            branch=any(len(out[x])>1 or len(inc[x])>1 for x in comp)
            indeg={x:len(inc[x]) for x in comp}; roots=[x for x in comp if indeg[x]==0]
            work=deque(roots); visited=0
            while work:
                x=work.popleft(); visited+=1
                for y in out[x]:
                    indeg[y]-=1
                    if indeg[y]==0: work.append(y)
            cyclic=visited < len(comp)
            cid=f"{mint}:{comp_no}"
            for x in comp: node_chain[x]=cid
            ordered=[]
            if not branch and not cyclic and len(roots)==1:
                current=roots[0]; visited_path=set()
                while current not in visited_path:
                    visited_path.add(current); ordered.append(current)
                    if len(out[current])!=1: break
                    current=out[current][0]
            status="linear" if not branch and not cyclic and len(ordered)==len(comp) else "ambiguous"
            component_details.append({"mint":mint,"component_id":cid,"event_count":len(comp),
                "edge_count":sum(len(out[x]) for x in comp),"branch":branch,"cycle":cyclic,
                "status":status,"roots":len(roots),"sinks":sum(not out[x] for x in comp),
                "ordered_indices":ordered if status=="linear" else [],"event_indices":sorted(comp)})
    return by_mint, all_edges, node_chain, component_details

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("trade_events",type=Path)
    ap.add_argument("--out",type=Path,default=Path("reserve-transition-output"))
    ap.add_argument("--tolerances",default="0,1,10,100")
    args=ap.parse_args(); args.out.mkdir(parents=True,exist_ok=True)
    events,dupes=load_events(args.trade_events); tolerance_rows=[]
    for tol in [int(x) for x in args.tolerances.split(",")]:
        by_mint,edges,node_chain,components=reconstruct(events,tol)
        indeg=Counter(j for _,j in edges); outdeg=Counter(i for i,_ in edges)
        linked={x for e in edges for x in e}
        parent=list(range(len(events)))
        def find(x):
            while parent[x]!=x: parent[x]=parent[parent[x]]; x=parent[x]
            return x
        def union(a,b):
            a,b=find(a),find(b)
            if a!=b: parent[b]=a
        for a,b in edges: union(a,b)
        eligible=[i for i,r in enumerate(events) if r.get("_eligible_price_transition")]
        sizes=Counter(find(i) for i in eligible)
        tolerance_rows.append({"tolerance_base_units":tol,"edges":len(edges),"linked_events":len(linked),
            "isolated_events":len(eligible)-len(linked),"components":len(sizes),
            "multi_event_components":sum(n>1 for n in sizes.values()),"largest_component_events":max(sizes.values(),default=0),
            "branch_nodes":sum(v>1 for v in outdeg.values())+sum(v>1 for v in indeg.values()),
            "cycle_components":sum(c["cycle"] for c in components),
            "cross_signature_edges":sum(events[a].get("signature")!=events[b].get("signature") for a,b in edges),
            "same_slot_cross_signature_edges":sum(events[a].get("signature")!=events[b].get("signature") and events[a].get("slot")==events[b].get("slot") for a,b in edges),
            "receipt_time_inversions":sum(events[a].get("elapsed_ms") is not None and events[b].get("elapsed_ms") is not None and events[b]["elapsed_ms"]<events[a]["elapsed_ms"] for a,b in edges)})
        if tol==0:
            with open(args.out/"reserve_edges.jsonl","w",encoding="utf-8") as f:
                for a,b in edges:
                    f.write(json.dumps({"from_line":events[a]["_line"],"to_line":events[b]["_line"],"mint":events[a]["mint"],
                        "from_signature":events[a].get("signature"),"to_signature":events[b].get("signature"),
                        "from_slot":events[a].get("slot"),"to_slot":events[b].get("slot"),
                        "from_elapsed_ms":events[a].get("elapsed_ms"),"to_elapsed_ms":events[b].get("elapsed_ms"),
                        "state":list(events[a]["_post"])},separators=(",",":"))+"\n")
            def event_record(idx):
                e=events[idx]
                return {"input_line":e["_line"],"signature":e.get("signature"),
                    "slot":e.get("slot"),"elapsed_ms":e.get("elapsed_ms"),
                    "instruction_index":e.get("instruction_index"),
                    "inner_instruction_index":e.get("inner_instruction_index"),
                    "is_buy":e.get("is_buy"),"user":e.get("user"),"creator":e.get("creator"),
                    "sol_amount":e.get("sol_amount"),"token_amount":e.get("token_amount"),
                    "fee_basis_points":e.get("fee_basis_points"),"creator_fee_basis_points":e.get("creator_fee_basis_points"),
                    "buyback_fee_basis_points":e.get("buyback_fee_basis_points"),"quote_transfer_fee":e.get("quote_transfer_fee"),
                    "pre_state":list(e["_pre"]),"post_state":list(e["_post"])}
            with open(args.out/"reserve_chains.jsonl","w",encoding="utf-8") as f:
                for comp in components:
                    record={k:v for k,v in comp.items() if k not in ("ordered_indices","event_indices")}
                    if comp["status"]=="linear":
                        record["events"]=[event_record(idx) for idx in comp["ordered_indices"]]
                    else:
                        record["unordered_events"]=[event_record(idx) for idx in comp["event_indices"]]
                    f.write(json.dumps(record,separators=(",",":"))+"\n")
            with open(args.out/"ambiguous_components.jsonl","w",encoding="utf-8") as f:
                for comp in components:
                    if comp["status"]=="ambiguous":
                        record={k:v for k,v in comp.items() if k not in ("ordered_indices","event_indices")}
                        record["unordered_events"]=[event_record(idx) for idx in comp["event_indices"]]
                        f.write(json.dumps(record,separators=(",",":"))+"\n")
    summary={"input_events":len(events),"zero_quote_or_token_amount_events":sum(as_int(r.get("sol_amount")) == 0 or as_int(r.get("token_amount")) == 0 for r in events),
        "zero_or_nonpositive_reserve_events":sum(min(*r["_pre"],*r["_post"]) <= 0 for r in events),
        "duplicate_conflicts":len(dupes),"mints":len(set(r.get("mint") for r in events)),"tolerance_sensitivity":tolerance_rows,
        "notes":["Edges require both virtual reserve coordinates to match; tolerance is applied independently to lamports and token base units.",
        "Zero-SOL, zero-token, or nonpositive-reserve events are preserved but excluded from price-transition linking.",
        "Receipt timestamps do not determine execution order. They are diagnostic only.",
        "A linked component is not automatically a fully observed chain: missing intermediate events can leave disconnected components.",
        "Cycles and branches are explicitly retained as ambiguous; no greedy path is selected.",
        "This tool reconstructs observed reserve continuity only; it does not establish transaction inclusion, exact SDK fills, or profitability."]}
    (args.out/"reserve_transition_summary.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
    (args.out/"duplicate_conflicts.json").write_text(json.dumps(dupes,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(summary,indent=2))
if __name__=="__main__": main()
