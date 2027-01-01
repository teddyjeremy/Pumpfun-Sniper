"""Fail-closed production eligibility audit for the immutable Run16 paired dataset.

This is an evidence-availability audit, not a trading replay or threshold search.
Any required gate marked UNKNOWN fails closed. Gate A is evaluated only after
common gates and is reported separately as a strategy diagnostic.
"""
import argparse, json
from collections import defaultdict
from pathlib import Path

REQUIRED = [
    "normal_pumpfun_sol_curve_route", "launch_age_le_300s",
    "market_cap_5k_10k_usd", "defined_rolling_volume",
    "point_in_time_mint_freeze_security", "creator_distribution_veto",
    "continuous_unambiguous_curve_state", "valid_fee_schedule",
    "fresh_exact_size_two_sided_quotes", "impact_and_net_reward_risk",
]

def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--decisions",required=True,type=Path)
    p.add_argument("--states",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    decisions=list(read_jsonl(a.decisions))
    states=list(read_jsonl(a.states))
    by_mint=defaultdict(list)
    for d in decisions: by_mint[d["mint"]].append(d)
    state_mints={s["mint"] for s in states}
    ledger=[]
    for mint, rows in sorted(by_mint.items()):
        fee_ok=all(isinstance(r.get("entry_fee_bps"),int) and 0 <= r["entry_fee_bps"] < 10000 for r in rows)
        creator_known=all(bool(r.get("launch_creator")) for r in rows)
        route="UNKNOWN" # archive schema does not independently prove program/curve route identity
        continuity="PASS" if mint in state_mints and all(r.get("feature_basis")=="exact_linear_reserve_chain_order" for r in rows) else "UNKNOWN"
        gates={
          "normal_pumpfun_sol_curve_route":route,
          "launch_age_le_300s":"UNKNOWN", # launch timestamp is notification receipt time; no exact decision-time age proof
          "market_cap_5k_10k_usd":"UNKNOWN",
          "defined_rolling_volume":"UNKNOWN",
          "point_in_time_mint_freeze_security":"UNKNOWN",
          "creator_distribution_veto":"UNKNOWN", # identity exists in many rows; no validated distribution ledger
          "continuous_unambiguous_curve_state":continuity,
          "valid_fee_schedule":"PASS" if fee_ok else "UNKNOWN",
          "fresh_exact_size_two_sided_quotes":"UNKNOWN",
          "impact_and_net_reward_risk":"UNKNOWN",
        }
        pressure=[]
        for r in rows:
            f=r.get("features") or {}
            x=f.get("external_net_sol")
            reserves=(r.get("entry_state_post_reserves") or [None])[0]
            if isinstance(x,(int,float)) and isinstance(reserves,(int,float)) and reserves>0:
                pressure.append(x/(reserves/1_000_000_000))
        gate_a=any(0.02 < v <= 0.04 for v in pressure)
        full_pass=all(gates[k]=="PASS" for k in REQUIRED)
        ledger.append({"mint":mint,"decision_rows":len(rows),"gate_a_pressure_candidate":gate_a,
                       "max_observed_pressure_ratio":max(pressure) if pressure else None,
                       "gates":gates,"full_production_eligible":full_pass})
    counts={k:{s:sum(1 for x in ledger if x["gates"][k]==s) for s in ("PASS","FAIL","UNKNOWN")} for k in REQUIRED}
    report={
      "schema":"run16-production-eligibility-audit-v1",
      "source":"Run16 immutable source artifact 18197965634 (collection 2026-12-29)",
      "decision_rows":len(decisions),"state_rows":len(states),"unique_mints":len(ledger),
      "gate_semantics":"A mint is eligible only if every required gate is PASS. UNKNOWN fails closed.",
      "gate_counts":counts,
      "gate_a_pressure_candidate_mints":sum(x["gate_a_pressure_candidate"] for x in ledger),
      "full_production_eligible_mints":sum(x["full_production_eligible"] for x in ledger),
      "missing_evidence_conclusion":"Run16 archive does not contain timestamped USD market cap, defined rolling volume, point-in-time mint/freeze authority snapshots, validated creator/insider distribution ledger, fresh official exact-size two-sided quotes, or calibrated executable impact/no-fill evidence. Therefore these gates remain UNKNOWN; no Run16 mint is production eligible.",
      "ledger":ledger
    }
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k!="ledger"},indent=2))
if __name__=="__main__": main()
