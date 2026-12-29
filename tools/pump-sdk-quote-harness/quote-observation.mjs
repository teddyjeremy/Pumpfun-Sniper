export const OBSERVATION_SCHEMA = "pumpfun-sdk-live-quote-observation-v1";
export const SDK_VERSION = "4.3.2";
export const WSOL_MINT = "So11111111111111111111111111111111111111112";

export function makeQuoteObservation({
  mint, quoteMint, tokenProgram, curveComplete, mayhemMode, cashbackCoin,
  slotBefore, slotAfter, buyLamports, buyTokenOut, exactBuyCostLamports,
  sellTokenIn, sellLamportsOut, sdkVersion = SDK_VERSION,
}) {
  const uint = (v) => Number.isSafeInteger(v) && v >= 0;
  const decimal = (v) => typeof v === "string" && /^(0|[1-9][0-9]*)$/.test(v);
  if ([mint, quoteMint, tokenProgram].some((v) => typeof v !== "string" || !v.trim())) {
    throw new Error("mint_quote_mint_and_token_program_required");
  }
  if (!uint(slotBefore) || !uint(slotAfter) || slotAfter < slotBefore) {
    throw new Error("invalid_slot_observation_bounds");
  }
  for (const [name, value] of Object.entries({
    buyLamports, buyTokenOut, exactBuyCostLamports, sellTokenIn, sellLamportsOut,
  })) {
    if (value !== null && value !== undefined && !decimal(value)) {
      throw new Error(`invalid_decimal_amount:${name}`);
    }
  }
  return {
    schema_version: OBSERVATION_SCHEMA,
    provider: "@pump-fun/pump-sdk",
    provider_version: sdkVersion,
    quote_source: "official_sdk_quote_math",
    mint, quote_mint: quoteMint, token_program: tokenProgram,
    venue: "pump_bonding_curve",
    curve_complete: Boolean(curveComplete),
    mayhem_mode: Boolean(mayhemMode),
    cashback_coin: Boolean(cashbackCoin),
    rpc_commitment: "confirmed",
    observation_slot_before: slotBefore,
    observation_slot_after: slotAfter,
    context_consistency: "non_atomic_separate_rpc_reads",
    buy: buyLamports == null ? null : {
      quote_input_lamports: buyLamports,
      expected_token_output_raw: buyTokenOut,
      exact_quote_cost_for_expected_output_lamports: exactBuyCostLamports,
    },
    sell: sellTokenIn == null ? null : {
      token_input_raw: sellTokenIn,
      expected_quote_output_lamports: sellLamportsOut,
      scenario: "independent_current_state_sell_quote_not_post_buy_round_trip",
    },
    execution_cost_evidence_complete: false,
    strategy_authorization: false,
    limitations: [
      "separate RPC reads are not an atomic bank snapshot",
      "quote is not a transaction simulation or fill",
      "buy and sell observations are not a same-position round trip",
      "network and priority fees, ATA/rent, inclusion and realized slippage are excluded",
      "quote state may change before transaction execution",
      "non-SOL quote mints and completed curves are unsupported by this harness",
    ],
  };
}
