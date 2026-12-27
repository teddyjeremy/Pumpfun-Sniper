#!/usr/bin/env python3
"""Conservative first-10s $1 paper replay using exact reserve-transition chains.

Only TP/SL exits observed on a continuous exact-reserve chain are counted.
No stale-price or disconnected-event time exits are fabricated. Research only.
"""
import argparse, json, statistics
from collections import defaultdict
from pathlib import Path

LAMPORTS = 1_000_000_000
TOKEN_SCALE = 1_000_000
INITIAL_VIRTUAL_SOL = 30 * LAMPORTS

def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if line.strip():
                yield line_no, json.loads(line)

def load_launch_creators(path):
    """Return immutable declared creator arguments keyed by mint."""
    creators = {}
    for _, row in read_jsonl(path):
        mint = row.get("mint")
        if not mint or row.get("mayhem_mode") is not False:
            continue
        if mint in creators:
            raise ValueError(f"duplicate normal-mode launch record for {mint}")
        # Do not substitute the create payer: creator_arg (or legacy creator)
        # is the declared launch creator identity used by feature schema v2.
        creators[mint] = row.get("creator_arg") or row.get("creator")
    return creators


def ceildiv(a,b):
    return (a+b-1)//b

def fee(amount,bps):
    return ceildiv(amount*bps,10_000) if bps else 0

def buy_tokens(spend,x,y,fee_bps,slippage_bps):
    # Pump fee is modelled once. Creator/buyback fee allocation fields are
    # deliberately not added a second time.
    net=spend*10_000//(10_000+fee_bps)
    if net<=1 or x<=0 or y<=0: return None
    tokens=(net-1)*y//(x+net-1)
    tokens=tokens*(10_000-slippage_bps)//10_000
    return tokens if tokens>0 else None

def event_fee_bps(row):
    """Protocol + creator fee schedule recorded on this TradeEvent, if available."""
    protocol = row.get("fee_basis_points")
    creator = row.get("creator_fee_basis_points")
    if protocol is None or creator is None:
        return None
    try:
        return int(protocol) + int(creator)
    except (TypeError, ValueError):
        return None

def sell_lamports(tokens,x,y,fee_bps,slippage_bps):
    if tokens<=0 or x<=0 or y<=0: return None
    gross=tokens*x//(y+tokens)
    net=gross-fee(gross,fee_bps)
    net=net*(10_000-slippage_bps)//10_000
    return max(0,net)

def load_raw(path, exit_horizon_ms=10_000, launch_creators=None):
    if exit_horizon_ms < 0: raise ValueError("exit_horizon_ms must be >= 0; use 0 for no time cap")
    rows=[]
    for line_no,r in read_jsonl(path):
        if r.get("status")!="successful" or r.get("mayhem_mode") is not False:
            continue
        try:
            slot=int(r["slot"]); ms=int(r["elapsed_ms"])
            sol=int(r["sol_amount"]); tok=int(r["token_amount"])
            x=int(r["virtual_sol_reserves"]); y=int(r["virtual_token_reserves"])
        except (KeyError,TypeError,ValueError):
            continue
        within_horizon = exit_horizon_ms == 0 or ms < exit_horizon_ms
        if not (0<=ms) or not within_horizon or sol<=0 or tok<=0 or min(x,y)<=0:
            continue
        buy=bool(r.get("is_buy"))
        pre=(x-sol,y+tok) if buy else (x+sol,y-tok)
        if min(*pre)<=0: continue
        r["_line"]=line_no; r["_pre"]=pre; r["_post"]=(x,y)
        r["_slot"]=slot; r["_ms"]=ms; r["_sol"]=sol
        r["_wallet"]=r.get("user")
        r["_creator"]=r.get("trade_event_creator") or r.get("creator")
        r["_launch_creator"]=(launch_creators or {}).get(r.get("mint"))
        wallet=r["_wallet"]
        # External flow excludes both the immutable declared launch creator and
        # the per-TradeEvent creator role. Either identity may be absent in older
        # records; the output reports launch-creator coverage explicitly.
        launch_identity_usable = (
            launch_creators is None or bool(r["_launch_creator"])
        )
        r["_external"]=bool(wallet and launch_identity_usable and
                            wallet!=r["_creator"] and
                            (launch_creators is None or wallet!=r["_launch_creator"]))
        rows.append(r)
    return rows

def load_chains(path):
    by_line={}
    for _,comp in read_jsonl(path):
        if comp.get("status")!="linear": continue
        events=comp.get("events") or []
        for pos,e in enumerate(events):
            by_line[int(e["input_line"])]=(comp["component_id"],pos,events)
    return by_line

def screen_mints(rows, mode="frozen"):
    bymint=defaultdict(list)
    for r in rows: bymint[r["mint"]].append(r)
    passed={}
    metrics={}
    for mint,arr in bymint.items():
        early=[r for r in arr if r["_ms"]<=2000 and r["_external"]]
        buys=[r for r in early if r.get("is_buy")]
        sells=[r for r in early if not r.get("is_buy")]
        buyers={r["_wallet"] for r in buys}
        total=sum(r["_sol"] for r in buys)
        wallet_totals=defaultdict(int)
        for r in buys: wallet_totals[r["_wallet"]]+=r["_sol"]
        top=max(wallet_totals.values(),default=0)
        net=sum(r["_sol"] if r.get("is_buy") else -r["_sol"] for r in early)
        late=[r for r in early if 1500<=r["_ms"]<=2000]
        late_net=sum(r["_sol"] if r.get("is_buy") else -r["_sol"] for r in late)
        ratio=lambda n: n/INITIAL_VIRTUAL_SOL
        checks={
            "buyers_ge_2":len(buyers)>=2,
            "net_buy_depth_ge_2pct":ratio(net)>=0.02,
            "sell_depth_le_2pct":ratio(sum(r["_sol"] for r in sells))<=0.02,
            "largest_buyer_share_le_90pct":(top/total if total else 1)<=0.90,
            "late_500ms_net_depth_ge_0_5pct":ratio(late_net)>=0.005,
        }
        metrics[mint]={"checks":checks,"buyers":len(buyers),"buy_sol":total/LAMPORTS,
            "sell_sol":sum(r["_sol"] for r in sells)/LAMPORTS,
            "net_sol":net/LAMPORTS,"late_net_sol":late_net/LAMPORTS,
            "top_buyer_share":top/total if total else None}
        if mode == "all":
            if any(r["_ms"] <= 2000 for r in arr): passed[mint]=arr
        elif all(checks.values()):
            passed[mint]=arr
    return passed,metrics

def replay(raw_path,chain_path,stake_usd,sol_usd,network_fee,fee_bps,slippage_bps,screen_mode="frozen",exit_horizon_ms=10_000,fee_mode="fixed",launch_creators=None,max_hold_ms=0):
    if fee_mode not in {"fixed", "event"}: raise ValueError("fee_mode must be fixed or event")
    if screen_mode not in {"frozen", "all"}: raise ValueError("screen_mode must be frozen or all")
    if max_hold_ms < 0: raise ValueError("max_hold_ms must be >= 0")
    rows=load_raw(raw_path,exit_horizon_ms,launch_creators); raw_by_line={r["_line"]:r for r in rows}; chain_by_line=load_chains(chain_path)
    passed,metrics=screen_mints(rows,screen_mode)
    stake=round(stake_usd/sol_usd*LAMPORTS)
    trades=[]
    for mint,arr in passed.items():
        early_rows=[r for r in arr if r["_ms"]<=2000]
        if not early_rows:
            trades.append({"mint":mint,"status":"unresolved","reason":"no_first2s_observation"})
            continue
        screen_slot=max(r["_slot"] for r in early_rows)
        candidates=[r for r in arr if r["_external"] and r.get("is_buy")
            and 2000<r["_ms"]<10_000 and r["_slot"]>=screen_slot+2]
        if not candidates:
            trades.append({"mint":mint,"status":"unresolved","reason":"no_external_buy_after_two_slot_wait"})
            continue
        # Earliest notification available after the screen; slot is a tie-breaker.
        entry=min(candidates,key=lambda r:(r["_ms"],r["_slot"],r["_line"]))
        chain_info=chain_by_line.get(entry["_line"])
        if chain_info is None:
            trades.append({"mint":mint,"status":"unresolved","reason":"entry_not_in_linear_exact_reserve_chain",
                "entry_line":entry["_line"],"entry_slot":entry["_slot"],"entry_ms":entry["_ms"]})
            continue
        chain_id,pos,chain=chain_info
        # Enter after the observed trigger event, using its post-state. This avoids
        # pretending the hypothetical order filled before the trigger trade.
        x_entry,y_entry=map(int,entry["_post"])
        entry_fee_bps = fee_bps if fee_mode == "fixed" else event_fee_bps(entry)
        if entry_fee_bps is None:
            trades.append({"mint":mint,"status":"unresolved","reason":"entry_fee_schedule_missing"})
            continue
        tokens=buy_tokens(stake,x_entry,y_entry,entry_fee_bps,slippage_bps)
        if not tokens:
            trades.append({"mint":mint,"status":"unresolved","reason":"entry_quote_failed"})
            continue
        exit_record=None
        later_slot_events=[]
        time_exit_failure_reason=None
        for e in chain[pos+1:]:
            event_ms=e.get("elapsed_ms")
            if exit_horizon_ms and event_ms is not None and int(event_ms)>=exit_horizon_ms: continue
            eslot=int(e["slot"])
            if eslot<=entry["_slot"]: continue
            x,y=map(int,e["post_state"])
            raw_exit_event = raw_by_line.get(int(e.get("input_line", 0)))
            # Prefer the source TradeEvent fee schedule, but fall back to fee metadata
            # embedded in the reserve-chain event.
            exit_fee_bps = fee_bps if fee_mode == "fixed" else event_fee_bps(raw_exit_event or e)
            is_time_exit = bool(
                max_hold_ms and event_ms is not None and
                int(event_ms) >= entry["_ms"] + max_hold_ms
            )
            if exit_fee_bps is None:
                if is_time_exit:
                    time_exit_failure_reason="time_exit_fee_schedule_missing"
                    break
                continue
            proceeds=sell_lamports(tokens,x,y,exit_fee_bps,slippage_bps)
            if proceeds is None:
                if is_time_exit:
                    time_exit_failure_reason="time_exit_quote_failed"
                    break
                continue
            net_pct=((proceeds-2*network_fee)/stake-1)*100
            later_slot_events.append({"slot":eslot,"elapsed_ms":e.get("elapsed_ms"),"net_pct":net_pct,
                "exit_fee_bps":exit_fee_bps})
            # The hard time exit takes priority at the first observed later-slot
            # mark at/after the deadline, even if that mark also crosses TP or SL.
            if is_time_exit:
                exit_record={"exit":"TIME","exit_slot":eslot,"exit_ms":e.get("elapsed_ms"),
                    "exit_net_pct":net_pct,"exit_lamports":proceeds}
                break
            if net_pct>=8:
                exit_record={"exit":"TP","exit_slot":eslot,"exit_ms":e.get("elapsed_ms"),
                    "exit_net_pct":net_pct,"exit_lamports":proceeds}; break
            if net_pct<=-5:
                exit_record={"exit":"SL","exit_slot":eslot,"exit_ms":e.get("elapsed_ms"),
                    "exit_net_pct":net_pct,"exit_lamports":proceeds}; break
        if exit_record:
            trades.append({"mint":mint,"status":"resolved", "chain_id":chain_id,
                "entry_slot":entry["_slot"],"entry_ms":entry["_ms"],"entry_line":entry["_line"],
                "entry_wallet":entry["_wallet"],"entry_tokens":tokens,
                "fee_mode":fee_mode,"entry_fee_bps":entry_fee_bps,
                "exit_fee_bps":exit_fee_bps,"slippage_bps_each_side":slippage_bps,
                "max_hold_ms":max_hold_ms or None, **exit_record})
        else:
            reason=time_exit_failure_reason or (
                "no_continuous_later_slot_TP_SL_or_time_exit" if max_hold_ms
                else "no_continuous_later_slot_TP_or_SL"
            )
            trades.append({"mint":mint,"status":"unresolved","reason":reason,
                "chain_id":chain_id,"entry_slot":entry["_slot"],"entry_ms":entry["_ms"],
                "entry_line":entry["_line"],"later_continuous_states":len(later_slot_events),
                "last_continuous_mark_net_pct":later_slot_events[-1]["net_pct"] if later_slot_events else None})
    resolved=[t for t in trades if t["status"]=="resolved"]
    vals=[t["exit_net_pct"] for t in resolved]
    summary={"screen_mode":screen_mode,"fee_mode":fee_mode,"exit_horizon_ms":exit_horizon_ms,
        "max_hold_ms":max_hold_ms,"screen_passes":len(passed),"entry_attempts":len(trades),
        "resolved_total":len(resolved),
        "resolved_TP_SL":sum(t.get("exit") in {"TP","SL"} for t in resolved),
        "resolved_TIME":sum(t.get("exit")=="TIME" for t in resolved),
        "unresolved":len(trades)-len(resolved),
        "TP":sum(t.get("exit")=="TP" for t in resolved),
        "SL":sum(t.get("exit")=="SL" for t in resolved),
        "mean_resolved_net_pct":statistics.mean(vals) if vals else None,
        "median_resolved_net_pct":statistics.median(vals) if vals else None,
        "win_rate_resolved_pct":100*sum(v>0 for v in vals)/len(vals) if vals else None,
        "launch_creator_identity_known_mints":sum(bool((launch_creators or {}).get(mint)) for mint in passed),
        "launch_creator_identity_missing_mints":sum(not (launch_creators or {}).get(mint) for mint in passed)}
    return {"assumptions":{"screen_mode":screen_mode,"entry_window_ms":10_000,"exit_horizon_ms":exit_horizon_ms or "unbounded_within_observed_dataset","stake_usd":stake_usd,"sol_usd":sol_usd,
        "network_fee_lamports_per_side":network_fee,"fee_mode":fee_mode,
        "fixed_fee_bps_each_side":fee_bps if fee_mode == "fixed" else None,
        "event_fee_mode":"protocol + creator bps from each corresponding TradeEvent" if fee_mode == "event" else None,
        "adverse_slippage_bps_each_side":slippage_bps,
        "max_hold_ms":max_hold_ms or None,
        "entry":"first observed external buy after max first-2s slot + 2 slots; hypothetical buy quoted at trigger event post-reserves",
        "creator_identity_mode":"declared launch creator plus per-TradeEvent creator" if launch_creators is not None else "legacy per-TradeEvent creator only; not suitable for creator-aware research",
        "external_identity_exclusion":"wallet must differ from both declared launch creator (creator_arg, legacy creator fallback) and per-TradeEvent creator role; create payer is not substituted",
        "launch_creator_identity_coverage":"reported per screened mint; when a launches file is supplied, mints without a declared creator are fail-closed as no external-flow candidates",
        "exit":("first +8% TP or -5% SL, otherwise first observed later-slot mark at or after entry + max_hold_ms" if max_hold_ms else "only first +8% TP or -5% SL on a later-slot event in same exact linear reserve chain"),
        "time_exit_priority":"when max_hold_ms is set, the first observed later-slot mark at/after the deadline is a TIME exit before evaluating TP/SL at that mark",
        "unresolved_time_exit":"if no valid later-slot mark with an applicable fee exists at/after the deadline, remain unresolved; never use a stale or disconnected state",
        "limitations":["constant-product curve approximation, not SDK quote","fixed network fee, no priority-fee variability",
        "no ATA/rent costs","no execution inclusion or latency model","fixed mode retains the historical flat fee assumption; event mode uses protocol + creator bps from each corresponding TradeEvent",
        "event mode does not yet add buyback, cashback, block-zero, or quote-transfer fees; these require instruction-specific accounting",
        "slippage is an adverse haircut on both sides","entry and exit are hypothetical paper fills"]},
        "summary":summary,"screen_metrics":metrics,"trades":trades}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--trade-events",required=True)
    ap.add_argument("--reserve-chains",required=True)
    ap.add_argument("--launches",required=True,help="launches.jsonl required to exclude the immutable declared launch creator from external flow")
    ap.add_argument("--stake-usd",type=float,default=1.0)
    ap.add_argument("--sol-usd",type=float,default=58.0)
    ap.add_argument("--network-fee-lamports",type=int,default=65000)
    ap.add_argument("--fee-bps",type=int,default=95)
    ap.add_argument("--fee-mode",choices=["fixed","event"],default="fixed",help="fixed preserves historical assumption; event uses recorded protocol + creator fee bps")
    ap.add_argument("--slippage-bps",type=int,default=100)
    ap.add_argument("--screen-mode",choices=["frozen","all"],default="frozen",help="frozen applies the early-flow screen; all labels every mint with a first-2s observation")
    ap.add_argument("--exit-horizon-ms",type=int,default=10_000,help="exit observation horizon from launch; 0 uses all available events. Entry remains restricted to first 10 seconds.")
    ap.add_argument("--max-hold-ms",type=int,default=0,help="hard maximum hold duration from entry; 0 disables time exit")
    ap.add_argument("--output",required=True)
    args=ap.parse_args()
    launch_creators=load_launch_creators(args.launches) if args.launches else None
    result=replay(args.trade_events,args.reserve_chains,args.stake_usd,args.sol_usd,
        args.network_fee_lamports,args.fee_bps,args.slippage_bps,args.screen_mode,args.exit_horizon_ms,args.fee_mode,
        launch_creators,args.max_hold_ms)
    Path(args.output).write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result["summary"],indent=2))

if __name__=="__main__": main()
