/**
 * Exact-window gross SOL volume from Pump.fun TradeEvent records.
 * Uses the on-chain TradeEvent timestamp and raw lamport amount. It does not
 * infer USD volume, market cap, or executable liquidity.
 */
export function createMarketWindowTracker() {
  const byMint = new Map();
  return function record({ mint, timestampSeconds, solAmountLamports, signature, slot, isBuy }) {
    if (typeof mint !== "string" || !mint) return null;
    const ts = Number(timestampSeconds);
    let amount;
    try { amount = BigInt(solAmountLamports); } catch { return null; }
    if (!Number.isSafeInteger(ts) || ts < 0 || amount < 0n) return null;
    let state = byMint.get(mint);
    if (!state) {
      state = { events: [], sinceLaunch: 0n, firstTimestamp: ts, maxTimestamp: ts };
      byMint.set(mint, state);
    }
    state.events.push({ timestamp: ts, amount });
    state.events.sort((a, b) => a.timestamp - b.timestamp);
    state.sinceLaunch += amount;
    state.firstTimestamp = Math.min(state.firstTimestamp, ts);
    state.maxTimestamp = Math.max(state.maxTimestamp, ts);
    const cutoff = state.maxTimestamp - 30;
    state.events = state.events.filter(item => item.timestamp >= cutoff);
    const last30 = state.events.reduce((sum, item) => sum + (item.timestamp >= ts - 30 && item.timestamp <= ts ? item.amount : 0n), 0n);
    return {
      schema_version: "pumpfun-market-window-metrics-v1",
      mint, signature: signature ?? null, slot: Number.isInteger(slot) ? slot : null,
      as_of_chain_timestamp_seconds: ts,
      timestamp_basis: "pumpfun_trade_event_onchain_timestamp",
      timestamp_precision_seconds: 1,
      quote_asset: "native_SOL",
      volume_last_30s_lamports: last30.toString(),
      volume_last_30s_sol: Number(last30) / 1e9,
      volume_since_first_captured_trade_lamports: state.sinceLaunch.toString(),
      volume_since_first_captured_trade_sol: Number(state.sinceLaunch) / 1e9,
      first_captured_trade_timestamp_seconds: state.firstTimestamp,
      event_count_last_30s: state.events.length,
      trade_side: isBuy === true ? "buy" : isBuy === false ? "sell" : "unknown",
      evidence_class: "measured",
      limitations: [
        "Gross native SOL trade volume from observed Pump.fun TradeEvent records only.",
        "Since-launch total begins at the first captured trade, not necessarily the mint creation if stream coverage has gaps.",
        "USD conversion, market cap, migrated-pool volume and executable liquidity are not supplied."
      ]
    };
  };
}

/**
 * Point-in-time Pump.fun curve reserve snapshot from the on-chain TradeEvent.
 * These are post-instruction virtual reserves, not executable quotes or USD
 * market cap. Token raw units are retained; decimals are explicitly recorded.
 */
export function createCurveReserveSnapshot({ mint, signature, slot, timestampSeconds,
  virtualSolReserves, virtualTokenReserves, realSolReserves, realTokenReserves,
  tokenDecimals = 6, isBuy }) {
  if (typeof mint !== "string" || !mint || !Number.isSafeInteger(Number(slot)) || Number(slot) < 0) return null;
  let vSol, vToken, rSol = null, rToken = null;
  try {
    vSol = BigInt(virtualSolReserves);
    vToken = BigInt(virtualTokenReserves);
    if (realSolReserves !== null && realSolReserves !== undefined) rSol = BigInt(realSolReserves);
    if (realTokenReserves !== null && realTokenReserves !== undefined) rToken = BigInt(realTokenReserves);
  } catch { return null; }
  if (vSol <= 0n || vToken <= 0n || !Number.isInteger(tokenDecimals) || tokenDecimals < 0 || tokenDecimals > 18) return null;
  const priceSolPerToken = (Number(vSol) / 1e9) / (Number(vToken) / (10 ** tokenDecimals));
  if (!Number.isFinite(priceSolPerToken) || priceSolPerToken <= 0) return null;
  return {
    schema_version: "pumpfun-curve-reserve-snapshot-v1",
    mint, signature: signature ?? null, slot: Number(slot),
    as_of_chain_timestamp_seconds: Number.isSafeInteger(Number(timestampSeconds)) ? Number(timestampSeconds) : null,
    timestamp_basis: "on_chain_trade_event_timestamp",
    state_basis: "post_instruction_virtual_reserves_from_trade_event",
    quote_asset: "native_SOL", token_decimals: tokenDecimals,
    virtual_sol_reserves_lamports: vSol.toString(),
    virtual_token_reserves_raw: vToken.toString(),
    real_sol_reserves_lamports: rSol?.toString() ?? null,
    real_token_reserves_raw: rToken?.toString() ?? null,
    curve_implied_spot_price_sol_per_token: priceSolPerToken,
    trade_side: isBuy === true ? "buy" : isBuy === false ? "sell" : "unknown",
    evidence_class: "measured",
    limitations: [
      "Post-instruction virtual-curve reserve state, not an executable quote or fill.",
      "Does not represent migrated PumpSwap pool pricing or liquidity.",
      "Does not calculate market capitalization or USD value; contemporaneous token supply and SOL/USD evidence are required."
    ]
  };
}
