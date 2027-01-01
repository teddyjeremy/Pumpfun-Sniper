#!/usr/bin/env python3
"""Build point-in-time token supply diagnostics from raw launch snapshots.

This deliberately does NOT label non-curve supply as circulating supply.
It verifies mint, Pump curve, and associated curve token-account consistency
and emits a diagnostic record only. Market cap remains UNKNOWN.
"""
from __future__ import annotations
import argparse, base64, json
from datetime import datetime
from pathlib import Path
from analysis.security_fixture_decoder import (
    TOKEN_LEGACY, TOKEN_2022, PUMP_PROGRAM,
    decode_mint_account, decode_bonding_curve_account, decode_token_account
)

def read_jsonl(path):
    p=Path(path)
    if not p.exists(): return []
    rows=[]
    for n,line in enumerate(p.read_text(encoding="utf-8").splitlines(),1):
        if not line.strip(): continue
        try: rows.append(json.loads(line))
        except json.JSONDecodeError as exc: raise ValueError(f"{path}:{n}: invalid JSON: {exc}") from exc
    return rows

def parse_time(value):
    if not isinstance(value,str): return None
    try:
        parsed=datetime.fromisoformat(value.replace("Z","+00:00"))
        if parsed.tzinfo is None: return None
        return parsed.timestamp()
    except (ValueError,OverflowError): return None

def account_view(row):
    encoded=row.get("data_base64")
    return {"owner":row.get("owner"),"data":[encoded,"base64"] if isinstance(encoded,str) else None,
            "space":row.get("data_length")}

def build_supply_diagnostics(snapshots, events):
    decisions={}
    for row in events:
        if row.get("type")=="launch_filter_decision" and isinstance(row.get("mint"),str):
            decisions[row["mint"]]=row
    output=[]; reasons={}
    def reject(reason): reasons[reason]=reasons.get(reason,0)+1
    for snap in snapshots:
        mint=snap.get("mint")
        decision=decisions.get(mint)
        if not isinstance(mint,str) or not decision:
            reject("launch_decision_missing_or_mint_invalid"); continue
        observed=snap.get("observed_at")
        decision_at=decision.get("decision_at")
        observed_epoch=parse_time(observed); decision_epoch=parse_time(decision_at)
        if observed_epoch is None or decision_epoch is None:
            reject("snapshot_decision_time_invalid"); continue
        if observed_epoch>decision_epoch:
            reject("snapshot_not_observed_by_decision_time"); continue
        context=snap.get("rpc_context_slot")
        decision_slot=decision.get("decision_slot")
        if not isinstance(context,int) or isinstance(context,bool) or not isinstance(decision_slot,int) or context>decision_slot:
            reject("snapshot_context_slot_after_or_uncomparable_to_decision"); continue
        accounts=snap.get("accounts") or []
        by_role={a.get("role"):a for a in accounts if isinstance(a,dict)}
        mint_row=by_role.get("mint"); curve_row=by_role.get("bonding_curve"); ata_row=by_role.get("associated_bonding_curve")
        if not all(x and x.get("status")=="present" for x in (mint_row,curve_row,ata_row)):
            reject("mint_curve_or_associated_curve_account_missing"); continue
        mint_dec=decode_mint_account(account_view(mint_row),mint_address=mint)
        curve_dec=decode_bonding_curve_account(account_view(curve_row),mint_address=mint,curve_address=curve_row.get("address"))
        ata_dec=decode_token_account(account_view(ata_row))
        if mint_dec.get("status")!="decoded":
            reject("mint_account_decode_not_complete"); continue
        if curve_dec.get("status")!="decoded" or curve_dec.get("curve_pda_matches") is not True:
            reject("pump_curve_decode_or_pda_verification_failed"); continue
        if ata_dec.get("status")!="decoded_base_only":
            reject("associated_curve_token_account_decode_not_complete"); continue
        if ata_dec.get("mint")!=mint or ata_dec.get("token_owner")!=curve_row.get("address"):
            reject("associated_curve_token_account_mint_or_owner_mismatch"); continue
        if mint_dec.get("owner_program") not in {TOKEN_LEGACY,TOKEN_2022}:
            reject("unsupported_mint_token_program"); continue
        decimals=mint_dec.get("decimals")
        try:
            supply=int(mint_dec["supply_raw"])
            curve_total=int(curve_dec["token_total_supply"])
            curve_real=int(curve_dec["real_token_reserves"])
            ata_amount=int(ata_dec["amount_raw"])
        except (KeyError,TypeError,ValueError):
            reject("supply_or_curve_reserve_field_invalid"); continue
        if supply<=0 or decimals is None or supply!=curve_total:
            reject("mint_supply_and_curve_total_supply_mismatch"); continue
        if curve_real!=ata_amount:
            reject("curve_real_token_reserves_and_curve_token_account_mismatch"); continue
        scale=10**decimals
        output.append({
            "schema_version":"pumpfun-token-supply-diagnostic-v1","mint":mint,
            "observed_at":observed,"observed_slot":context,
            "decision_at":decision_at,"decision_slot":decision_slot,
            "snapshot_kind":snap.get("snapshot_kind"),"snapshot_id":snap.get("capture_id"),
            "mint_account":mint_row.get("address"),"mint_token_program":mint_dec.get("token_program"),
            "mint_supply_raw":str(supply),"token_decimals":decimals,
            "mint_supply_ui":supply/scale,
            "mint_authority_state":mint_dec.get("mint_authority",{}).get("state"),
            "freeze_authority_state":mint_dec.get("freeze_authority",{}).get("state"),
            "pump_curve_account":curve_row.get("address"),
            "curve_pda_verified":True,"curve_account_token_total_supply_raw":str(curve_total),
            "curve_real_token_reserves_raw":str(curve_real),
            "associated_curve_token_account":ata_row.get("address"),
            "associated_curve_token_owner":ata_dec.get("token_owner"),
            "associated_curve_token_balance_raw":str(ata_amount),
            "associated_curve_token_balance_ui":ata_amount/scale,
            "non_curve_mint_supply_residual_raw":str(supply-ata_amount),
            "non_curve_mint_supply_residual_ui":(supply-ata_amount)/scale,
            "supply_consistency":"pass",
            "circulating_supply_status":"unknown",
            "market_cap_usd":None,
            "evidence_class":"point_in_time_supply_and_curve_balance_diagnostic",
            "limitations":[
                "Non-curve mint-supply residual is not established circulating supply.",
                "This snapshot may precede the exact decision slot; it is only as-of the returned RPC context slot.",
                "Other locked, treasury, creator, vesting, or non-circulating token accounts are not classified.",
                "No token/USD price or USD market cap is calculated."
            ]
        })
    return output,{"schema_version":"pumpfun-token-supply-diagnostic-audit-v1",
      "snapshots_seen":len(snapshots),"diagnostic_rows_written":len(output),
      "rejected_snapshots":sum(reasons.values()),"rejection_reasons":reasons,
      "production_market_cap_rows":0,
      "reason":"The adapter proves selected mint/curve account consistency only; it does not classify circulating supply or produce token/USD price."}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--snapshots",required=True);p.add_argument("--events",required=True)
    p.add_argument("--out",required=True);p.add_argument("--audit-out",required=True);a=p.parse_args()
    rows,audit=build_supply_diagnostics(read_jsonl(a.snapshots),read_jsonl(a.events))
    Path(a.out).write_text("".join(json.dumps(x,separators=(",",":"))+"\n" for x in rows),encoding="utf-8")
    Path(a.audit_out).write_text(json.dumps(audit,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(audit,indent=2))
if __name__=="__main__":main()
