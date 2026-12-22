#!/usr/bin/env python3
"""Fixed-$1 Pump.fun first-10s curve quote replay. Research only; sends no transactions."""
import argparse, json, statistics
from collections import defaultdict, Counter

LAMPORTS = 1_000_000_000
TOKEN_SCALE = 1_000_000

def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)

def load_dec21(path):
    data = json.load(open(path, encoding="utf-8"))
    rows = []
    for launch in data["per_launch"]:
        for t in launch["trades"]:
            if t.get("mayhem_mode") is not False or t.get("elapsed_ms") is None:
                continue
            ms = int(t["elapsed_ms"])
            if not 0 <= ms < 10_000:
                continue
            xp, yp = float(t["virtual_sol_reserves_sol"]), float(t["virtual_token_reserves"])
            sol, tok, buy = float(t["sol_amount"]), float(t["token_amount"]), bool(t["is_buy"])
            rows.append(dict(mint=launch["mint"], t=ms, buy=buy, sol=sol,
                xpre=xp-sol if buy else xp+sol, ypre=yp+tok if buy else yp-tok,
                xpost=xp, ypost=yp, fbps=int(t.get("fee_bps") or 0),
                cbps=int(t.get("creator_fee_bps") or 0), wallet=t.get("trader_wallet"),
                creator=t.get("creator_wallet"), creator_trade=bool(t.get("is_creator_trade")),
                sig=t.get("signature"), ix=t.get("instruction_index"), inner=t.get("inner_instruction_index")))
    return rows

def load_dec22(path):
    rows = []
    for t in read_jsonl(path):
        if t.get("mayhem_mode") is not False or t.get("status") != "successful":
            continue
        ms = int(t.get("elapsed_ms") or 0)
        if not 0 <= ms < 10_000:
            continue
        xp, yp = int(t["virtual_sol_reserves"])/LAMPORTS, int(t["virtual_token_reserves"])/TOKEN_SCALE
        sol, tok, buy = int(t["sol_amount"])/LAMPORTS, int(t["token_amount"])/TOKEN_SCALE, bool(t["is_buy"])
        rows.append(dict(mint=t["mint"], t=ms, buy=buy, sol=sol,
            xpre=xp-sol if buy else xp+sol, ypre=yp+tok if buy else yp-tok,
            xpost=xp, ypost=yp, fbps=int(t.get("fee_basis_points") or 0),
            cbps=int(t.get("creator_fee_basis_points") or 0), wallet=t.get("user"),
            creator=t.get("creator"), creator_trade=t.get("user")==t.get("creator"),
            sig=t.get("signature"), ix=t.get("instruction_index"), inner=t.get("inner_instruction_index")))
    return rows

def ceildiv(a, b):
    return (a+b-1)//b

def fee(base, bps):
    return ceildiv(base*bps, 10_000) if bps else 0

def buy_exact_sol_in(spend, x, y, pbps, cbps):
    net = spend*10_000//(10_000+pbps+cbps)
    fees = fee(net, pbps)+fee(net, cbps)
    if net+fees > spend:
        net -= net+fees-spend
    if net <= 1 or x <= 0 or y <= 0:
        return None
    tokens = (net-1)*y//(x+net-1)
    return tokens if tokens > 0 else None

def sell_exact_tokens(tokens, x, y, pbps, cbps):
    if tokens <= 0 or x <= 0 or y <= 0:
        return None
    gross = tokens*x//(y+tokens)
    return max(0, gross-fee(gross,pbps)-fee(gross,cbps))

def prepare(rows):
    bymint=defaultdict(list)
    for e in rows:
        if e["xpre"] <= 0 or e["ypre"] <= 0 or e["xpost"] <= 0 or e["ypost"] <= 0:
            continue
        e=dict(e)
        e["xpre_l"]=round(e["xpre"]*LAMPORTS)
        e["ypre_r"]=round(e["ypre"]*TOKEN_SCALE)
        e["xpost_l"]=round(e["xpost"]*LAMPORTS)
        e["ypost_r"]=round(e["ypost"]*TOKEN_SCALE)
        bymint[e["mint"]].append(e)
    for arr in bymint.values():
        arr.sort(key=lambda e:(e["t"],e.get("sig") or "",e.get("ix") or -1,e.get("inner") or -1))
    return bymint

def safe_time_states(arr):
    groups=defaultdict(list)
    for e in arr:
        groups[e["t"]].append(e)
    safe={}
    for t, es in groups.items():
        if len({e.get("sig") for e in es}) == 1:
            safe[t]=sorted(es,key=lambda e:(e.get("ix") or -1,e.get("inner") or -1))[-1]
    return safe

def summarize(rows):
    if not rows:
        return {"n":0}
    vals=[r["net_pct"] for r in rows]
    gaps=sorted(r["entry_t"]-r["signal_t"] for r in rows)
    return {"n":len(rows),"mean_pct":statistics.mean(vals),"median_pct":statistics.median(vals),
        "median_signal_to_entry_receipt_gap_ms":statistics.median(gaps),
        "p90_signal_to_entry_receipt_gap_ms":gaps[int(.9*(len(gaps)-1))],
        "positive_pct":100*sum(v>0 for v in vals)/len(vals),
        "tp":sum(r["exit"]=="TP" for r in rows),"sl":sum(r["exit"]=="SL" for r in rows),
        "time_exit":sum(r["exit"]=="time" for r in rows)}

def replay(rows, stake_usd, sol_usd, network_fee, delays, atomic_only=False):
    stake=round(stake_usd/sol_usd*LAMPORTS)
    bymint=prepare(rows)
    output=[]
    for mint, arr in bymint.items():
        safe=safe_time_states(arr)
        signals=[]
        if atomic_only:
            bysig=defaultdict(list)
            for e in arr:
                if e["t"] < 500:
                    bysig[e.get("sig")].append(e)
            for sig, es in bysig.items():
                buyers={e["wallet"] for e in es if e["buy"] and not e["creator_trade"] and e["wallet"] and e["wallet"] != e["creator"]}
                if len(buyers)>=2 and all(e["buy"] for e in es):
                    signals.append((max(e["t"] for e in es),sig))
            signals.sort()
            signals=signals[:1]  # first atomic batch per mint
        else:
            for t,e in safe.items():
                if e["buy"] and not e["creator_trade"] and e["wallet"] and e["wallet"] != e["creator"]:
                    signals.append((t,e.get("sig")))
        for signal_t, signal_sig in signals:
            for delay in delays:
                entries=[(t,e) for t,e in safe.items() if t>signal_t and t>=signal_t+delay]
                if not entries:
                    continue
                entry_t, entry=min(entries,key=lambda z:z[0])
                tokens=buy_exact_sol_in(stake,entry["xpre_l"],entry["ypre_r"],entry["fbps"],entry["cbps"])
                if not tokens:
                    continue
                exit_value=None; exit_t=None; exit_type="time"
                for t,e in sorted(safe.items()):
                    if t<=entry_t:
                        continue
                    proceeds=sell_exact_tokens(tokens,e["xpost_l"],e["ypost_r"],e["fbps"],e["cbps"])
                    if proceeds is None:
                        continue
                    ret=(proceeds/stake-1)*100
                    if ret>=8:
                        exit_value,exit_t,exit_type=proceeds,t,"TP"; break
                    if ret<=-5:
                        exit_value,exit_t,exit_type=proceeds,t,"SL"; break
                if exit_value is None:
                    later=[(t,e) for t,e in safe.items() if t>entry_t]
                    if not later:
                        continue
                    exit_t,e=later[-1]
                    exit_value=sell_exact_tokens(tokens,e["xpost_l"],e["ypost_r"],e["fbps"],e["cbps"])
                    if exit_value is None:
                        continue
                net_pct=((exit_value-2*network_fee)/stake-1)*100
                output.append(dict(mint=mint,signal_t=signal_t,entry_t=entry_t,delay_ms=delay,
                    exit_t=exit_t,exit=exit_type,net_pct=net_pct,exit_lamports=exit_value))
    return output

def replay_strict_impulse(rows, stake_usd, sol_usd, network_fee, delays):
    """Frozen Strict Early Impulse v0.3 screen; one first post-500ms external-buy trigger per mint."""
    stake=round(stake_usd/sol_usd*LAMPORTS)
    bymint=prepare(rows)
    output=[]
    diag={"screen_passes":0,"entry_eligible":0}
    for mint,arr in bymint.items():
        early=[e for e in arr if e["t"]<=500]
        ext=[e for e in early if e["wallet"] and e["wallet"]!=e["creator"]]
        buys=[e for e in ext if e["buy"]]
        sells=[e for e in ext if not e["buy"]]
        creator_buy=sum(e["sol"] for e in early if e["creator_trade"] and e["buy"])
        wallet_volume={}
        for e in buys:
            wallet_volume[e["wallet"]]=wallet_volume.get(e["wallet"],0)+e["sol"]
        total=sum(wallet_volume.values())
        largest=max(wallet_volume.values(),default=0)
        passed=(len({e.get("sig") for e in buys})>=5 and len(wallet_volume)>=4
            and len(sells)==0 and total>=8 and largest>=4
            and largest>=.40*total and creator_buy<=1)
        if not passed:
            continue
        diag["screen_passes"]+=1
        safe=safe_time_states(arr)
        triggers=[e for t,e in safe.items() if t>=500 and e["buy"]
            and e["wallet"] and e["wallet"]!=e["creator"]]
        if not triggers:
            continue
        trigger=min(triggers,key=lambda e:e["t"])
        diag["entry_eligible"]+=1
        for delay in delays:
            entries=[(t,e) for t,e in safe.items() if t>trigger["t"] and t>=trigger["t"]+delay]
            if not entries:
                continue
            entry_t,entry=min(entries,key=lambda z:z[0])
            tokens=buy_exact_sol_in(stake,entry["xpre_l"],entry["ypre_r"],entry["fbps"],entry["cbps"])
            if not tokens:
                continue
            exit_value=None;exit_t=None;exit_type="time"
            for t,e in sorted(safe.items()):
                if t<=entry_t: continue
                proceeds=sell_exact_tokens(tokens,e["xpost_l"],e["ypost_r"],e["fbps"],e["cbps"])
                if proceeds is None: continue
                ret=(proceeds/stake-1)*100
                if ret>=8:
                    exit_value,exit_t,exit_type=proceeds,t,"TP";break
                if ret<=-5:
                    exit_value,exit_t,exit_type=proceeds,t,"SL";break
            if exit_value is None:
                later=[(t,e) for t,e in safe.items() if t>entry_t]
                if not later: continue
                exit_t,e=later[-1]
                exit_value=sell_exact_tokens(tokens,e["xpost_l"],e["ypost_r"],e["fbps"],e["cbps"])
                if exit_value is None: continue
            net_pct=((exit_value-2*network_fee)/stake-1)*100
            output.append({"mint":mint,"signal_t":trigger["t"],"entry_t":entry_t,
                "delay_ms":delay,"exit_t":exit_t,"exit":exit_type,"net_pct":net_pct,
                "exit_lamports":exit_value})
    return output,diag

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--dec21-profile",required=True)
    ap.add_argument("--dec22-trade-events",required=True)
    ap.add_argument("--stake-usd",type=float,default=1.0)
    ap.add_argument("--sol-usd",type=float,default=58.0)
    ap.add_argument("--network-fee-lamports",type=int,default=65000)
    ap.add_argument("--baseline-label",default="baseline")
    ap.add_argument("--holdout-label",default="holdout")
    ap.add_argument("--output",default="fixed-dollar-curve-replay.json")
    args=ap.parse_args()
    sessions={args.baseline_label:load_dec21(args.dec21_profile),args.holdout_label:load_dec22(args.dec22_trade_events)}
    result={"assumptions":{"stake_usd":args.stake_usd,"sol_usd":args.sol_usd,
        "network_fee_lamports_per_transaction":args.network_fee_lamports,
        "exit_rules":"net curve quote +8% TP / -5% SL; otherwise last unambiguous state before 10s",
        "timing":"receipt timestamps; cross-signature same-timestamp states excluded",
        "limitations":["confirmed receipt time is not execution time","no live fills or signing",
        "no rent/ATA creation costs","no dynamic priority-fee bidding","per-trade, not portfolio simulation"]},"sessions":{}}
    for name,rows in sessions.items():
        all_rows=replay(rows,args.stake_usd,args.sol_usd,args.network_fee_lamports,[0,100,250,500],False)
        atomic_rows=replay(rows,args.stake_usd,args.sol_usd,args.network_fee_lamports,[0,100,250,500,1000],True)
        strict_rows,strict_diag=replay_strict_impulse(rows,args.stake_usd,args.sol_usd,args.network_fee_lamports,[0,100,250,500])
        result["sessions"][name]={
            "strict_early_impulse_v03":{"screen_passes":strict_diag["screen_passes"],"entry_eligible":strict_diag["entry_eligible"],"results":{str(d):summarize([r for r in strict_rows if r["delay_ms"]==d]) for d in [0,100,250,500]}},
            "all_external_buy_signals":{str(d):summarize([r for r in all_rows if r["delay_ms"]==d]) for d in [0,100,250,500]},
            "first_atomic_batch_per_mint":{str(d):summarize([r for r in atomic_rows if r["delay_ms"]==d]) for d in [0,100,250,500,1000]}}
    with open(args.output,"w",encoding="utf-8") as f:
        json.dump(result,f,indent=2)
    print(json.dumps(result,indent=2))

if __name__=="__main__":
    main()
