import fs from "node:fs/promises";

const API_KEY = process.env.HELIUS_API_KEY;
if (!API_KEY) throw new Error("Missing HELIUS_API_KEY");
const cfg = JSON.parse(await fs.readFile("research/coordinated-wallet-candidates.json", "utf8"));
const end = Math.floor(Date.parse(cfg.window_end_exclusive) / 1000);
const minDays = Math.max(...cfg.lookback_days);
const start = end - minDays * 86400;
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
      tokenAccounts: "balanceChanged"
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
    if (ix.program === "system" && ix.parsed?.type === "transfer") {
      const info = ix.parsed.info || {};
      if (info.source && info.destination && info.lamports != null) {
        out.push({from:info.source,to:info.destination,lamports:Number(info.lamports),source:"parsed-system-transfer"});
      }
    }
  }
  return out;
}
function feePayer(tx) {
  const keys = tx.transaction?.message?.accountKeys || [];
  return pubkey(keys[0]) || null;
}
function summarizeTx(tx, target) {
  const transfers = nativeTransfers(tx);
  const inbound = transfers.filter(x => x.to === target);
  const accountKeys = (tx.transaction?.message?.accountKeys || []).map(pubkey).filter(Boolean);
  return {
    signature: tx.transaction?.signatures?.[0] || tx.signature || null,
    blockTime: tx.blockTime ?? null,
    slot: tx.slot ?? null,
    transactionIndex: tx.transactionIndex ?? null,
    feePayer: feePayer(tx),
    feeLamports: tx.meta?.fee ?? null,
    inboundSolTransfers: inbound.map(x => ({from:x.from,sol:x.lamports/1e9,lamports:x.lamports})),
    accountKeysCount: accountKeys.length,
    signers: (tx.transaction?.message?.accountKeys || []).filter(x => typeof x === "object" && x.signer).map(pubkey)
  };
}

const results = [];
for (const wallet of cfg.wallets) {
  let token = null, pages = 0, transactions = [];
  do {
    const page = await rpc(wallet.address, token);
    const rows = page?.data || [];
    transactions.push(...rows);
    token = page?.paginationToken || null;
    pages++;
    if (pages >= 100) throw new Error("Pagination safety stop reached");
    if (token) await sleep(150);
  } while (token);
  const parsed = transactions.map(tx => summarizeTx(tx, wallet.address));
  const incoming = parsed.flatMap(tx => tx.inboundSolTransfers.map(t => ({
    wallet: wallet.address, funder: t.from, sol: t.sol,
    blockTime: tx.blockTime, slot: tx.slot, signature: tx.signature,
    feePayer: tx.feePayer
  })));
  results.push({
    wallet: wallet.address, role: wallet.role, pages,
    transactionCount: transactions.length,
    firstObservedBlockTime: parsed.reduce((m,x)=>x.blockTime==null?m:Math.min(m,x.blockTime),Infinity),
    lastObservedBlockTime: parsed.reduce((m,x)=>x.blockTime==null?m:Math.max(m,x.blockTime),-Infinity),
    incomingSolTransfers: incoming,
    transactions: parsed
  });
  console.log(`Fetched ${transactions.length} transactions for ${wallet.address} (${pages} pages)`);
}
const funders = new Map();
for (const result of results) for (const transfer of result.incomingSolTransfers) {
  const key = transfer.funder;
  if (!funders.has(key)) funders.set(key, []);
  funders.get(key).push(transfer);
}
const sharedFunders = [...funders.entries()]
  .filter(([,items]) => new Set(items.map(x=>x.wallet)).size >= 2)
  .map(([funder,items]) => ({funder, wallets:[...new Set(items.map(x=>x.wallet))], transfers:items}))
  .sort((a,b)=>b.wallets.length-a.wallets.length);
const summary = {
  dataset: cfg.dataset,
  window: {start:new Date(start*1000).toISOString(),endExclusive:cfg.window_end_exclusive},
  lookbackDays: cfg.lookback_days,
  method: "Helius getTransactionsForAddress full history; parsed System Program transfers; transactionIndex retained where returned",
  wallets: results.map(r=>({
    wallet:r.wallet,transactionCount:r.transactionCount,pages:r.pages,
    incomingTransferCount:r.incomingSolTransfers.length,
    distinctFunders:[...new Set(r.incomingSolTransfers.map(x=>x.funder))].length
  })),
  sharedFunders
};
await fs.mkdir("wallet-history-output",{recursive:true});
await fs.writeFile("wallet-history-output/wallet-history-raw.json",JSON.stringify(results,null,2));
await fs.writeFile("wallet-history-output/wallet-history-summary.json",JSON.stringify(summary,null,2));
console.log(JSON.stringify(summary,null,2));
