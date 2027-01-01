#!/usr/bin/env node
import { createRequire } from "node:module";
import { createHash } from "node:crypto";
import { Connection, PublicKey } from "@solana/web3.js";
import BN from "bn.js";
const require = createRequire(import.meta.url);
const {
  PUMP_SDK, PUMP_PROGRAM_ID, PUMP_FEE_PROGRAM_ID, bondingCurvePda,
  GLOBAL_PDA, PUMP_FEE_CONFIG_PDA,
  getBuyTokenAmountFromSolAmount, getBuySolAmountFromTokenAmount,
  getSellSolAmountFromTokenAmount,
} = require("@pump-fun/pump-sdk");
import { makeQuoteObservation, isSupportedSolQuoteMint } from "./quote-observation.mjs";
import { assertQuoteAccountOwners } from "./account-owners.mjs";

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
function hash(data) { return createHash("sha256").update(data).digest("hex"); }

async function main() {
  const cli = args(process.argv.slice(2));
  const rpcUrl = process.env.SOLANA_RPC_URL;
  if (!rpcUrl) throw new Error("SOLANA_RPC_URL_required");
  if (!cli.mint) throw new Error("--mint_required");
  const buyInput = amount(cli["buy-lamports"], "buy-lamports");
  const sellInput = amount(cli["sell-token-units"], "sell-token-units");
  if (!buyInput && !sellInput) throw new Error("provide_buy_lamports_or_sell_token_units");

  const connection = new Connection(rpcUrl, { commitment: "confirmed" });
  const mint = new PublicKey(cli.mint);
  const curveAddress = bondingCurvePda(mint);
  const context = await connection.getMultipleAccountsInfoAndContext(
    [mint, curveAddress, GLOBAL_PDA, PUMP_FEE_CONFIG_PDA],
    { commitment: "confirmed" },
  );
  const [mintInfo, curveInfo, globalInfo, feeConfigInfo] = context.value;
  if (!mintInfo || !curveInfo || !globalInfo) {
    throw new Error("required_context_account_missing");
  }

  assertQuoteAccountOwners({
    mintOwner: mintInfo.owner.toBase58(),
    curveOwner: curveInfo.owner.toBase58(),
    globalOwner: globalInfo.owner.toBase58(),
    feeConfigOwner: feeConfigInfo?.owner.toBase58() ?? null,
    pumpProgramId: PUMP_PROGRAM_ID.toBase58(),
    pumpFeeProgramId: PUMP_FEE_PROGRAM_ID.toBase58(),
  });

  const tokenProgram = mintInfo.owner;
  const curve = PUMP_SDK.decodeBondingCurve(curveInfo);
  const global = PUMP_SDK.decodeGlobal(globalInfo);
  const feeConfig = feeConfigInfo ? PUMP_SDK.decodeFeeConfig(feeConfigInfo) : null;

  if (!isSupportedSolQuoteMint(curve.quoteMint.toBase58())) throw new Error("unsupported_non_sol_quote_mint");
  if (curve.complete) throw new Error("curve_complete_migration_path_not_supported");
  if (curve.isCashbackCoin) throw new Error("cashback_coin_not_supported_by_this_harness");
  if (!curve.createdAtSlot || !BN.isBN(curve.createdAtSlot)) {
    throw new Error("curve_creation_slot_unavailable_block0_tax_cannot_be_ruled_out");
  }
  if (curve.createdAtSlot.eq(new BN(context.context.slot))) {
    throw new Error("same_creation_slot_block0_tax_and_signer_context_unresolved");
  }
  if (curve.createdAtSlot.gt(new BN(context.context.slot))) {
    throw new Error("curve_creation_slot_after_snapshot_invalid");
  }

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
  const effectiveSellInput = sellInput ?? (buyTokenOut ? buyTokenOut : null);
  let sellLamportsOut = null;
  if (effectiveSellInput) {
    sellLamportsOut = getSellSolAmountFromTokenAmount({
      global, feeConfig, mintSupply: curve.tokenTotalSupply,
      bondingCurve: curve, amount: effectiveSellInput,
    });
  }
  let snapshotBlockhash = null;
  let snapshotBlockhashStatus = "unavailable";
  try {
    const block = await connection.getBlock(context.context.slot, {
      commitment: "confirmed", transactionDetails: "none", rewards: false,
      maxSupportedTransactionVersion: 0,
    });
    if (typeof block?.blockhash === "string" && block.blockhash.length > 0) {
      snapshotBlockhash = block.blockhash;
      snapshotBlockhashStatus = "available";
    } else {
      snapshotBlockhashStatus = "block_not_returned";
    }
  } catch {
    snapshotBlockhashStatus = "rpc_error";
  }

  const accountHashes = {
    mint: hash(mintInfo.data),
    bonding_curve: hash(curveInfo.data),
    global: hash(globalInfo.data),
    fee_config: feeConfigInfo ? hash(feeConfigInfo.data) : null,
  };
  const accountState = {
    mint: { owner: mintInfo.owner.toBase58(), data_base64: mintInfo.data.toString("base64"), sha256: accountHashes.mint },
    bonding_curve: { owner: curveInfo.owner.toBase58(), data_base64: curveInfo.data.toString("base64"), sha256: accountHashes.bonding_curve },
    global: { owner: globalInfo.owner.toBase58(), data_base64: globalInfo.data.toString("base64"), sha256: accountHashes.global },
    fee_config: feeConfigInfo ? {
      owner: feeConfigInfo.owner.toBase58(),
      data_base64: feeConfigInfo.data.toString("base64"),
      sha256: accountHashes.fee_config,
    } : null,
  };
  const observation = makeQuoteObservation({
    mint: mint.toBase58(), quoteMint: curve.quoteMint.toBase58(),
    tokenProgram: tokenProgram.toBase58(), curveComplete: curve.complete,
    mayhemMode: curve.isMayhemMode, cashbackCoin: curve.isCashbackCoin,
    slotBefore: context.context.slot, slotAfter: context.context.slot,
    accountHashes, accountState, snapshotBlockhash, snapshotBlockhashStatus,
    observedAt: new Date().toISOString(),
    buyLamports: str(buyInput), buyTokenOut: str(buyTokenOut),
    exactBuyCostLamports: str(exactBuyCost), sellTokenIn: str(effectiveSellInput),
    sellLamportsOut: str(sellLamportsOut),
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
