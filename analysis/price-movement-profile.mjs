import fs from "node:fs";
import path from "node:path";
import readline from "node:readline";

const dir = process.argv[2];
if (!dir) throw new Error("Usage: node analysis/price-movement-profile.mjs <session-directory>");
const inputPath = path.join(dir, "coin_windows_10s.jsonl");
const input = fs.createReadStream(inputPath, { encoding: "utf8" });
const rl = readline.createInterface({ input, crlfDelay: Infinity });

const norm = x => String(x).replace(/[^a-z0-9]/gi, "").toLowerCase();
function findFields(root) {
  const found = new Map();
  const seen = new Set();
  function walk(x, depth = 0) {
    if (!x || typeof x !== "object" || depth > 8 || seen.has(x)) return;
    seen.add(x);
    for (const [k, v] of Object.entries(x)) {
      const key = norm(k);
      if (["solamount", "tokenamount", "isbuy", "virtualsolreserves", "virtualtokenreserves", "realsolreserves", "realtokenreserves", "fee", "creatorfee"].includes(key) && (typeof v !== "object" || v === null)) {
        if (!found.has(key)) found.set(key, v);
      }
      if (v && typeof v === "object") walk(v, depth + 1);
    }
  }
  walk(root);
  return found;
}
function number(v) {
  if (typeof v === "bigint") return Number(v);
  if (typeof v === "string" && /^\d+$/.test(v)) return Number(v);
  return Number(v);
}
const quantile = (xs, q) => {
  if (!xs.length) return null;
  const a = [...xs].sort((x,y) => x-y), p=(a.length-1)*q, lo=Math.floor(p), hi=Math.ceil(p);
  return a[lo] + (a[hi]-a[lo])*(p-lo);
};
const summarize = xs => ({
  n: xs.length,
  median: quantile(xs, .5), p10: quantile(xs, .1), p25: quantile(xs, .25),
  p75: quantile(xs, .75), p90: quantile(xs, .9),
  positive_pct: xs.length ? 100*xs.filter(x=>x>0).length/xs.length : null
});
const all = [];
let tradeInstructionsSeen = 0, usableTradeEvents = 0, noDecodedFields = 0;
for await (const line of rl) {
  if (!line.trim()) continue;
  const w = JSON.parse(line);
  const trades = [];
  for (const e of (w.events ?? [])) {
    if (e.status !== "successful") continue;
    for (const ix of (e.trade_instructions ?? [])) {
      tradeInstructionsSeen++;
      const f = findFields(ix);
      const solRaw = number(f.get("solamount"));
      const tokenRaw = number(f.get("tokenamount"));
      const transfer = (e.token_transfers ?? []).find(t => t.mint === w.mint);
      const decimals = Number(transfer?.decimals ?? 6);
      if (Number.isFinite(solRaw) && solRaw > 0 && Number.isFinite(tokenRaw) && tokenRaw > 0) {
        const price = (solRaw / 1e9) / (tokenRaw / (10 ** decimals));
        if (Number.isFinite(price) && price > 0) {
          trades.push({
            elapsed_ms: Number(e.elapsed_ms), price_sol: price,
            is_buy: f.has("isbuy") ? Boolean(f.get("isbuy")) : (e.classification ?? []).includes("buy"),
            sol_amount: solRaw / 1e9, token_amount: tokenRaw / (10 ** decimals),
            fee_raw: f.has("fee") ? number(f.get("fee")) : null,
            signature: e.signature, slot: e.slot
          });
          usableTradeEvents++;
        } else noDecodedFields++;
      } else noDecodedFields++;
    }
  }
  trades.sort((a,b)=>a.elapsed_ms-b.elapsed_ms);
  const prices = trades.map(t=>t.price_sol);
  const first = prices[0], last = prices.at(-1);
  const earlyBuys = [], earlySells = [];
  for (const e of (w.events ?? [])) {
    if (e.status !== "successful" || e.elapsed_ms < 0 || e.elapsed_ms > 2000) continue;
    const labels=e.classification ?? [];
    const ts=(e.token_transfers ?? []).filter(t=>t.mint===w.mint);
    if (labels.includes("buy") && !labels.includes("sell")) {
      const buyers=new Set();
      for (const t of ts) {
        const buyer=t.toUserAccount;
        if (buyer && (e.native_transfers ?? []).some(n=>n.fromUserAccount===buyer && Number(n.amount)>0)) buyers.add(buyer);
      }
      if (buyers.size) earlyBuys.push({buyers:[...buyers]});
    } else if (labels.includes("sell") && !labels.includes("buy") && ts.length) earlySells.push(e);
  }
  const distinct=new Set(earlyBuys.flatMap(x=>x.buyers));
  const candidate=earlyBuys.length>=5 && distinct.size>=4 && earlySells.length<=1;
  all.push({
    mint:w.mint, trade_count:trades.length, trades, candidate,
    first_price_sol:first ?? null, last_price_sol:last ?? null,
    return_pct:first && last ? (last/first-1)*100 : null,
    high_vs_first_pct:first && prices.length ? (Math.max(...prices)/first-1)*100 : null,
    low_vs_first_pct:first && prices.length ? (Math.min(...prices)/first-1)*100 : null
  });
}
const withPrices=all.filter(x=>x.trade_count>=2 && x.return_pct!==null);
const candidates=withPrices.filter(x=>x.candidate);
const rejected=withPrices.filter(x=>!x.candidate);
const report={
  generated_at:new Date().toISOString(),
  time_basis:"local confirmed-notification receipt time; ordering is provisional, not exact chain execution order",
  price_basis:"decoded Pump TradeEvent solAmount/tokenAmount; price is executed swap ratio in SOL per token, before any separately assessed strategy-level execution costs",
  launches:all.length,
  trade_instructions_seen:tradeInstructionsSeen,
  usable_trade_events:usableTradeEvents,
  trade_instructions_without_decoded_amounts:noDecodedFields,
  launches_with_two_or_more_prices:withPrices.length,
  all_launches:{
    return_10s_proxy_pct:summarize(withPrices.map(x=>x.return_pct)),
    max_upside_from_first_trade_pct:summarize(withPrices.map(x=>x.high_vs_first_pct)),
    max_downside_from_first_trade_pct:summarize(withPrices.map(x=>x.low_vs_first_pct)),
    trade_count:summarize(all.map(x=>x.trade_count))
  },
  v02_candidate_cohort:{
    launches:candidates.length,
    return_10s_proxy_pct:summarize(candidates.map(x=>x.return_pct)),
    max_upside_from_first_trade_pct:summarize(candidates.map(x=>x.high_vs_first_pct)),
    max_downside_from_first_trade_pct:summarize(candidates.map(x=>x.low_vs_first_pct))
  },
  non_candidate_cohort:{
    launches:rejected.length,
    return_10s_proxy_pct:summarize(rejected.map(x=>x.return_pct)),
    max_upside_from_first_trade_pct:summarize(rejected.map(x=>x.high_vs_first_pct)),
    max_downside_from_first_trade_pct:summarize(rejected.map(x=>x.low_vs_first_pct))
  },
  limitations:[
    "Only decoded trade events with both solAmount and tokenAmount are used; raw transfer sums are not treated as swap amounts.",
    "The first-to-last executed trade ratio is a market-activity proxy, not a guaranteed entry-to-exit return.",
    "No simulated position is assumed. Fee, priority fee, slippage, latency, and sellability must be incorporated before strategy profitability is evaluated.",
    "Receipt-time ordering can differ from on-chain ordering, especially for same-slot transactions."
  ],
  per_launch:all
};
const out=path.join(dir,"price_movement_profile.json");
fs.writeFileSync(out,JSON.stringify(report,null,2));
console.log(JSON.stringify({...report,per_launch:"written to price_movement_profile.json"},null,2));
