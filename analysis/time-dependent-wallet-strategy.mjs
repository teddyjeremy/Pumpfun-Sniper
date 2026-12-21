import fs from "node:fs";
import path from "node:path";
import readline from "node:readline";

const dir=process.argv[2];
if(!dir) throw new Error("Usage: node analysis/time-dependent-wallet-strategy.mjs <session-directory>");
const profilePath=path.join(dir,"price_movement_profile.json"), windowsPath=path.join(dir,"coin_windows_10s.jsonl");
if(!fs.existsSync(profilePath)||!fs.existsSync(windowsPath)) throw new Error("Missing replay profile/window files");
const profile=JSON.parse(fs.readFileSync(profilePath,"utf8"));
const profiles=new Map((profile.per_launch??[]).filter(p=>Array.isArray(p.trades)&&p.trades.length&&p.trades[0].mayhem_mode===false).map(p=>[p.mint,p]));
const q=(a,p)=>{const x=a.filter(Number.isFinite).sort((m,n)=>m-n);if(!x.length)return null;const z=(x.length-1)*p,l=Math.floor(z),h=Math.ceil(z);return x[l]+(x[h]-x[l])*(z-l);};
const stats=a=>{const x=a.filter(Number.isFinite);return{n:x.length,mean:x.length?x.reduce((s,v)=>s+v,0)/x.length:null,median:q(x,.5),positive_pct:x.length?100*x.filter(v=>v>0).length/x.length:null,p10:q(x,.1),p90:q(x,.9)};};
const bands=[{name:"0-500ms",lo:0,hi:500},{name:"500-1000ms",lo:500,hi:1000},{name:"1-2s",lo:1000,hi:2000},{name:"2-5s",lo:2000,hi:5000},{name:"5-10s",lo:5000,hi:10000}];
const launches=[];
const rl=readline.createInterface({input:fs.createReadStream(windowsPath,"utf8"),crlfDelay:Infinity});
for await(const line of rl){
 if(!line.trim())continue;
 const w=JSON.parse(line),p=profiles.get(w.mint);if(!p)continue;
 let creator=w.creator??null; const firstBuy=new Map(),buys=[],sells=[];
 for(const ev of(w.events??[])){
  const ms=Number(ev.elapsed_ms);if(!Number.isFinite(ms)||ms<0||ms>10000||ev.status==="failed")continue;
  const create=ev.is_create_transaction===true||(ev.classification??[]).includes("create");
  for(const ix of(ev.trade_instructions??[])){
   if(ix.instructionName!=="TradeEvent")continue;
   const a=ix.decoded?.args??{};if(!creator)creator=a.creator??null;if(a.mint!==w.mint||!a.user||a.user===creator||create)continue;
   const row={wallet:a.user,ms,sol:Number(a.sol_amount??0)/1e9,buy:a.is_buy===true};
   if(row.buy){buys.push(row);firstBuy.set(row.wallet,Math.min(firstBuy.get(row.wallet)??Infinity,ms));}else sells.push(row);
  }
 }
 const prices=(p.trades??[]).filter(t=>Number(t.elapsed_ms)>=0&&Number(t.elapsed_ms)<=10000&&Number(t.spot_price_sol)>0).sort((a,b)=>Number(a.elapsed_ms)-Number(b.elapsed_ms));
 const pairs=[],wallets=[...firstBuy.keys()];
 for(let i=0;i<wallets.length;i++)for(let j=i+1;j<wallets.length;j++){
  const a=wallets[i],b=wallets[j],ta=firstBuy.get(a),tb=firstBuy.get(b);if(Math.abs(ta-tb)>1000)continue;
  const signal=Math.max(ta,tb),band=bands.find(x=>signal>=x.lo&&(signal<x.hi||(x.hi===10000&&signal<=10000)));if(!band)continue;
  const after=prices.filter(t=>Number(t.elapsed_ms)>signal);if(after.length<2)continue;
  const entry=Number(after[0].spot_price_sol),vals=after.map(t=>Number(t.spot_price_sol));
  pairs.push({a,b,signal_ms:signal,band:band.name,entry_price:entry,price_path:after.map(t=>({elapsed_ms:Number(t.elapsed_ms),price:Number(t.spot_price_sol)})),last_return_pct:(Number(after.at(-1).spot_price_sol)/entry-1)*100,
   mfe_pct:(Math.max(...vals)/entry-1)*100,mae_pct:(Math.min(...vals)/entry-1)*100,
   post_signal_external_sells:sells.filter(s=>s.ms>signal).length,launch_date:w.launch_received_at??null,mint:w.mint});
 }
 launches.push({mint:w.mint,launch_date:w.launch_received_at??null,pairs,external_buyer_count:firstBuy.size,
  external_buy_sol:buys.reduce((s,x)=>s+x.sol,0),external_sell_count:sells.length});
}
const pairMap=new Map();
for(const l of launches)for(const x of l.pairs){const key=[x.a,x.b].sort().join("|");if(!pairMap.has(key))pairMap.set(key,{wallets:[x.a,x.b],observations:[]});pairMap.get(key).observations.push(x);}
const repeated=[];
for(const obj of pairMap.values()){
 const obs=obj.observations.sort((a,b)=>String(a.launch_date).localeCompare(String(b.launch_date)));if(obs.length<2)continue;
 const byBand={};for(const band of bands){const rows=obs.filter(x=>x.band===band.name);byBand[band.name]={n:rows.length,return_pct:stats(rows.map(x=>x.last_return_pct)),mfe_pct:stats(rows.map(x=>x.mfe_pct)),mae_pct:stats(rows.map(x=>x.mae_pct))};}
 const walk=[];for(let i=2;i<obs.length;i++){const prior=obs.slice(0,i);walk.push({...obs[i],prior_pair_occurrences:i,prior_pair_positive_rate:100*prior.filter(x=>x.last_return_pct>0).length/prior.length});}
 repeated.push({wallets:obj.wallets,cooccurrence_launches:obs.length,first_seen:obs[0].launch_date,last_seen:obs.at(-1).launch_date,per_signal_time_band:byBand,
  walk_forward_known_pair:{n:walk.length,return_pct:stats(walk.map(x=>x.last_return_pct)),mfe_pct:stats(walk.map(x=>x.mfe_pct)),mae_pct:stats(walk.map(x=>x.mae_pct)),observations:walk}});
}
repeated.sort((a,b)=>b.cooccurrence_launches-a.cooccurrence_launches);
const walkRows=repeated.flatMap(x=>x.walk_forward_known_pair.observations)
 .sort((a,b)=>String(a.launch_date).localeCompare(String(b.launch_date))||a.mint.localeCompare(b.mint)||a.signal_ms-b.signal_ms);
const onePerMint=new Map();
for(const row of walkRows) if(!onePerMint.has(row.mint)||row.signal_ms<onePerMint.get(row.mint).signal_ms) onePerMint.set(row.mint,row);
const selected=[...onePerMint.values()];
const sim=(row,tp,sl)=>{
 const entry=row.entry_price;let exit=row.price_path.at(-1).price,reason="time";
 for(const point of row.price_path.slice(1)){
  const move=(point.price/entry-1)*100;
  if(move>=tp){exit=point.price;reason="tp";break;}
  if(move<=-sl){exit=point.price;reason="sl";break;}
 }
 const gross=exit/entry-1,net=(1+gross)*(1-0.0125)*(1-0.0125)-1;
 return {net_pct:net*100,gross_pct:gross*100,reason};
};
const strategyGrid=[[3,3],[5,3],[5,5],[8,5],[10,5],[12,6],[15,8],[20,8]];
const summarizeSim=rows=>{
 const out={entries:rows.length,unique_mints:new Set(rows.map(x=>x.mint)).size,strategies:{}};
 for(const [tp,sl] of strategyGrid){
  const results=rows.map(x=>sim(x,tp,sl)),values=results.map(x=>x.net_pct);
  out.strategies[`tp_${tp}_sl_${sl}`]={net_positive_pct:values.length?100*values.filter(x=>x>0).length/values.length:null,
   mean_net_pct:stats(values).mean,median_net_pct:stats(values).median,fixed_1_usd_total_pnl:values.reduce((s,x)=>s+x/100,0),
   exits:{tp:results.filter(x=>x.reason==="tp").length,sl:results.filter(x=>x.reason==="sl").length,time:results.filter(x=>x.reason==="time").length}};
 }
 return out;
};
const onePositionPerMintSimulation={overall:summarizeSim(selected),by_signal_time_band:{}};
for(const band of bands) onePositionPerMintSimulation.by_signal_time_band[band.name]=summarizeSim(selected.filter(x=>x.band===band.name));
const all=launches.flatMap(x=>x.pairs),byBand={};
for(const band of bands){const rows=all.filter(x=>x.band===band.name);byBand[band.name]={observations:rows.length,unique_launches:new Set(rows.map(x=>x.mint)).size,
 return_pct:stats(rows.map(x=>x.last_return_pct)),mfe_pct:stats(rows.map(x=>x.mfe_pct)),mae_pct:stats(rows.map(x=>x.mae_pct)),
 post_signal_sell_rate_pct:rows.length?100*rows.filter(x=>x.post_signal_external_sells>0).length/rows.length:null};}
const report={generated_at:new Date().toISOString(),cohort:"normal-mode launches only; Mayhem excluded; launches with price profiles and wallet windows",
 horizon_ms:10000,pair_rule:"two distinct external buyers with first-buy receipt times within 1000ms; signal at later first-buy time",
 timing_basis:"local confirmed-notification receipt time, not exact chain execution time",normal_launches:launches.length,pair_signal_observations:all.length,
 signal_time_bands:byBand,repeated_wallet_pairs:repeated,one_position_per_mint_simulation:onePositionPerMintSimulation,
 hypotheses:["Delayed coordinated arrival: compare all signal-time bands, not only first 500ms.",
 "Rolling flow acceleration: unique buyers and net external SOL flow over 250ms/500ms/1s windows.",
 "Absorption: sell flow rises while spot price holds or makes higher lows.",
 "Concentration and wallet entropy: distinguish broad demand from one-wallet domination.",
 "Sell synchrony: determine whether group exits precede price deterioration or follow it.",
 "Second-wave confirmation: cluster arrival followed by positive net flow and a fresh local high.",
 "Funding ancestry: enrich pre-launch wallet funding graph; shared funding is stronger than co-occurrence."],
 limitations:["Co-occurrence does not prove common ownership, coordination or insider status.",
 "The 1-second pair proximity is exploratory; repeat at 250ms, 500ms, 2s and 3s.",
 "Receipt timestamps are provisional and may misorder sub-second/ same-slot events.",
 "Returns are spot-path proxies, not $1 fills; fees, impact, latency, priority fees, failures, taxes and sellability are not modeled.",
 "Pairs overlap within launches and are not independent; report unique launches alongside pair counts.",
 "Walk-forward requires two prior appearances of a pair but still needs later-session validation."]};
fs.writeFileSync(path.join(dir,"time_dependent_wallet_strategy.json"),JSON.stringify(report,null,2));
console.log(JSON.stringify({output:"time_dependent_wallet_strategy.json",normal_launches:launches.length,pair_signal_observations:all.length,signal_time_bands:byBand,repeated_pairs:repeated.length},null,2));
