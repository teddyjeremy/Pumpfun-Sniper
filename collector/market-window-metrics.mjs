/**
 * Causal market-window metrics from Pump.fun TradeEvent records.
 *
 * Chain-slot/transaction/instruction ordering is used whenever available.
 * Same-slot rows without enough ordering metadata are excluded from the
 * current event's aggregate and reported as partial coverage. Timestamp-only
 * ordering is strict (<), never <=, so same-second rows cannot leak forward.
 */
function compareEventOrder(a, b) {
  if (Number.isInteger(a.slot) && Number.isInteger(b.slot)) {
    if (a.slot !== b.slot) return a.slot < b.slot ? -1 : 1;
    if (Number.isInteger(a.transactionIndex) && Number.isInteger(b.transactionIndex)) {
      if (a.transactionIndex !== b.transactionIndex) {
        return a.transactionIndex < b.transactionIndex ? -1 : 1;
      }
      if (a.signature === b.signature
          && Number.isInteger(a.instructionIndex)
          && Number.isInteger(b.instructionIndex)) {
        if (a.instructionIndex !== b.instructionIndex) {
          return a.instructionIndex < b.instructionIndex ? -1 : 1;
        }
        if (Number.isInteger(a.innerInstructionIndex)
            && Number.isInteger(b.innerInstructionIndex)) {
          if (a.innerInstructionIndex !== b.innerInstructionIndex) {
            return a.innerInstructionIndex < b.innerInstructionIndex ? -1 : 1;
          }
        }
      }
      return null;
    }
    // Same slot without transaction ordering cannot be safely ordered.
    return null;
  }
  if (a.timestamp !== b.timestamp) return a.timestamp < b.timestamp ? -1 : 1;
  // Second-resolution timestamps cannot establish same-second order.
  return null;
}

export function createMarketWindowTracker() {
  const byMint = new Map();
  return function record({
    mint, timestampSeconds, solAmountLamports, signature, slot,
    transactionIndex = null, instructionIndex = null,
    innerInstructionIndex = null, isBuy
  }) {
    if (typeof mint !== "string" || !mint) return null;
    const ts = Number(timestampSeconds);
    let amount;
    try { amount = BigInt(solAmountLamports); } catch { return null; }
    if (!Number.isSafeInteger(ts) || ts < 0 || amount < 0n) return null;
    let state = byMint.get(mint);
    if (!state) {
      state = { events: [], sequence: 0 };
      byMint.set(mint, state);
    }
    const current = {
      timestamp: ts, amount,
      signature: signature ?? null,
      slot: Number.isInteger(slot) ? slot : null,
      transactionIndex: Number.isInteger(transactionIndex) ? transactionIndex : null,
      instructionIndex: Number.isInteger(instructionIndex) ? instructionIndex : null,
      innerInstructionIndex: Number.isInteger(innerInstructionIndex) ? innerInstructionIndex : null,
      sequence: state.sequence++
    };
    state.events.push(current);

    let sinceLaunch = 0n;
    let last30 = 0n;
    let eventCountLast30 = 0;
    let firstTimestamp = null;
    let ambiguousSameSlotEvents = 0;
    for (const event of state.events) {
      if (event.timestamp > ts) continue;
      if (event !== current) {
        const order = compareEventOrder(event, current);
        if (order !== -1) {
          if (order === null
              && Number.isInteger(event.slot)
              && Number.isInteger(current.slot)
              && event.slot === current.slot) {
            ambiguousSameSlotEvents += 1;
          }
          continue;
        }
      }
      sinceLaunch += event.amount;
      firstTimestamp = firstTimestamp === null
        ? event.timestamp : Math.min(firstTimestamp, event.timestamp);
      if (event.timestamp >= ts - 30) {
        last30 += event.amount;
        eventCountLast30 += 1;
      }
    }
    return {
      schema_version: "pumpfun-market-window-metrics-v2",
      mint, signature: signature ?? null,
      slot: current.slot,
      transaction_index: current.transactionIndex,
      instruction_index: current.instructionIndex,
      inner_instruction_index: current.innerInstructionIndex,
      as_of_chain_timestamp_seconds: ts,
      timestamp_basis: "pumpfun_trade_event_onchain_timestamp",
      timestamp_precision_seconds: 1,
      ordering_basis: "slot_transaction_index_instruction_order_with_strict_timestamp_fallback",
      ordering_coverage: ambiguousSameSlotEvents > 0 ? "partial" : "observed_ordered_only",
      stream_completeness: "unknown_live_stream_no_slot_watermark",
      ambiguous_same_slot_events_excluded: ambiguousSameSlotEvents,
      quote_asset: "native_SOL",
      volume_last_30s_lamports: last30.toString(),
      volume_last_30s_sol: Number(last30) / 1e9,
      volume_since_first_captured_trade_lamports: sinceLaunch.toString(),
      volume_since_first_captured_trade_sol: Number(sinceLaunch) / 1e9,
      first_captured_trade_timestamp_seconds: firstTimestamp,
      event_count_last_30s: eventCountLast30,
      trade_side: isBuy === true ? "buy" : isBuy === false ? "sell" : "unknown",
      evidence_class: "measured",
      limitations: [
        "Gross native SOL volume from observed Pump.fun TradeEvent records only.",
        "Same-slot rows without transaction/instruction ordering are excluded and marked partial.",
        "Same-second rows without chain order are not treated as prior.",
        "Live stream completeness is unknown until a slot-watermark or offline gap audit proves coverage.",
        "Since-launch total begins at the first causally ordered captured trade, not necessarily mint creation if stream coverage has gaps.",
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
export function createCurveReserveSnapshot({
  mint, signature, slot, timestampSeconds,
  transactionIndex = null, instructionIndex = null, innerInstructionIndex = null,
  virtualSolReserves, virtualTokenReserves, realSolReserves, realTokenReserves,
  tokenDecimals = 6, isBuy
}) {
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
    schema_version: "pumpfun-curve-reserve-snapshot-v2",
    mint, signature: signature ?? null, slot: Number(slot),
    transaction_index: Number.isInteger(transactionIndex) ? transactionIndex : null,
    instruction_index: Number.isInteger(instructionIndex) ? instructionIndex : null,
    inner_instruction_index: Number.isInteger(innerInstructionIndex) ? innerInstructionIndex : null,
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
