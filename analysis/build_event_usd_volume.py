#!/usr/bin/env python3
"""Reconstruct event-level and rolling 30-second USD volume from observed tape.

This is diagnostic market evidence only. It never declares a window complete
unless an independent gap-free coverage proof is supplied for the whole window.
No reserve proxy is used as market cap or liquidity.
"""
from __future__ import annotations
import argparse, bisect, json
from collections import defaultdict, Counter
from datetime import datetime, timezone
from pathlib import Path

LAMPORTS_PER_SOL = 1_000_000_000

def read_jsonl(path):
    p=Path(path)
    if not p.exists(): return []
    rows=[]
    for n,line in enumerate(p.read_text(encoding="utf-8").splitlines(),1):
        if not line.strip(): continue
        try: rows.append(json.loads(line))
        except json.JSONDecodeError as exc: raise ValueError(f"{path}:{n}: invalid JSON: {exc}") from exc
    return rows

def parse_epoch(value):
    if isinstance(value,(int,float)) and not isinstance(value,bool): return float(value)
    if not isinstance(value,str): return None
    try:
        dt=datetime.fromisoformat(value.replace("Z","+00:00"))
        if dt.tzinfo is None: return None
        return dt.timestamp()
    except (ValueError,OverflowError): return None

def normalize_oracles(rows, max_age_seconds):
    valid=[]
    rejected=Counter()
    for row in rows:
        if row.get("status")!="pass" or row.get("provider")!="pyth_hermes":
            rejected["oracle_status_or_provider_not_accepted"]+=1; continue
        ts=parse_epoch(row.get("observed_at"))
        price=row.get("price_usd")
        if ts is None or not isinstance(price,(int,float)) or isinstance(price,bool) or price<=0:
            rejected["oracle_timestamp_or_price_invalid"]+=1; continue
        valid.append((ts,float(price),row.get("feed_id"),row.get("received_at")))
    valid.sort(key=lambda x:x[0])
    grouped=defaultdict(list)
    for item in valid: grouped[item[0]].append(item)
    dedup=[]
    for ts,items in sorted(grouped.items()):
        if len({x[1] for x in items})>1:
            rejected["conflicting_oracle_publication_timestamp"]+=len(items)
            continue
        dedup.append(items[0])
    return dedup,dict(rejected)

def oracle_for(event_time, oracle_times, oracles, max_age_seconds):
    i=bisect.bisect_right(oracle_times,event_time)-1
    if i<0: return None,"no_prior_oracle_observation"
    item=oracles[i]
    age=event_time-item[0]
    if age<0 or age>max_age_seconds: return None,"oracle_stale_for_event"
    return item,None

def event_identity(row):
    return "|".join(str(row.get(k) if row.get(k) is not None else "") for k in
                    ("mint","signature","instruction_index","inner_instruction_index"))

def reconstruct(events, oracle_rows, coverage_rows=None, max_oracle_age_seconds=2, window_seconds=30):
    oracles,oracle_rejects=normalize_oracles(oracle_rows,max_oracle_age_seconds)
    oracle_times=[x[0] for x in oracles]
    coverage_by_mint=defaultdict(list)
    for c in coverage_rows or []:
        if isinstance(c.get("mint"),str):
            start=parse_epoch(c.get("window_start")); end=parse_epoch(c.get("window_end"))
            if start is not None and end is not None and c.get("status")=="pass" and c.get("proof_type"):
                coverage_by_mint[c["mint"]].append((start,end,c["proof_type"],c.get("source_record_id")))

    by_mint=defaultdict(list); rejected=Counter()
    for row in events:
        mint=row.get("mint")
        if not isinstance(mint,str) or not mint: rejected["event_mint_missing"]+=1; continue
        if row.get("status")!="successful": rejected["event_not_successful"]+=1; continue
        if row.get("quote_mint") != "So11111111111111111111111111111111111111112":
            rejected["non_sol_quote_event"]+=1; continue
        t=parse_epoch(row.get("chain_timestamp_seconds",row.get("timestamp")))
        if t is None: rejected["event_chain_timestamp_missing"]+=1; continue
        try: lamports=int(row.get("sol_amount"))
        except (TypeError,ValueError): rejected["event_sol_amount_invalid"]+=1; continue
        if lamports<=0: rejected["event_sol_amount_nonpositive"]+=1; continue
        txi=row.get("transaction_index")
        if txi is not None and (not isinstance(txi,int) or isinstance(txi,bool) or txi<0):
            rejected["transaction_index_invalid"]+=1; continue
        oracle,reason=oracle_for(t,oracle_times,oracles,max_oracle_age_seconds)
        if oracle is None:
            rejected[reason]+=1
            oracle_price=None; usd=None; oracle_id=None; oracle_time=None; oracle_age=None
        else:
            oracle_time,oracle_price,feed_id,received=oracle
            usd=(lamports/LAMPORTS_PER_SOL)*oracle_price
            oracle_id=f"{feed_id}:{oracle_time:.3f}"
            oracle_age=t-oracle_time
        by_mint[mint].append({
            "mint":mint,"signature":row.get("signature"),"slot":row.get("slot"),
            "transaction_index":txi,"instruction_index":row.get("instruction_index"),
            "inner_instruction_index":row.get("inner_instruction_index"),
            "chain_timestamp_seconds":t,"event_id":event_identity(row),
            "sol_amount_lamports":str(lamports),"sol_amount":lamports/LAMPORTS_PER_SOL,
            "trade_side":"buy" if row.get("is_buy") is True else "sell" if row.get("is_buy") is False else "unknown",
            "usd_volume":usd,"sol_usd_price":oracle_price,"sol_usd_publish_time":oracle_time,
            "sol_usd_age_seconds":oracle_age,"sol_usd_source_record_id":oracle_id,
            "oracle_status":"matched" if oracle else reason,
            "source_tape":row.get("source_tape"),"received_at":row.get("received_at"),
            "evidence_class":"event_usd_volume_diagnostic"
        })

    output=[]; windows=[]; window_rejects=Counter()
    for mint,rows in by_mint.items():
        # Establish chain order first. Timestamps are used for window membership,
        # never to reorder transactions inside or across slots.
        rows.sort(key=lambda r:(r["slot"] if isinstance(r["slot"],int) else -1,
            r["transaction_index"] if isinstance(r["transaction_index"],int) else -1,
            r["instruction_index"] if isinstance(r["instruction_index"],int) else -1,
            r["inner_instruction_index"] if isinstance(r["inner_instruction_index"],int) else -1))
        timestamp_regression = any(rows[i]["chain_timestamp_seconds"] < rows[i-1]["chain_timestamp_seconds"]
                                   for i in range(1,len(rows)))
        # Same-slot multi-transaction ordering must be known before a causal tape is trusted.
        slot_groups=defaultdict(list)
        for r in rows:
            if isinstance(r["slot"],int): slot_groups[r["slot"]].append(r)
        ambiguous_slots=set()
        for slot,group in slot_groups.items():
            sigs={r["signature"] for r in group}
            if len(sigs)>1 and any(r["transaction_index"] is None for r in group):
                ambiguous_slots.add(slot)
        for r in rows:
            if r["slot"] in ambiguous_slots:
                r["ordering_status"]="ambiguous_same_slot_transaction_order"
                r["usd_volume"]=None
            elif timestamp_regression:
                r["ordering_status"]="chain_timestamp_regression_in_slot_order"
                r["usd_volume"]=None
            else: r["ordering_status"]="observed_chain_order_fields_sufficient"
            output.append(r)

        # Rolling windows are calculated by chain timestamp, inclusive lower bound.
        left=0; total=0.0; valid_count=0; missing_count=0
        for right,current in enumerate(rows):
            start=current["chain_timestamp_seconds"]-window_seconds
            while left<right and rows[left]["chain_timestamp_seconds"]<start:
                old=rows[left]
                if old["usd_volume"] is not None: total-=old["usd_volume"]; valid_count-=1
                else: missing_count-=1
                left+=1
            # Add current event into its own trailing window.
            if current["usd_volume"] is not None: total+=current["usd_volume"]; valid_count+=1
            else: missing_count+=1
            sample_count=right-left+1
            lower=start; upper=current["chain_timestamp_seconds"]
            proofs=[p for p in coverage_by_mint.get(mint,[]) if p[0]<=lower and p[1]>=upper]
            coverage_status="pass" if proofs else "unknown"
            # A window cannot pass when any observed event lacks a contemporaneous oracle.
            oracle_complete=missing_count==0
            if not oracle_complete: window_rejects["one_or_more_events_missing_fresh_oracle"]+=1
            if not proofs: window_rejects["independent_gap_free_chain_coverage_proof_missing"]+=1
            if ambiguous_slots and any(rows[k]["slot"] in ambiguous_slots for k in range(left,right+1)):
                coverage_status="fail"; window_rejects["ambiguous_same_slot_order"]+=1
            if timestamp_regression:
                coverage_status="fail"; window_rejects["chain_timestamp_regression_in_slot_order"]+=1
            windows.append({
                "schema_version":"pumpfun-event-usd-volume-window-v1","mint":mint,
                "window_start_epoch":lower,"window_end_epoch":upper,"window_seconds":window_seconds,
                "volume_30s_usd_observed":round(total,10) if oracle_complete else None,
                "observed_event_count":sample_count,"oracle_matched_event_count":valid_count,
                "oracle_missing_event_count":missing_count,
                "sample_coverage":"complete" if coverage_status=="pass" and oracle_complete else "unknown" if coverage_status=="unknown" else "fail",
                "chain_coverage_proof":proofs[0][2] if proofs else None,
                "chain_coverage_source_record_id":proofs[0][3] if proofs else None,
                "source_event_ids":[r["event_id"] for r in rows[left:right+1]],
                "evidence_class":"diagnostic_only_until_independent_chain_coverage_and_market_cap_are_proven",
                "market_cap_usd":None,"circulating_supply_basis":None
            })
    audit={
        "schema_version":"pumpfun-event-usd-volume-audit-v1","ordered_events_seen":len(events),
        "events_with_valid_identity_and_sol_amount":sum(len(v) for v in by_mint.values()),
        "event_usd_rows_written":len(output),"windows_written":len(windows),
        "oracle_observations_valid":len(oracles),"oracle_rejections":oracle_rejects,
        "event_rejections":dict(rejected),"window_rejections":dict(window_rejects),
        "windows_complete":sum(w["sample_coverage"]=="complete" for w in windows),
        "windows_unknown":sum(w["sample_coverage"]=="unknown" for w in windows),
        "windows_failed":sum(w["sample_coverage"]=="fail" for w in windows),
        "production_market_evidence_rows":0,
        "reason_production_rows_zero":"No independently proven gap-free chain coverage and no contemporaneous circulating-supply market-cap evidence are generated by this adapter.",
        "oracle_max_age_seconds":max_oracle_age_seconds,
        "window_seconds":window_seconds,
        "limitations":["USD conversion is gross TradeEvent SOL amount multiplied by latest prior Pyth SOL/USD publication within the configured age.",
          "Pyth polling gaps and stream gaps remain possible; absence of observed events is not proof of zero volume.",
          "This does not calculate circulating supply or market capitalization.",
          "This is not executable liquidity, SDK quote, fill, or realised slippage evidence.",
          "No diagnostic row is automatically promoted to the production eligibility gate."]
    }
    return output,windows,audit

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--events",required=True);p.add_argument("--oracles",required=True)
    p.add_argument("--coverage",default=None);p.add_argument("--event-out",required=True)
    p.add_argument("--window-out",required=True);p.add_argument("--audit-out",required=True)
    p.add_argument("--max-oracle-age-seconds",type=float,default=2);p.add_argument("--window-seconds",type=int,default=30)
    a=p.parse_args()
    event_rows,window_rows,audit=reconstruct(read_jsonl(a.events),read_jsonl(a.oracles),
      read_jsonl(a.coverage) if a.coverage else [],a.max_oracle_age_seconds,a.window_seconds)
    Path(a.event_out).write_text("".join(json.dumps(r,separators=(",",":"))+"\n" for r in event_rows),encoding="utf-8")
    Path(a.window_out).write_text("".join(json.dumps(r,separators=(",",":"))+"\n" for r in window_rows),encoding="utf-8")
    Path(a.audit_out).write_text(json.dumps(audit,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in audit.items() if k not in ("event_rejections","window_rejections")},indent=2))
if __name__=="__main__":main()
