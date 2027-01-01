import { createHash } from "node:crypto";

export const OBSERVATION_SCHEMA = "pumpfun-sdk-live-quote-observation-v1";
export const SDK_VERSION = "4.3.2";
export const WSOL_MINT = "So11111111111111111111111111111111111111112";
export const NATIVE_SOL_MINT = "11111111111111111111111111111111";
export const SOL_QUOTE_MINTS = Object.freeze([NATIVE_SOL_MINT, WSOL_MINT]);
export const isSupportedSolQuoteMint = (mint) => SOL_QUOTE_MINTS.includes(mint);

export function makeQuoteObservation({
  mint, quoteMint, tokenProgram, curveComplete, mayhemMode, cashbackCoin,
  slotBefore, slotAfter, accountHashes, buyLamports, buyTokenOut,
  exactBuyCostLamports, sellTokenIn, sellLamportsOut, accountState,
  snapshotBlockhash = null, snapshotBlockhashStatus = "unavailable", observedAt = null, sdkVersion = SDK_VERSION,
}) {
  const uint = (v) => Number.isSafeInteger(v) && v >= 0;
  const decimal = (v) => typeof v === "string" && /^(0|[1-9][0-9]*)$/.test(v);
  const hash = (v) => typeof v === "string" && /^[0-9a-f]{64}$/.test(v);
  const hashBytes = (v) => createHash("sha256").update(v).digest("hex");
  if ([mint, quoteMint, tokenProgram].some((v) => typeof v !== "string" || !v.trim())) {
    throw new Error("mint_quote_mint_and_token_program_required");
  }
  if (!uint(slotBefore) || !uint(slotAfter) || slotBefore !== slotAfter) {
    throw new Error("quote_accounts_not_from_one_bank_context");
  }
  if (!accountHashes || !hash(accountHashes.mint) || !hash(accountHashes.bonding_curve)
      || !hash(accountHashes.global)
      || (accountHashes.fee_config !== null && !hash(accountHashes.fee_config))) {
    throw new Error("invalid_account_state_hashes");
  }
  if (!accountState || typeof accountState !== "object") {
    throw new Error("raw_account_state_required");
  }
  for (const name of ["mint", "bonding_curve", "global"]) {
    const account = accountState[name];
    if (!account || typeof account.owner !== "string" || !account.owner.trim()
        || typeof account.data_base64 !== "string" || !account.data_base64
        || !hash(account.sha256) || account.sha256 !== accountHashes[name]) {
      throw new Error("invalid_raw_account_state:" + name);
    }
    const bytes = Buffer.from(account.data_base64, "base64");
    if (bytes.length === 0 || hashBytes(bytes) !== account.sha256) {
      throw new Error("raw_account_state_hash_mismatch:" + name);
    }
  }
  if (accountState.fee_config === null) {
    if (accountHashes.fee_config !== null) throw new Error("fee_config_state_hash_mismatch");
  } else {
    const account = accountState.fee_config;
    if (!account || typeof account.owner !== "string" || !account.owner.trim()
        || typeof account.data_base64 !== "string" || !account.data_base64
        || !hash(account.sha256) || account.sha256 !== accountHashes.fee_config) {
      throw new Error("invalid_raw_account_state:fee_config");
    }
    const bytes = Buffer.from(account.data_base64, "base64");
    if (bytes.length === 0 || hashBytes(bytes) !== account.sha256) {
      throw new Error("raw_account_state_hash_mismatch:fee_config");
    }
  }
  if (snapshotBlockhash !== null && (typeof snapshotBlockhash !== "string" || !snapshotBlockhash.trim())) {
    throw new Error("invalid_snapshot_blockhash");
  }
  if (typeof snapshotBlockhashStatus !== "string" || !snapshotBlockhashStatus.trim()) {
    throw new Error("snapshot_blockhash_status_required");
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
    observed_at: observedAt,
    snapshot_slot: slotBefore,
    snapshot_blockhash: snapshotBlockhash,
    snapshot_blockhash_status: snapshotBlockhashStatus,
    account_state: accountState,
    context_consistency: "single_bank_context_getMultipleAccountsInfoAndContext",
    account_sha256: accountHashes,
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
      "quote is not a transaction simulation or fill",
      "buy and sell observations are not a same-position round trip",
      "network and priority fees, ATA/rent, inclusion and realized slippage are excluded",
      "quote state may change before transaction execution",
      "same-creation-slot Block0 tax is rejected because signer/execution context is unresolved",
      "non-SOL quote mints and completed curves are unsupported by this harness; native SOL system-program and wrapped-SOL quote mints are accepted",
    ],
  };
}
