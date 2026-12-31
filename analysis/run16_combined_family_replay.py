"""Reproduce the Run16 pressure/pullback family comparison from archived JSONL."""
import argparse, json, math, statistics
from collections import defaultdict
from pathlib import Path

def read(path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip(): yield json.loads(line)

def sell_quote(tokens, sol, token, fee):
    try:
        tokens, sol, token, fee = map(int, (tokens, sol, token, fee))
        if min(tokens, sol, token) <= 0 or not 0 <= fee < 10000: return None
        return (tokens * sol // (token + tokens)) * (10000 - fee) // 10000
    except (TypeError, ValueError): return None

def net_bps(entry, state, haircut_bps=0, network_fee=65000):
    out = sell_quote(entry.get("fee_adjusted_entry_token_quote"),
                     state.get("post_virtual_sol_reserves"),
                     state.get("post_virtual_token_reserves"), state.get("fee_bps"))
    stake = entry.get("stake_lamports")
    if out is None or not isinstance(stake, int) or stake <= 0: return None
    return (out - stake) * 10000 / stake - 2 * network_fee * 10000 / stake - haircut_bps

def summarize(rows, haircut=0):
    values = [net_bps(r["entry"], r["exit_state"], haircut) for r in rows if r["exit_state"]]
    values = sorted(v for v in values if v is not None)
    wins, losses, n = sum(v > 0 for v in values), sum(v <= 0 for v in values), len(values)
    tail = max(1, math.ceil(n * .1)) if n else 0
    return {"candidates":len(rows),"resolved":n,"unresolved":len(rows)-n,
      "wins":wins,"losses":losses,"win_loss_ratio":wins/losses if losses else None,
      "win_rate":wins/n if n else None,"mean_net_pct":statistics.mean(values)/100 if n else None,
      "median_net_pct":statistics.median(values)/100 if n else None,
      "p10_net_pct":values[max(0,math.ceil(n*.1)-1)]/100 if n else None,
      "worst_net_pct":values[0]/100 if n else None,
      "cvar10_net_pct":statistics.mean(values[:tail])/100 if n else None,
      "trades_ge_20pct":sum(v>=2000 for v in values),"trades_ge_30pct":sum(v>=3000 for v in values),
      "trades_ge_40pct":sum(v>=4000 for v in values),"trades_ge_50pct":sum(v>=5000 for v in values)}

def run(decisions_path, states_path, eligible_mints=None):
    states=defaultdict(dict)
    for s in read(states_path): states[s["chain_component_id"]][int(s["chain_position"])]=s
    decisions=defaultdict(dict); earliest={}; row_count=0
    for d in read(decisions_path):
        row_count+=1; c=d.get("as_of_chain_component_id"); p=d.get("as_of_chain_position"); mint=d.get("mint")
        if not c or not isinstance(p,int) or not mint: continue
        decisions[c][p]=d
        first=states.get(c,{}).get(0)
        if first:
            key=(int(first.get("slot",2**63-1)),c)
            if mint not in earliest or key<earliest[mint][0]: earliest[mint]=(key,c)
    raw={"pressure_strict":[],"pressure_broad":[],"pullback_reclaim":[]}
    for mint,(_,c) in earliest.items():
        if eligible_mints is not None and mint not in eligible_mints:
            continue
        ds, ss=decisions[c], states[c]
        d=ds.get(1)
        if d:
            f=d.get("features",{}); reserves=d.get("entry_state_post_reserves") or []
            flow=f.get("external_net_sol"); reserve=reserves[0]/1e9 if len(reserves)==2 and reserves[0] else None
            ratio=flow/reserve if isinstance(flow,(int,float)) and reserve else None
            if ratio is not None and ratio>.08: raw["pressure_broad"].append((1,d,"pressure_broad",ratio))
            if ratio is not None and ratio>.10: raw["pressure_strict"].append((1,d,"pressure_strict",ratio))
        prices={p:s["post_virtual_sol_reserves"]/s["post_virtual_token_reserves"]
                for p,s in ss.items() if s.get("post_virtual_token_reserves")}
        for p in sorted(ds):
            if p<5 or p not in prices: continue
            hist=[(q,prices[q]) for q in range(max(0,p-6),p) if q in prices]
            if len(hist)<5: continue
            peak=max(v for _,v in hist); peak_pos=max(q for q,v in hist if v==peak)
            trough=min(v for q,v in hist if q>=peak_pos); current=prices[p]
            retrace=(peak-trough)/peak if peak else 0
            reclaim=(current-trough)/trough if trough else 0
            flow=ds[p].get("features",{}).get("external_net_sol")
            if (.02<=retrace<=.20 and reclaim>=.02 and current>prices.get(p-1,0)
                and isinstance(flow,(int,float)) and flow>0):
                raw["pullback_reclaim"].append((p,ds[p],"pullback_reclaim",None)); break
    def attach(items):
        result=[]
        for p,d,route,ratio in items:
            c=d["as_of_chain_component_id"]; exit_state=None; exit_pos=None
            for q in sorted(x for x in decisions[c] if x>p):
                f=decisions[c][q].get("features",{})
                if (f.get("recent_5_event_external_count")==5
                    and isinstance(f.get("recent_5_event_external_net_sol"),(int,float))
                    and f["recent_5_event_external_net_sol"]<=0
                    and isinstance(f.get("recent_5_event_external_sell_count"),int)
                    and f["recent_5_event_external_sell_count"]>=2 and q in states[c]):
                    exit_state=states[c][q]; exit_pos=q; break
            result.append({"mint":d["mint"],"entry_pos":p,"route":route,"pressure_ratio":ratio,
                           "entry":d,"exit_state":exit_state,"exit_pos":exit_pos})
        return result
    variants={k:attach(v) for k,v in raw.items()}
    rank={"pressure_strict":0,"pullback_reclaim":1,"pressure_broad":2}
    by_mint=defaultdict(list)
    for rows in variants.values():
        for r in rows: by_mint[r["mint"]].append(r)
    variants["combined_dedup"]=[sorted(v,key=lambda r:(r["entry_pos"],rank[r["route"]]))[0] for v in by_mint.values()]
    report={"schema":"run16-combined-pressure-pullback-replay-v1",
      "eligibility_gate":{"applied":eligible_mints is not None,"eligible_mints_supplied":len(eligible_mints) if eligible_mints is not None else None},
      "data":{"decision_rows":row_count,"unique_mints":len(earliest),"eligible_mints_in_dataset":sum(1 for mint in earliest if eligible_mints is None or mint in eligible_mints),"components":len(states),
              "states":sum(map(len,states.values()))},
      "pullback_definition":"Within earliest component per mint: prior 5-6 reserve states contain local peak then trough; retrace 2%-20%; current reclaim >=2% from trough, price higher than previous state, current external net SOL positive; first signal per mint.",
      "exit_definition":"First later exact five-event window with external net SOL flow <=0 and >=2 external sells; no forced close when absent.",
      "execution_model":"Constant-product reserve quote proxy; per-record entry/exit fee_bps; 65,000 lamports network fee each side; no SDK quote, measured slippage, priority fee, delay, failed tx or signed fill.",
      "variants":{}}
    for name,rows in variants.items():
        report["variants"][name]={"base":summarize(rows),
          "stress_1pct":summarize(rows,100),"stress_3pct":summarize(rows,300),
          "stress_5pct":summarize(rows,500),"stress_7_5pct":summarize(rows,750),
          "stress_10pct":summarize(rows,1000),
          "trades":[{"mint":r["mint"],"entry_pos":r["entry_pos"],"route":r["route"],
                     "pressure_ratio":r["pressure_ratio"],"exit_pos":r["exit_pos"],
                     "net_bps":net_bps(r["entry"],r["exit_state"]) if r["exit_state"] else None}
                    for r in rows]}
    sets={k:{r["mint"] for r in v} for k,v in variants.items()}
    report["overlap"]={"strict_pressure_mints":len(sets["pressure_strict"]),
      "broad_pressure_mints":len(sets["pressure_broad"]),"pullback_mints":len(sets["pullback_reclaim"]),
      "strict_and_pullback":len(sets["pressure_strict"]&sets["pullback_reclaim"]),
      "pullback_only_vs_strict":len(sets["pullback_reclaim"]-sets["pressure_strict"])}
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--decisions",required=True);p.add_argument("--states",required=True);p.add_argument("--out",required=True)
    p.add_argument("--eligible-mints", help="Optional newline-delimited allowlist produced by the full eligibility gate")
    a=p.parse_args(); eligible=set(Path(a.eligible_mints).read_text(encoding="utf-8").splitlines()) if a.eligible_mints else None
    result=run(a.decisions,a.states,eligible_mints=eligible)
    Path(a.out).parent.mkdir(parents=True,exist_ok=True)
    Path(a.out).write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"data":result["data"],"overlap":result["overlap"],
      "variants":{k:{x:v[x] for x in ("base","stress_1pct","stress_3pct","stress_5pct","stress_7_5pct","stress_10pct")}
                  for k,v in result["variants"].items()}},indent=2))
if __name__=="__main__": main()
