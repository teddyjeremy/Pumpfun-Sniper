#!/usr/bin/env node
import { createRequire } from "node:module";
import { Connection, PublicKey } from "@solana/web3.js";
import BN from "bn.js";
const require = createRequire(import.meta.url);
const {
  OnlinePumpSdk,
  getBuyTokenAmountFromSolAmount,
  getBuySolAmountFromTokenAmount,
  getSellSolAmountFromTokenAmount,
} = require("@pump-fun/pump-sdk");
import { makeQuoteObservation, WSOL_MINT } from "./quote-observation.mjs";

function args(argv) {
  const out = {};
  for (let i = 0; i < argv.length; i += 1) {
    if (!argv[i].startsWith("--")) throw new Error(`unexpected_argument:${argv[i]}`);
    const key = argv[i].slice(2);
    if (!argv[i + 1] || argv[i + 1].startsWith("--")) throw new Error(`missing_value:${key}`);
    out[key] = argv[++i];
  }
  return out;
}
function amount(value, name) {
  if (value === undefined) return null;
  if (!/^[1-9][0-9]*$/.test(value)) throw new Error(`invalid_positive_integer:${name}`);
  return new BN(value, 10);
}
function str(value) { return value === null ? null : value.toString(10); }

async function main() {
  const cli = args(process.argv.slice(2));
  const rpcUrl = process.env.SOLANA_RPC_URL;
  if (!rpcUrl) throw new Error("SOLANA_RPC_URL_required");
  if (!cli.mint) throw new Error("--mint_required");
  const buyInput = amount(cli["buy-lamports"], "buy-lamports");
  const sellInput = amount(cli["sell-token-units"], "sell-token-units");
  if (!buyInput && !sellInput) throw new Error("provide_buy_lamports_or_sell_token_units");

  const connection = new Connection(rpcUrl, { commitment: "confirmed" });
  const sdk = new OnlinePumpSdk(connection);
  const mint = new PublicKey(cli.mint);
  const user = PublicKey.default; // Read-only placeholder; no signer or transaction is created.
  const slotBefore = await connection.getSlot("confirmed");
  const mintInfo = await connection.getAccountInfo(mint, "confirmed");
  if (!mintInfo) throw new Error("mint_account_not_found");
  const tokenProgram = mintInfo.owner;
  const [global, feeConfig, state] = await Promise.all([
    sdk.fetchGlobal(),
    sdk.fetchFeeConfig(),
    sdk.fetchBuyState(mint, user, tokenProgram),
  ]);
  const slotAfter = await connection.getSlot("confirmed");
  const curve = state.bondingCurve;
  if (curve.quoteMint.toBase58() !== WSOL_MINT) throw new Error("unsupported_non_sol_quote_mint");
  if (curve.complete) throw new Error("curve_complete_migration_path_not_supported");
  if (curve.isCashbackCoin) throw new Error("cashback_coin_not_supported_by_this_harness");

  let buyTokenOut = null;
  let exactBuyCost = null;
  if (buyInput) {
    buyTokenOut = getBuyTokenAmountFromSolAmount({
      global, feeConfig, mintSupply: curve.tokenTotalSupply,
      bondingCurve: curve, amount: buyInput,
    });
    if (buyTokenOut.isZero()) throw new Error("sdk_buy_quote_returned_zero_tokens");
    exactBuyCost = getBuySolAmountFromTokenAmount({
      global, feeConfig, mintSupply: curve.tokenTotalSupply,
      bondingCurve: curve, amount: buyTokenOut,
    });
  }
  let sellLamportsOut = null;
  if (sellInput) {
    sellLamportsOut = getSellSolAmountFromTokenAmount({
      global, feeConfig, mintSupply: curve.tokenTotalSupply,
      bondingCurve: curve, amount: sellInput,
    });
  }
  const observation = makeQuoteObservation({
    mint: mint.toBase58(), quoteMint: curve.quoteMint.toBase58(),
    tokenProgram: tokenProgram.toBase58(), curveComplete: curve.complete,
    mayhemMode: curve.isMayhemMode, cashbackCoin: curve.isCashbackCoin,
    slotBefore, slotAfter, buyLamports: str(buyInput),
    buyTokenOut: str(buyTokenOut), exactBuyCostLamports: str(exactBuyCost),
    sellTokenIn: str(sellInput), sellLamportsOut: str(sellLamportsOut),
  });
  process.stdout.write(JSON.stringify(observation, null, 2) + "\n");
}
main().catch((error) => {
  process.stderr.write(JSON.stringify({
    status: "unknown", reason: error?.message ?? String(error),
    execution_cost_evidence_complete: false, strategy_authorization: false,
  }) + "\n");
  process.exitCode = 1;
});
