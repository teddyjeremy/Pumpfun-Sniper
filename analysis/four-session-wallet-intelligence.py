#!/usr/bin/env python3
"""Four-prior-session wallet behaviour audit. Receipt-time marks are diagnostics, not fills."""
import argparse,csv,glob,json,math,statistics
from collections import defaultdict
SOL="11111111111111111111111111111111"; H=10000
def read(path,early=True):
 out=[]
 for line in open(path):
  try:r=json.loads(line)
  except:continue
  if r.get("status") not in (None,"successful","success") or r.get("mayhem_mode") is True:continue
  if r.get("quote_mint") not in (None,SOL) or not r.get("user") or not r.get("mint"):continue
  if early and (r.get("elapsed_ms") is None or int(r["elapsed_ms"])>H):continue
  out.append(r)
 return out
def profiles(events):
 a=defaultdict(list)
 for r in events:a[r["user"]].append(r)
 out={}
 for wallet,ev in a.items():
  by=defaultdict(list)
  for r in ev:by[r["mint"]].append(r)
  buys=sells=bt=st=0;lat=[];rebuy=[];sell_mints=0
  for rs in by.values():
   rs.sort(key=lambda r:(int(r.get("elapsed_ms") or 0),int(r.get("slot") or 0),r.get("received_at") or ""))
   b=[r for r in rs if r.get("is_buy") is True];s=[r for r in rs if r.get("is_buy") is False]
   buys+=len(b);sells+=len(s);bt+=sum(int(r.get("token_amount") or 0) for r in b);st+=sum(int(r.get("token_amount") or 0) for r in s)
   if s and b:
    sell_mints+=1;lat.append(max(0,int(s[0].get("elapsed_ms") or 0)-int(b[0].get("elapsed_ms") or 0)))
    rebuy.append(any(r.get("is_buy") is True and int(r.get("elapsed_ms") or 0)>int(s[0].get("elapsed_ms") or 0) for r in rs))
  if buys and buys+sells>=2 and bt+st:
   out[wallet]={"events":buys+sells,"mints":len(by),"sell_fraction":st/(bt+st),
    "first_sell_latency_ms":statistics.median(lat) if lat else None,
    "rebuy_after_sell_share":sum(rebuy)/len(rebuy) if rebuy else None}
 return out
def rank(v):
 ix=sorted(range(len(v)),key=lambda i:v[i]);o=[0.]*len(v);i=0
 while i<len(ix):
  j=i+1
  while j<len(ix) and v[ix[j]]==v[ix[i]]:j+=1
  for k in ix[i:j]:o[k]=(i+1+j)/2
  i=j
 return o
def spear(x,y):
 if len(x)<3:return None
 x=rank(x);y=rank(y);mx=statistics.mean(x);my=statistics.mean(y)
 dx=[v-mx for v in x];dy=[v-my for v in y];d=math.sqrt(sum(v*v for v in dx)*sum(v*v for v in dy))
 return sum(a*b for a,b in zip(dx,dy))/d if d else None
def main():
 p=argparse.ArgumentParser();p.add_argument("--input-root",required=True);p.add_argument("--output-dir",required=True);a=p.parse_args()
 sessions=["2026-12-22T14-35-42-827Z","2026-12-22T16-19-59-291Z","2026-12-22T17-19-54-118Z","2026-12-25T07-51-30-069Z"];current="2026-12-26T11-13-48-438Z"
 prior=[]
 for s in sessions:
  f=glob.glob(f"{a.input_root}/**/{s}/trade_events.jsonl",recursive=True)
  if not f:raise SystemExit("Missing prior session "+s)
  prior+=read(f[0])
 prof=profiles(prior)
 f=glob.glob(f"{a.input_root}/**/{current}/trade_events.jsonl",recursive=True)
 if not f:raise SystemExit("Missing current session "+current)
 full=read(f[0],early=False);early=[r for r in full if r.get("elapsed_ms") is not None and int(r["elapsed_ms"])<=H]
 by=defaultdict(list);allby=defaultdict(list)
 for r in early:by[r["mint"]].append(r)
 for r in full:allby[r["mint"]].append(r)
 out=[]
 for mint,ev in by.items():
  later=allby[mint];later.sort(key=lambda r:(int(r.get("elapsed_ms") or 0),int(r.get("slot") or 0),r.get("received_at") or ""));ev.sort(key=lambda r:(int(r.get("elapsed_ms") or 0),int(r.get("slot") or 0),r.get("received_at") or ""))
  post=[r for r in later if int(r.get("elapsed_ms") or 0)>H]
  if not post:continue
  def px(r):
   x=int(r.get("virtual_sol_reserves") or 0);y=int(r.get("virtual_token_reserves") or 0);return x/y if x>0 and y>0 else None
  p0=px(ev[-1]);p1=px(later[-1])
  if p0 is None or p1 is None:continue
  buy=sum(int(r.get("sol_amount") or 0) for r in ev if r.get("is_buy") is True);sell=sum(int(r.get("sol_amount") or 0) for r in ev if r.get("is_buy") is False);tot=buy+sell
  known=[r for r in ev if r["user"] in prof];ks=sum(int(r.get("sol_amount") or 0) for r in known)
  def avg(key):
   xs=[(prof[r["user"]][key],int(r.get("sol_amount") or 0)) for r in known if prof[r["user"]][key] is not None]
   return sum(x*w for x,w in xs)/sum(w for x,w in xs) if xs and sum(w for x,w in xs)>0 else None
  high=sum(int(r.get("sol_amount") or 0) for r in known if prof[r["user"]]["sell_fraction"]>=.5)
  out.append({"mint":mint,"early_net_sol":(buy-sell)/1e9,"profiled_wallet_sol_share":ks/tot if tot else None,"prior_sell_fraction":avg("sell_fraction"),"prior_first_sell_latency_ms":avg("first_sell_latency_ms"),"prior_rebuy_after_sell_share":avg("rebuy_after_sell_share"),"high_prior_seller_sol_share":high/tot if tot else 0,"receipt_mark_return_pct":(p1/p0-1)*100})
 os.makedirs(a.output_dir,exist_ok=True)
 with open(a.output_dir+"/wallet_profiles.csv","w") as h:
  w=csv.DictWriter(h,fieldnames=["wallet"]+list(next(iter(prof.values())).keys()));w.writeheader();[w.writerow({"wallet":k,**v}) for k,v in prof.items()]
 with open(a.output_dir+"/mint_features.csv","w") as h:
  w=csv.DictWriter(h,fieldnames=list(out[0]));w.writeheader();w.writerows(out)
 usable=[r for r in out if r["prior_sell_fraction"] is not None]
 def rel(k):
  z=[r for r in usable if r[k] is not None];return spear([r[k] for r in z],[r["receipt_mark_return_pct"] for r in z])
 high=[r["receipt_mark_return_pct"] for r in out if r["high_prior_seller_sol_share"]>0];low=[r["receipt_mark_return_pct"] for r in out if r["high_prior_seller_sol_share"]==0]
 summary={"prior_sessions":sessions,"current_session":current,"prior_first10_event_rows":len(prior),"profiled_wallets":len(prof),"current_mints_with_post10_marks":len(out),"mints_with_profiled_wallets":len(usable),"spearman":{"early_net_sol":rel("early_net_sol"),"prior_sell_fraction":rel("prior_sell_fraction"),"prior_first_sell_latency_ms":rel("prior_first_sell_latency_ms"),"prior_rebuy_after_sell_share":rel("prior_rebuy_after_sell_share"),"high_prior_seller_volume_share":rel("high_prior_seller_sol_share")},"high_prior_seller_group":{"mints":len(high),"median_return_pct":statistics.median(high) if high else None,"control_mints":len(low),"control_median_return_pct":statistics.median(low) if low else None},"limitations":["Prior profiles use only first 10 seconds; session capture horizons differ.","Outcome is a receipt-time reserve mark, not executable or exact-chain return.","No transaction index; same-slot order is unknown.","Wallet volume behaviour is not realised PnL, intent or common ownership.","Overlapping wallets and mints make samples dependent; no significance test.","Session 5 is not the untouched sixth-session confirmation."]}
 with open(a.output_dir+"/summary.json","w") as h:json.dump(summary,h,indent=2)
 print(json.dumps(summary,indent=2))
if __name__=="__main__":main()
