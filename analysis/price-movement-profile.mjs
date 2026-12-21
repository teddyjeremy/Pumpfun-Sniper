import fs from "node:fs";
import path from "node:path";
import readline from "node:readline";

const dir = process.argv[2];
if (!dir) throw new Error("Usage: node analysis/price-movement-profile.mjs <session-directory>");
const rl = readline.createInterface({ input: fs.createReadStream(path.join(dir, "coin_windows_10s.jsonl"), { encoding: "utf8" }), crlfDelay: Infinity });
const norm = x => String(x).replace(/[^a-z0-9]/gi, "").toLowerCase();
const num = v => {
  if (typeof v === "number") return v;
  if (typeof v === "string" && /^\d+(\.\d+)?$/.test(v)) return Number(v);
  return NaN;
};
const bool = v => v === true || v === 1 || String(v).toLowerCase() === "true" || String(v) === "1";
const quantile = (xs, q) => {
  if (!xs.length) return null;
  const a=[...xs].sort((x,y)=>x-y), p=(a.length-1)*q, lo=Math.floor(p), hi=Math.ceil(p);
  return a[lo]+(a[hi]-a[lo])*(p-lo);
};
const summarize = xs => ({
  n:xs.length, median:quantile(xs,.5), p10:quantile(xs,.1), p25:quantile(xs,.25),
  p75:quantile(xs,.75), p90:quantile(xs,.9),
  positive_pct:xs.length?100*xs.filter(x=>x>0).length/xs.length:null,
  negative_pct:xs.length?100*xs.filter(x=>x<0).length/xs.length:null
});
const pct=(a,b)=>a>0&&Number.isFinite(b)?(b/a-1)*100:null;
function collectObjects(root, out=[], seen=new Set(), depth=0) {
  if (!root || typeof root !== "object" || depth>12 || seen.has(root)) return out;
  seen.add(root); out.push(root);
  for (const v of Object.values(root)) if (v && typeof v==="object") collectObjects(v,out,seen,depth+1);
  return out;
}
function directFields(obj) {
  const m=new Map();
  for (const [k,v] of Object.entries(obj ?? {})) m.set(norm(k),v);
  return m;
}
function makeTradeCandidate(obj, meta={}) {
  const f=directFields(obj);
  const solRaw=num(f.get("solamount") ?? f.get("sol_amount"));
  const tokenRaw=num(f.get("tokenamount") ?? f.get("token_amount"));
  if (!(solRaw>0 && tokenRaw>0)) return null;
  const dir=f.has("isbuy") ? bool(f.get("isbuy")) : null;
  return {
    mint:f.get("mint") ?? null,
    sol_raw:solRaw,token_raw:tokenRaw,is_buy:dir,
    virtual_sol_raw:num(f.get("virtualsolreserves") ?? f.get("virtual_sol_reserves")),
    virtual_token_raw:num(f.get("virtualtokenreserves") ?? f.get("virtual_token_reserves")),
    real_sol_raw:num(f.get("realsolreserves") ?? f.get("real_sol_reserves")),
    real_token_raw:num(f.get("realtokenreserves") ?? f.get("real_token_reserves")),
    fee_bps:num(f.get("feebasispoints") ?? f.get("fee_basis_points")),
    creator_fee_bps:num(f.get("creatorfeebasispoints") ?? f.get("creator_fee_basis_points")),
    fee_raw:num(f.get("fee")),
    creator_fee_raw:num(f.get("creatorfee") ?? f.get("creator_fee")),
    buyback_fee_raw:num(f.get("buybackfee") ?? f.get("buyback_fee")),
    mayhem_mode:bool(f.get("mayhemmode")),
    trader_wallet:f.get("user") ?? f.get("trader") ?? f.get("buyer") ?? null,
    creator_wallet:f.get("creator") ?? f.get("coincreator") ?? null,
    instruction_index:meta.instruction_index ?? null,
    inner_instruction_index:meta.inner_instruction_index ?? null,
    program_id:meta.program_id ?? null,
    source_name:meta.source_name ?? String(obj.name ?? obj.eventName ?? obj.instructionName ?? obj.type ?? "decoded_object")
  };
}
function findTradeCandidates(event, expectedMint) {
  const candidates=[];
  for (const ix of (event.trade_instructions ?? [])) {
    const args=ix?.decoded?.args ?? ix?.decoded ?? {};
    const c=makeTradeCandidate(args,{
      instruction_index:ix.instructionIndex ?? null,
      inner_instruction_index:ix.innerInstructionIndex ?? null,
      program_id:ix.programId ?? null,
      source_name:ix.instructionName ?? ix.name ?? null
    });
    if (c && (!c.mint || c.mint===expectedMint)) candidates.push(c);
  }
  if (!candidates.length) {
    const roots=[event.parsed_events,event.transaction_summary,event.parsed_data];
    for (const root of roots) {
      const objects=[];
      collectObjects(root,objects);
      for (const obj of objects) {
        const c=makeTradeCandidate(obj);
        if (c && (!c.mint || c.mint===expectedMint)) candidates.push(c);
      }
    }
  }
  const unique=new Map();
  for (const c of candidates) {
    const key=[c.mint,c.sol_raw,c.token_raw,c.is_buy,c.trader_wallet,c.creator_wallet].join(":");
    if (!unique.has(key) || (unique.get(key).instruction_index===null && c.instruction_index!==null)) unique.set(key,c);
  }
  return [...unique.values()];
}
function orderTradesByTokenReserve(trades) {
  const usable=trades.filter(t=>Number.isFinite(t.pre_token_reserve_raw)&&Number.isFinite(t.post_token_reserve_raw));
  const fallback=trades.filter(t=>!Number.isFinite(t.pre_token_reserve_raw)||!Number.isFinite(t.post_token_reserve_raw));
  if (!usable.length) {
    const ordered=[...trades].sort((a,b)=>a.elapsed_ms-b.elapsed_ms);
    return {trades:ordered,quality:{basis:"receipt_time_fallback",total_events:trades.length,ordered_events:ordered.length,coverage_pct:0,chain_count:0,ambiguous_links:0,fallback_events:trades.length}};
  }
  const keyState=v=>String(v);
  const byPre=new Map(), postStates=new Set();
  usable.forEach((t,i)=>{
    const k=keyState(t.pre_token_reserve_raw);
    if (!byPre.has(k)) byPre.set(k,[]);
    byPre.get(k).push(i);
    postStates.add(keyState(t.post_token_reserve_raw));
  });
  const used=new Set(), chains=[];
  let ambiguous=0;
  const cmp=(a,b)=>(Number(a.slot??0)-Number(b.slot??0))||(a.elapsed_ms-b.elapsed_ms)||
    (Number(a.instruction_index??0)-Number(b.instruction_index??0))||
    String(a.signature??"").localeCompare(String(b.signature??""));
  const starts=usable.map((t,i)=>i).filter(i=>!postStates.has(keyState(usable[i].pre_token_reserve_raw))).sort((i,j)=>cmp(usable[i],usable[j]));
  function walk(start) {
    const chain=[];
    let current=start;
    while (current!==null && !used.has(current)) {
      used.add(current);
      chain.push(usable[current]);
      const next=(byPre.get(keyState(usable[current].post_token_reserve_raw))??[]).filter(i=>!used.has(i));
      if (next.length>1) ambiguous++;
      current=next.length?next.sort((i,j)=>cmp(usable[i],usable[j]))[0]:null;
    }
    if (chain.length) chains.push(chain);
  }
  for (const start of starts) if (!used.has(start)) walk(start);
  const leftovers=usable.map((t,i)=>i).filter(i=>!used.has(i)).sort((i,j)=>cmp(usable[i],usable[j]));
  for (const start of leftovers) if (!used.has(start)) walk(start);
  chains.sort((a,b)=>cmp(a[0],b[0]));
  const ordered=chains.flat();
  ordered.push(...fallback.sort((a,b)=>a.elapsed_ms-b.elapsed_ms));
  return {
    trades:ordered,
    quality:{
      basis:"virtual_token_reserve_continuity",
      total_events:trades.length,
      reserve_linked_events:usable.length,
      ordered_events:ordered.length,
      longest_chain_events:Math.max(0,...chains.map(c=>c.length)),
      coverage_pct:trades.length?100*usable.length/trades.length:0,
      chain_count:chains.length,
      ambiguous_links:ambiguous,
      fallback_events:fallback.length
    }
  };
}
const rows=[];
const diagnostics={instruction_names:{},event_names:{},candidate_pairs:0,unique_trade_pairs:0,records_with_parsed_events:0,records_with_summary:0,records_with_parsed_data:0,trade_events_with_reserves:0,trade_events_with_trader_creator_identity:0};
for await (const line of rl) {
  if (!line.trim()) continue;
  const w=JSON.parse(line), trades=[], seenSigs=new Set();
  const earlyBuySignatures=new Set(), earlySellSignatures=new Set(), earlyBuyerWallets=new Set();
  for (const e of (w.events ?? [])) {
    if (e.status!=="successful" || !e.signature || seenSigs.has(e.signature)) continue;
    seenSigs.add(e.signature);
    if ((e.parsed_events ?? []).length) diagnostics.records_with_parsed_events++;
    if (e.transaction_summary) diagnostics.records_with_summary++;
    if (e.parsed_data) diagnostics.records_with_parsed_data++;
    for (const ix of (e.trade_instructions ?? [])) {
      const name=String(ix.instructionName ?? ix.name ?? "unknown");
      diagnostics.instruction_names[name]=(diagnostics.instruction_names[name]??0)+1;
    }
    for (const ev of (e.parsed_events ?? [])) {
      const name=String(ev.name ?? ev.eventName ?? ev.type ?? "unknown");
      diagnostics.event_names[name]=(diagnostics.event_names[name]??0)+1;
    }
    if (Number(e.elapsed_ms)>=0 && Number(e.elapsed_ms)<=2000) {
      const labels=e.classification ?? [];
      const mintTransfers=(e.token_transfers ?? []).filter(t=>t.mint===w.mint);
      const eventCandidates=findTradeCandidates(e,w.mint);
      const creatorWallet=w.creator ?? eventCandidates.find(c=>c.creator_wallet)?.creator_wallet ?? null;
      const eventHasTraderIdentity=eventCandidates.some(c=>c.trader_wallet);
      if (e.status==="successful" && labels.includes("buy") && !labels.includes("sell")) {
        const qualifying=[];
        for (const t of mintTransfers) {
          const buyer=t.toUserAccount;
          const isCreator=buyer && creatorWallet && buyer===creatorWallet;
          const isKnownTrader=eventCandidates.some(c=>c.trader_wallet===buyer);
          const createWithoutIdentity=labels.includes("create") && (!eventHasTraderIdentity || !creatorWallet);
          if (buyer && !isCreator && !createWithoutIdentity &&
              (e.native_transfers ?? []).some(n=>n.fromUserAccount===buyer && Number(n.amount)>0) &&
              (!eventHasTraderIdentity || isKnownTrader)) qualifying.push(buyer);
        }
        if (qualifying.length) {
          earlyBuySignatures.add(e.signature);
          for (const buyer of qualifying) earlyBuyerWallets.add(buyer);
        }
      } else if (e.status==="successful" && labels.includes("sell") && !labels.includes("buy") && mintTransfers.length) {
        earlySellSignatures.add(e.signature);
      }
    }
    const candidates=findTradeCandidates(e,w.mint);
    diagnostics.candidate_pairs+=candidates.length;
    diagnostics.trade_events_with_trader_creator_identity+=candidates.filter(c=>c.trader_wallet && c.creator_wallet).length;
    // Deduplicate repeated copies of the same decoded amount pair within one transaction.
    const unique=new Map();
    for (const c of candidates) unique.set([c.sol_raw,c.token_raw,c.is_buy,c.trader_wallet,c.creator_wallet].join(":"),c);
    diagnostics.unique_trade_pairs+=unique.size;
    const transfer=(e.token_transfers ?? []).find(t=>t.mint===w.mint);
    const decimals=Number(transfer?.decimals ?? 6);
    for (const c of unique.values()) {
      const sol=c.sol_raw/1e9, token=c.token_raw/(10**decimals), executionPrice=sol/token;
      const spotPrice=c.virtual_sol_raw>0 && c.virtual_token_raw>0
        ? (c.virtual_sol_raw/1e9)/(c.virtual_token_raw/(10**decimals)) : null;
      if (spotPrice!==null) diagnostics.trade_events_with_reserves++;
      if (!(executionPrice>0 && Number.isFinite(executionPrice))) continue;
      trades.push({
        elapsed_ms:Number(e.elapsed_ms),
        price_sol:executionPrice,
        execution_price_sol:executionPrice,
        spot_price_sol:spotPrice,
        sol_amount:sol,token_amount:token,is_buy:c.is_buy,
        virtual_sol_reserves_sol:Number.isFinite(c.virtual_sol_raw)?c.virtual_sol_raw/1e9:null,
        virtual_token_reserves:Number.isFinite(c.virtual_token_raw)?c.virtual_token_raw/(10**decimals):null,
        pre_token_reserve_raw:Number.isFinite(c.virtual_token_raw)&&c.is_buy!==null?(c.is_buy?c.virtual_token_raw+c.token_raw:c.virtual_token_raw-c.token_raw):null,
        post_token_reserve_raw:Number.isFinite(c.virtual_token_raw)?c.virtual_token_raw:null,
        real_sol_reserves_sol:Number.isFinite(c.real_sol_raw)?c.real_sol_raw/1e9:null,
        real_token_reserves:Number.isFinite(c.real_token_raw)?c.real_token_raw/(10**decimals):null,
        fee_bps:Number.isFinite(c.fee_bps)?c.fee_bps:null,
        creator_fee_bps:Number.isFinite(c.creator_fee_bps)?c.creator_fee_bps:null,
        fee_sol:Number.isFinite(c.fee_raw)?c.fee_raw/1e9:null,
        creator_fee_sol:Number.isFinite(c.creator_fee_raw)?c.creator_fee_raw/1e9:null,
        buyback_fee_sol:Number.isFinite(c.buyback_fee_raw)?c.buyback_fee_raw/1e9:null,
        mayhem_mode:c.mayhem_mode,
        trader_wallet:c.trader_wallet,creator_wallet:c.creator_wallet ?? w.creator,
        is_creator_trade:Boolean(c.trader_wallet && (w.creator ?? c.creator_wallet) && c.trader_wallet===(w.creator ?? c.creator_wallet)),
        instruction_index:c.instruction_index,inner_instruction_index:c.inner_instruction_index,
        source_name:c.source_name,signature:e.signature,slot:e.slot
      });
    }
  }
  const orderedTrades=orderTradesByTokenReserve(trades);
  trades.splice(0,trades.length,...orderedTrades.trades);
  const orderQuality=orderedTrades.quality;
  const secondBars=Array.from({length:10},(_,second)=>{
    const ts=trades.filter(t=>t.elapsed_ms>=second*1000&&t.elapsed_ms<(second+1)*1000);
    if (!ts.length) return {second,trade_count:0,open:null,high:null,low:null,close:null,sol_volume:0,buy_count:0,sell_count:0};
    const ps=ts.map(t=>t.spot_price_sol ?? t.price_sol);
    return {
      second,trade_count:ts.length,open:ps[0],high:Math.max(...ps),low:Math.min(...ps),close:ps.at(-1),
      sol_volume:ts.reduce((sum,t)=>sum+t.sol_amount,0),
      buy_count:ts.filter(t=>t.is_buy===true).length,
      sell_count:ts.filter(t=>t.is_buy===false).length
    };
  });
  const prices=trades.map(t=>t.spot_price_sol ?? t.price_sol);
  const first=trades[0], last=trades.at(-1);
  const executionPrices=trades.map(t=>t.execution_price_sol);
  const spotPrices=trades.map(t=>t.spot_price_sol).filter(Number.isFinite);
  const entryIndex=trades.findIndex(t=>t.elapsed_ms>=2000 && t.elapsed_ms<=10000 && t.is_buy===true && !t.is_creator_trade);
  const entry=entryIndex>=0?trades[entryIndex]:null;
  const postEntry=entry?trades.slice(entryIndex):[];
  const postPrices=postEntry.map(t=>t.spot_price_sol ?? t.price_sol);
  const earlyTrades=trades.filter(t=>t.elapsed_ms>=0&&t.elapsed_ms<=2000);
  const max10=prices.length?Math.max(...prices):null, min10=prices.length?Math.min(...prices):null;
  rows.push({
    mint:w.mint,trade_count:trades.length,trades,second_bars:secondBars,order_quality:orderQuality,
    qualifying_buy_transactions_2s:earlyBuySignatures.size,
    distinct_qualifying_buyers_2s:earlyBuyerWallets.size,
    qualifying_sell_transactions_2s:earlySellSignatures.size,
    v02_candidate:earlyBuySignatures.size>=5 && earlyBuyerWallets.size>=4 && earlySellSignatures.size<=1,
    first_trade_price_sol:first?.price_sol??null,last_trade_price_sol:last?.price_sol??null,
    first_to_last_trade_change_pct:first&&last?pct(first.price_sol,last.price_sol):null,
    first_to_last_execution_change_pct:executionPrices.length>=2?pct(executionPrices[0],executionPrices.at(-1)):null,
    first_to_last_spot_change_pct:spotPrices.length>=2?pct(spotPrices[0],spotPrices.at(-1)):null,
    high_vs_first_trade_pct:first&&max10!==null?pct(first.price_sol,max10):null,
    low_vs_first_trade_pct:first&&min10!==null?pct(first.price_sol,min10):null,
    trades_first_2s:earlyTrades.length,
    entry_after_2s:entry?{elapsed_ms:entry.elapsed_ms,price_sol:entry.price_sol}:null,
    return_entry_to_last_pct:entry&&last?pct(entry.price_sol,last.price_sol):null,
    return_entry_fill_to_last_spot_pct:entry&&last?pct(entry.execution_price_sol,last.spot_price_sol ?? last.price_sol):null,
    max_favourable_after_entry_pct:entry&&postPrices.length?pct(entry.price_sol,Math.max(...postPrices)):null,
    max_adverse_after_entry_pct:entry&&postPrices.length?pct(entry.price_sol,Math.min(...postPrices)):null
  });
}
const priced=rows.filter(x=>x.trade_count>=2&&x.first_to_last_trade_change_pct!==null);
const withEntry=rows.filter(x=>x.entry_after_2s&&x.return_entry_to_last_pct!==null);
const summarizeCohort=cohort=>{
  const p=cohort.filter(x=>x.trade_count>=2&&x.first_to_last_trade_change_pct!==null);
  const e=cohort.filter(x=>x.entry_after_2s&&x.return_entry_to_last_pct!==null);
  return {
    launches:cohort.length,
    launches_with_two_or_more_prices:p.length,
    first_to_last_trade_change_pct:summarize(p.map(x=>x.first_to_last_trade_change_pct)),
    first_to_last_spot_change_pct:summarize(p.map(x=>x.first_to_last_spot_change_pct)),
    high_vs_first_trade_pct:summarize(p.map(x=>x.high_vs_first_trade_pct)),
    low_vs_first_trade_pct:summarize(p.map(x=>x.low_vs_first_trade_pct)),
    entry_after_2s_to_last_trade_pct:summarize(e.map(x=>x.return_entry_to_last_pct)),
    entry_fill_to_last_spot_pct:summarize(e.map(x=>x.return_entry_fill_to_last_spot_pct)),
    max_favourable_after_entry_pct:summarize(e.map(x=>x.max_favourable_after_entry_pct).filter(Number.isFinite)),
    max_adverse_after_entry_pct:summarize(e.map(x=>x.max_adverse_after_entry_pct).filter(Number.isFinite))
  };
};
const v02=rows.filter(x=>x.v02_candidate), nonV02=rows.filter(x=>!x.v02_candidate);
const orderRows=rows.filter(x=>x.trade_count>0);
const totalOrderEvents=orderRows.reduce((n,x)=>n+x.order_quality.total_events,0);
const totalLongestChainEvents=orderRows.reduce((n,x)=>n+x.order_quality.longest_chain_events,0);
const orderQualitySummary={
  coins_with_trade_events:orderRows.length,
  fully_linked_coins:orderRows.filter(x=>x.order_quality.chain_count===1 && x.order_quality.fallback_events===0).length,
  total_trade_events:totalOrderEvents,
  events_in_longest_chains:totalLongestChainEvents,
  overall_longest_chain_coverage_pct:totalOrderEvents?100*totalLongestChainEvents/totalOrderEvents:null,
  coins_with_gaps:orderRows.filter(x=>x.order_quality.chain_count>1 || x.order_quality.fallback_events>0).length,
  total_ambiguous_links:orderRows.reduce((n,x)=>n+x.order_quality.ambiguous_links,0)
};
const report={
  generated_at:new Date().toISOString(),
  time_basis:"local confirmed-notification receipt time; provisional ordering, not exact chain execution time",
  price_basis:"decoded SOL/token amount pairs found within Helius parsed event, transaction summary, parsed data or decoded instruction objects; assumes raw lamports and raw token units with mint decimals",
  launches:rows.length,diagnostics,
  order_quality_summary:orderQualitySummary,
  coverage:{
    launches_with_any_decoded_trade_price:rows.filter(x=>x.trade_count>0).length,
    launches_with_two_or_more_decoded_trade_prices:priced.length,
    launches_with_buy_entry_after_2s:withEntry.length,
    percent_launches_with_price:rows.length?100*rows.filter(x=>x.trade_count>0).length/rows.length:0
  },
  all_launches:{
    first_to_last_trade_change_pct:summarize(priced.map(x=>x.first_to_last_trade_change_pct)),
    first_to_last_spot_change_pct:summarize(priced.map(x=>x.first_to_last_spot_change_pct)),
    high_vs_first_trade_pct:summarize(priced.map(x=>x.high_vs_first_trade_pct)),
    low_vs_first_trade_pct:summarize(priced.map(x=>x.low_vs_first_trade_pct)),
    entry_after_2s_to_last_trade_pct:summarize(withEntry.map(x=>x.return_entry_to_last_pct)),
    entry_fill_to_last_spot_pct:summarize(withEntry.map(x=>x.return_entry_fill_to_last_spot_pct)),
    max_favourable_after_entry_pct:summarize(withEntry.map(x=>x.max_favourable_after_entry_pct).filter(Number.isFinite)),
    max_adverse_after_entry_pct:summarize(withEntry.map(x=>x.max_adverse_after_entry_pct).filter(Number.isFinite))
  },
  limitations:[
    "This is a decoded trade-price profile, not yet an executable PnL backtest.",
    "Price amount units and token decimals must be validated against sample decoded Pump events before trusting returns.",
    "The first-to-last trade price is not necessarily a price available to our bot at entry or exit.",
    "A post-2s first buy is used only as a provisional entry proxy; latency, fees, priority fees, slippage and sellability are not included.",
    "Transaction order is reconstructed by virtual-token-reserve continuity where possible; disconnected chains and ambiguous links are reported per coin.",
    "Launches with incomplete retained transaction windows must not be treated as complete 10-second observations."
  ],
  per_launch:rows
};
fs.writeFileSync(path.join(dir,"price_movement_profile.json"),JSON.stringify(report,null,2));
console.log(JSON.stringify({...report,per_launch:"written to price_movement_profile.json"},null,2));
