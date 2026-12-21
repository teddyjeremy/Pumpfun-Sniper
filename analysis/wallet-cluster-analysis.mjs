import fs from "node:fs";
import path from "node:path";
import readline from "node:readline";

const dir = process.argv[2];
if (!dir) throw new Error("Usage: node analysis/wallet-cluster-analysis.mjs <session-directory>");
const profilePath = path.join(dir, "price_movement_profile.json");
const windowsPath = path.join(dir, "coin_windows_10s.jsonl");
if (!fs.existsSync(profilePath) || !fs.existsSync(windowsPath)) {
  throw new Error("Missing price_movement_profile.json or coin_windows_10s.jsonl");
}

const profile = JSON.parse(fs.readFileSync(profilePath, "utf8"));
const normalProfile = new Map((profile.per_launch ?? [])
  .filter(x => Array.isArray(x.trades) && x.trades.length && x.trades[0].mayhem_mode === false)
  .map(x => [x.mint, x]));
const quantile = (values, q) => {
  const xs = values.filter(Number.isFinite).sort((a,b)=>a-b);
  if (!xs.length) return null;
  const p = (xs.length - 1) * q, lo = Math.floor(p), hi = Math.ceil(p);
  return xs[lo] + (xs[hi] - xs[lo]) * (p - lo);
};
const stats = values => {
  const xs = values.filter(Number.isFinite);
  return {
    n: xs.length,
    mean: xs.length ? xs.reduce((a,b)=>a+b,0)/xs.length : null,
    median: quantile(xs,.5),
    positive_pct: xs.length ? 100*xs.filter(x=>x>0).length/xs.length : null,
    negative_pct: xs.length ? 100*xs.filter(x=>x<0).length/xs.length : null
  };
};
const firstTradeByWallet = new Map();
const creatorByMint = new Map();
const launches = new Map();
const creatorActivity = [];
const rl = readline.createInterface({ input: fs.createReadStream(windowsPath, "utf8"), crlfDelay: Infinity });
for await (const line of rl) {
  if (!line.trim()) continue;
  const w = JSON.parse(line);
  if (!normalProfile.has(w.mint)) continue;
  const mint = w.mint;
  const trades = [];
  let creator = w.creator ?? null;
  for (const event of (w.events ?? [])) {
    const elapsed = Number(event.elapsed_ms);
    for (const ix of (event.trade_instructions ?? [])) {
      if (ix.instructionName !== "TradeEvent") continue;
      const args = ix.decoded?.args ?? {};
      if (args.mint !== mint) continue;
      creator ??= args.creator ?? null;
      if (!args.user || !args.creator) continue;
      trades.push({
        elapsed_ms: Number.isFinite(elapsed) ? elapsed : null,
        user: args.user,
        creator: args.creator,
        is_buy: args.is_buy === true,
        sol_amount: Number(args.sol_amount ?? 0) / 1e9,
        signature: event.signature ?? null,
        slot: event.slot ?? null,
        is_create_tx: (event.classification ?? []).includes("create")
      });
    }
  }
  if (!creator) continue;
  creatorByMint.set(mint, creator);
  const early = trades.filter(t => !t.is_create_tx && t.elapsed_ms !== null && t.elapsed_ms >= 0 && t.elapsed_ms <= 500);
  const externalBuys = early.filter(t => t.is_buy && t.user !== creator);
  const buyerFirstTimes = new Map();
  for (const t of externalBuys) {
    buyerFirstTimes.set(t.user, Math.min(buyerFirstTimes.get(t.user) ?? Infinity, t.elapsed_ms));
  }
  const buyers = [...buyerFirstTimes.keys()];
  for (const buyer of buyers) {
    if (!firstTradeByWallet.has(buyer)) firstTradeByWallet.set(buyer, new Set());
    firstTradeByWallet.get(buyer).add(mint);
  }
  const creatorBuys = early.filter(t => t.user === creator && t.is_buy).reduce((s,t)=>s+t.sol_amount,0);
  const creatorSells = early.filter(t => t.user === creator && !t.is_buy).reduce((s,t)=>s+t.sol_amount,0);
  creatorActivity.push({ mint, creator, creator_buys_sol: creatorBuys, creator_sells_sol: creatorSells });
  launches.set(mint, { mint, creator, buyers, buyerFirstTimes, creatorBuys, creatorSells });
}

const creatorLaunches = new Map();
for (const [mint, creator] of creatorByMint) {
  if (!creatorLaunches.has(creator)) creatorLaunches.set(creator, new Set());
  creatorLaunches.get(creator).add(mint);
}
const crossover = [];
for (const [wallet, mints] of firstTradeByWallet) {
  if (creatorLaunches.has(wallet)) {
    crossover.push({ wallet, early_buyer_launches: mints.size, creator_launches: creatorLaunches.get(wallet).size });
  }
}
crossover.sort((a,b)=>b.early_buyer_launches-a.early_buyer_launches);

const walletPairs = new Map();
for (const launch of launches.values()) {
  const buyers = [...launch.buyers].sort();
  for (let i=0;i<buyers.length;i++) for (let j=i+1;j<buyers.length;j++) {
    const key = `${buyers[i]}|${buyers[j]}`;
    if (!walletPairs.has(key)) walletPairs.set(key, { wallet_a: buyers[i], wallet_b: buyers[j], mints: [] });
    walletPairs.get(key).mints.push(launch.mint);
  }
}

const pairResults = [];
for (const pair of walletPairs.values()) {
  if (pair.mints.length < 3) continue;
  const returns = [], mfes = [], maes = [], signalTimes = [];
  for (const mint of pair.mints) {
    const launch = launches.get(mint), price = normalProfile.get(mint);
    if (!launch || !price) continue;
    const signalMs = Math.max(launch.buyerFirstTimes.get(pair.wallet_a), launch.buyerFirstTimes.get(pair.wallet_b));
    signalTimes.push(signalMs);
    // Strictly later receipt time avoids treating same-millisecond events as post-signal fills.
    const after = (price.trades ?? []).filter(t => Number(t.elapsed_ms) > signalMs && Number(t.elapsed_ms) <= 10000 && Number(t.spot_price_sol) > 0);
    if (after.length < 2) continue;
    const entry = after[0].spot_price_sol;
    const last = after.at(-1).spot_price_sol;
    returns.push((last / entry - 1) * 100);
    mfes.push((Math.max(...after.map(t=>t.spot_price_sol)) / entry - 1) * 100);
    maes.push((Math.min(...after.map(t=>t.spot_price_sol)) / entry - 1) * 100);
  }
  pairResults.push({
    wallet_a: pair.wallet_a, wallet_b: pair.wallet_b,
    launches_together: pair.mints.length,
    usable_post_signal_paths: returns.length,
    signal_elapsed_ms_median: quantile(signalTimes,.5),
    post_signal_to_10s_last_spot_return_pct: stats(returns),
    post_signal_mfe_pct: stats(mfes),
    post_signal_mae_pct: stats(maes),
    mints: pair.mints
  });
}
pairResults.sort((a,b)=>b.launches_together-a.launches_together ||
  (b.post_signal_to_10s_last_spot_return_pct.median ?? -Infinity) -
  (a.post_signal_to_10s_last_spot_return_pct.median ?? -Infinity));

// Build repeated-wallet groups from pair edges observed together in at least three launches.
const adjacency = new Map();
for (const pair of pairResults) {
  if (!adjacency.has(pair.wallet_a)) adjacency.set(pair.wallet_a, new Set());
  if (!adjacency.has(pair.wallet_b)) adjacency.set(pair.wallet_b, new Set());
  adjacency.get(pair.wallet_a).add(pair.wallet_b);
  adjacency.get(pair.wallet_b).add(pair.wallet_a);
}
const cliques = [];
function bronKerbosch(r, p, x) {
  if (p.size === 0 && x.size === 0) {
    if (r.size >= 3) cliques.push([...r].sort());
    return;
  }
  const pivot = [...p, ...x][0];
  const pivotNeighbors = pivot ? adjacency.get(pivot) ?? new Set() : new Set();
  for (const wallet of [...p].filter(v => !pivotNeighbors.has(v))) {
    const neighbors = adjacency.get(wallet) ?? new Set();
    bronKerbosch(new Set([...r, wallet]), new Set([...p].filter(v=>neighbors.has(v))), new Set([...x].filter(v=>neighbors.has(v))));
    p.delete(wallet);
    x.add(wallet);
  }
}
bronKerbosch(new Set(), new Set(adjacency.keys()), new Set());
const repeatedClusters = [];
for (const members of cliques) {
  const quorum = Math.max(2, Math.ceil(members.length / 2));
  const perLaunch = [];
  for (const launch of launches.values()) {
    const memberTimes = members.map(wallet => launch.buyerFirstTimes.get(wallet)).filter(Number.isFinite).sort((a,b)=>a-b);
    if (memberTimes.length < quorum) continue;
    const signalMs = memberTimes[quorum - 1];
    const price = normalProfile.get(launch.mint);
    const after = (price?.trades ?? []).filter(t => Number(t.elapsed_ms) > signalMs && Number(t.elapsed_ms) <= 10000 && Number(t.spot_price_sol) > 0);
    if (after.length < 2) continue;
    const entry = after[0].spot_price_sol, last = after.at(-1).spot_price_sol;
    perLaunch.push({
      mint: launch.mint,
      members_seen: memberTimes.length,
      quorum,
      signal_elapsed_ms: signalMs,
      post_signal_to_10s_last_spot_return_pct: (last / entry - 1) * 100,
      post_signal_mfe_pct: (Math.max(...after.map(t=>t.spot_price_sol)) / entry - 1) * 100,
      post_signal_mae_pct: (Math.min(...after.map(t=>t.spot_price_sol)) / entry - 1) * 100
    });
  }
  repeatedClusters.push({
    members,
    member_count: members.length,
    quorum,
    launches_with_quorum_and_price_path: perLaunch.length,
    post_signal_to_10s_last_spot_return_pct: stats(perLaunch.map(x=>x.post_signal_to_10s_last_spot_return_pct)),
    post_signal_mfe_pct: stats(perLaunch.map(x=>x.post_signal_mfe_pct)),
    post_signal_mae_pct: stats(perLaunch.map(x=>x.post_signal_mae_pct)),
    launches: perLaunch
  });
}
repeatedClusters.sort((a,b)=>b.launches_with_quorum_and_price_path-a.launches_with_quorum_and_price_path || b.member_count-a.member_count);

const cohortRows = [...launches.values()].map(launch => {
  const price = normalProfile.get(launch.mint);
  const knownCreatorBuyers = launch.buyers.filter(wallet => creatorLaunches.has(wallet));
  return { ...launch, knownCreatorBuyerCount: knownCreatorBuyers.length, profile: price };
});
const summarizeCohort = rows => ({
  launches: rows.length,
  first_to_last_spot_change_pct: stats(rows.map(x=>x.profile.first_to_last_spot_change_pct)),
  high_vs_first_trade_pct: stats(rows.map(x=>x.profile.high_vs_first_trade_pct)),
  low_vs_first_trade_pct: stats(rows.map(x=>x.profile.low_vs_first_trade_pct))
});
const cohorts = {
  all_normal_launches: summarizeCohort(cohortRows),
  at_least_one_creator_linked_early_buyer: summarizeCohort(cohortRows.filter(x=>x.knownCreatorBuyerCount>=1)),
  creator_buys_after_create_in_first_500ms: summarizeCohort(cohortRows.filter(x=>x.creatorBuys>0)),
  creator_sells_after_create_in_first_500ms: summarizeCohort(cohortRows.filter(x=>x.creatorSells>0))
};
const report = {
  generated_at: new Date().toISOString(),
  cohort: "normal-mode launches only; Mayhem excluded; launches with reconstructed TradeEvents",
  timing_basis: "local confirmed-notification receipt time, not exact chain execution time",
  horizon_ms: 10000,
  cluster_detection_window_ms: 500,
  pair_minimum_launches_together: 3,
  normal_mode_launches_with_trade_profiles: normalProfile.size,
  normal_mode_launches_with_wallet_windows: launches.size,
  unique_early_external_buyer_wallets: firstTradeByWallet.size,
  wallets_appearing_in_at_least_two_launches: [...firstTradeByWallet.values()].filter(x=>x.size>=2).length,
  creator_buyer_wallet_crossovers: crossover,
  creator_buyer_wallet_crossover_count: crossover.length,
  creator_buy_activity_after_create_first_500ms: {
    launches_with_creator_buy: creatorActivity.filter(x=>x.creator_buys_sol>0).length,
    launches_with_creator_sell: creatorActivity.filter(x=>x.creator_sells_sol>0).length,
    total_creator_buy_sol: creatorActivity.reduce((s,x)=>s+x.creator_buys_sol,0),
    total_creator_sell_sol: creatorActivity.reduce((s,x)=>s+x.creator_sells_sol,0)
  },
  cohorts,
  repeated_wallet_pairs: pairResults,
  repeated_wallet_clusters: repeatedClusters,
  limitations: [
    "A repeated pair is a co-occurrence pattern, not proof of common ownership or control.",
    "Funding ancestry is not established by the current 10-second parsed transaction windows; incoming transfers before launch are generally absent.",
    "Pair returns use the first observed spot price strictly after the later wallet's first buy receipt time, then the last observed spot price within 10 seconds. This is not a transaction fill or realized return.",
    "Receipt timestamps are not chain execution timestamps; same-slot ordering and sub-second sequencing are provisional.",
    "Multiple pairs can share the same launch, so pair observations are not independent samples.",
    "No priority fees, transaction latency, failed sell execution, token taxes, or actual $1 swap impact are modeled."
  ]
};
fs.writeFileSync(path.join(dir, "wallet_cluster_analysis.json"), JSON.stringify(report, null, 2));
console.log(JSON.stringify({
  output: path.join(dir, "wallet_cluster_analysis.json"),
  normal_mode_launches: report.normal_mode_launches_with_trade_profiles,
  launches_with_wallet_windows: report.normal_mode_launches_with_wallet_windows,
  unique_early_buyers: report.unique_early_external_buyer_wallets,
  repeated_pairs_ge_3: pairResults.length,
  repeated_cliques_ge_3_wallets: repeatedClusters.length,
  creator_buyer_crossovers: crossover.length,
  creator_buys_after_create: report.creator_buy_activity_after_create_first_500ms.launches_with_creator_buy
}, null, 2));
