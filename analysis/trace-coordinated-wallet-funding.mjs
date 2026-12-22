import fs from "node:fs/promises";

const API_KEY = process.env.HELIUS_API_KEY;
if (!API_KEY) throw new Error("Missing HELIUS_API_KEY");
const cfg = JSON.parse(await fs.readFile("research/coordinated-wallet-candidates.json", "utf8"));
if (!Array.isArray(cfg.launches) || !cfg.launches.length) throw new Error("Candidate config must contain launch timestamps");

const lookbacks = [...new Set(cfg.lookback_days.map(Number).filter(x => Number.isFinite(x) && x > 0))].sort((a,b)=>a-b);
if (!lookbacks.length) throw new Error("No valid lookback_days configured");
const launchRows = cfg.launches.map(x => ({...x, launchSec: Math.floor(Date.parse(x.launch_time)/1000)}));
if (launchRows.some(x => !Number.isFinite(x.launchSec))) throw new Error("Invalid launch_time in candidate config");
const maxDays = Math.max(...lookbacks);
const start = Math.min(...launchRows.map(x=>x.launchSec)) - maxDays * 86400;
const end = Math.max(...launchRows.map(x=>x.launchSec)) + 1;

// Conservative default: at most two 1,000-transaction pages per wallet.
// Raise MAX_PAGES_PER_WALLET only after inspecting whether the result is truncated.
const configuredMaxPages = Number.parseInt(process.env.MAX_PAGES_PER_WALLET ?? "2", 10);
const maxPagesPerWallet = Number.isSafeInteger(configuredMaxPages) && configuredMaxPages > 0
  ? Math.min(configuredMaxPages, 10)
  : 2;
const endpoint = `https://mainnet.helius-rpc.com/?api-key=${API_KEY}`;
const sleep = ms => new Promise(r => setTimeout(r, ms));

async function rpc(address, paginationToken) {
  const config = {
    transactionDetails: "full",
    sortOrder: "desc",
    limit: 1000,
    encoding: "jsonParsed",
    maxSupportedTransactionVersion: 1,
    filters: {
      blockTime: { gte: start, lt: end },
      status: "succeeded",
      // Native SOL transfers reference the wallet address directly. Do not
      // pull every associated token-account transaction for this funding audit.
      tokenAccounts: "none"
    },
    ...(paginationToken ? { paginationToken } : {})
  };
  for (let attempt = 0; attempt < 6; attempt++) {
    const response = await fetch(endpoint, {
      method: "POST",
      headers: {"content-type":"application/json"},
      body: JSON.stringify({jsonrpc:"2.0",id:1,method:"getTransactionsForAddress",params:[address,config]})
    });
    const body = await response.json();
    if (response.ok && !body.error) return body.result;
    if (response.status === 429 || response.status >= 500) {
      await sleep(1000 * (attempt + 1));
      continue;
    }
    throw new Error(`Helius RPC error for ${address}: HTTP ${response.status} ${JSON.stringify(body.error || body).slice(0,1000)}`);
  }
  throw new Error(`Helius retries exhausted for ${address}`);
}

function pubkey(x) { return typeof x === "string" ? x : x?.pubkey; }
function collectInstructions(tx) {
  const top = tx.transaction?.message?.instructions || [];
  const inner = (tx.meta?.innerInstructions || []).flatMap(x => x.instructions || []);
  return [...top, ...inner];
}
function nativeTransfers(tx) {
  const out = [];
  for (const ix of collectInstructions(tx)) {
    if (ix.program !== "system" || !["transfer", "transferWithSeed"].includes(ix.parsed?.type)) continue;
    const info = ix.parsed.info || {};
    const from = info.source ?? info.from;
    const to = info.destination ?? info.to;
    if (from && to && info.lamports != null) {
      out.push({from, to, lamports:Number(info.lamports), source:ix.parsed.type});
    }
  }
  return out;
}
function summarizeTx(tx, target) {
  const inbound = nativeTransfers(tx).filter(x => x.to === target);
  const accountKeys = (tx.transaction?.message?.accountKeys || []).map(pubkey).filter(Boolean);
  return {
    signature: tx.transaction?.signatures?.[0] || tx.signature || null,
    blockTime: tx.blockTime ?? null,
    slot: tx.slot ?? null,
    transactionIndex: tx.transactionIndex ?? null,
    feePayer: pubkey((tx.transaction?.message?.accountKeys || [])[0]) || null,
    feeLamports: tx.meta?.fee ?? null,
    inboundSolTransfers: inbound.map(t => ({
      from:t.from, sol:t.lamports/1e9, lamports:t.lamports, source:t.source
    })),
    accountKeysCount: accountKeys.length,
    signers: (tx.transaction?.message?.accountKeys || [])
      .filter(x => typeof x === "object" && x.signer).map(pubkey)
  };
}

const results = [];
for (const wallet of cfg.wallets) {
  let token = null, pages = 0, transactions = [], truncated = false;
  do {
    const page = await rpc(wallet.address, token);
    const rows = page?.data || [];
    transactions.push(...rows);
    token = page?.paginationToken || null;
    pages++;
    if (token && pages >= maxPagesPerWallet) {
      truncated = true;
      break;
    }
    if (token) await sleep(150);
  } while (token);
  const parsed = transactions.map(tx => summarizeTx(tx, wallet.address));
  const incoming = parsed.flatMap(tx => tx.inboundSolTransfers.map(t => ({
    wallet: wallet.address, funder: t.from, sol: t.sol,
    blockTime: tx.blockTime, slot: tx.slot, signature: tx.signature,
    feePayer: tx.feePayer, source: t.source
  })));
  const times = parsed.map(x=>x.blockTime).filter(Number.isFinite);
  results.push({
    wallet: wallet.address, role: wallet.role, pages,
    transactionCount: transactions.length,
    truncated,
    firstObservedBlockTime: times.length ? Math.min(...times) : null,
    lastObservedBlockTime: times.length ? Math.max(...times) : null,
    incomingSolTransfers: incoming,
    transactions: parsed
  });
  console.log(`Fetched ${transactions.length} direct-address transactions for ${wallet.address} (${pages} pages; truncated=${truncated})`);
}

const byWallet = new Map(results.map(x=>[x.wallet,x]));
const perLaunch = [];
for (const launch of launchRows) {
  const windows = [];
  for (const days of lookbacks) {
    const cutoff = launch.launchSec - days * 86400;
    const transfers = results.flatMap(result =>
      result.incomingSolTransfers.filter(t =>
        Number.isFinite(t.blockTime) && t.blockTime >= cutoff && t.blockTime < launch.launchSec
      )
    );
    const perWallet = cfg.wallets.map(wallet => {
      const rows = transfers.filter(t=>t.wallet===wallet.address);
      return {
        wallet:wallet.address,
        transferCount:rows.length,
        totalIncomingSol:rows.reduce((s,x)=>s+x.sol,0),
        distinctFunders:[...new Set(rows.map(x=>x.funder))]
      };
    });
    const funderMap = new Map();
    for (const transfer of transfers) {
      if (!funderMap.has(transfer.funder)) funderMap.set(transfer.funder,[]);
      funderMap.get(transfer.funder).push(transfer);
    }
    const sharedFunders = [...funderMap.entries()]
      .filter(([,rows])=>new Set(rows.map(x=>x.wallet)).size>=2)
      .map(([funder,rows])=>({
        funder,
        targetWallets:[...new Set(rows.map(x=>x.wallet))],
        transferCount:rows.length,
        totalSol:rows.reduce((s,x)=>s+x.sol,0),
        transfers:rows
      }))
      .sort((a,b)=>b.targetWallets.length-a.targetWallets.length || b.totalSol-a.totalSol);
    windows.push({lookbackDays:days,perWallet,sharedFunders});
  }
  perLaunch.push({
    mint:launch.mint,
    launchTime:launch.launch_time,
    launchBlockTimeLowerBound:launch.launchSec,
    // Same-second ordering is unknown, so transfers in the launch's blockTime
    // second are excluded from the pre-launch attribution window.
    windows
  });
}

const summary = {
  dataset: cfg.dataset,
  window: {start:new Date(start*1000).toISOString(),endExclusive:new Date(end*1000).toISOString()},
  lookbackDays: lookbacks,
  query: {
    method:"getTransactionsForAddress",
    transactionDetails:"full",
    status:"succeeded",
    tokenAccounts:"none",
    maxPagesPerWallet,
    maxTransactionsPerWallet:maxPagesPerWallet*1000,
    purpose:"direct native-SOL funding transfers; associated token-account activity intentionally excluded"
  },
  completeness: results.map(r=>({
    wallet:r.wallet,transactionCount:r.transactionCount,pages:r.pages,
    truncated:r.truncated,
    completeForRequestedWindow:!r.truncated
  })),
  perLaunch
};
await fs.mkdir("wallet-history-output",{recursive:true});
await fs.writeFile("wallet-history-output/wallet-history-raw.json",JSON.stringify(results,null,2));
await fs.writeFile("wallet-history-output/wallet-history-summary.json",JSON.stringify(summary,null,2));
console.log(JSON.stringify(summary,null,2));
