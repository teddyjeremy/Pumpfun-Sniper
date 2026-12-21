import fs from "node:fs";
import path from "node:path";

const sessionDir = process.argv[2];
if (!sessionDir) {
  console.error("Usage: node analysis/decode-account-updates.mjs data/<session-directory>");
  process.exit(1);
}

const inputPath = path.resolve(sessionDir, "account_updates.jsonl");
const launchesPath = path.resolve(sessionDir, "launches.jsonl");
const outputPath = path.resolve(sessionDir, "decoded_account_updates.jsonl");

if (!fs.existsSync(inputPath)) {
  console.error("Missing account_updates.jsonl in " + sessionDir);
  process.exit(1);
}

function readJsonl(filePath) {
  if (!fs.existsSync(filePath)) return [];
  return fs.readFileSync(filePath, "utf8")
    .split(/\r?\n/)
    .filter(Boolean)
    .map((line, index) => {
      try { return JSON.parse(line); }
      catch (error) { throw new Error("Invalid JSON on " + filePath + ":" + (index + 1) + ": " + error.message); }
    });
}

function readU64LE(data, offset) {
  if (offset + 8 > data.length) return null;
  return data.readBigUInt64LE(offset).toString();
}

function readPubkey(data, offset) {
  if (offset + 32 > data.length) return null;
  // Base58 is intentionally not re-implemented here; preserve the exact raw bytes.
  return data.subarray(offset, offset + 32).toString("hex");
}

function decodeBondingCurve(data) {
  const discriminator = Buffer.from([23, 183, 248, 55, 96, 216, 172, 96]);
  if (data.length < 49 || !data.subarray(0, 8).equals(discriminator)) return null;
  const result = {
    account_type: "pumpfun_bonding_curve",
    virtual_token_reserves: readU64LE(data, 8),
    virtual_sol_reserves: readU64LE(data, 16),
    real_token_reserves: readU64LE(data, 24),
    real_sol_reserves: readU64LE(data, 32),
    token_total_supply: readU64LE(data, 40),
    complete: data[48] === 1,
    data_length: data.length
  };
  if (data.length >= 81) result.creator_pubkey_bytes_hex = readPubkey(data, 49);
  if (data.length >= 82) result.is_mayhem_mode = data[81] === 1;
  if (data.length >= 83) result.is_cashback_coin = data[82] === 1;
  if (data.length >= 115) result.quote_mint_bytes_hex = readPubkey(data, 83);
  if (data.length >= 123) result.creator_fee_bps = readU64LE(data, 115);
  if (data.length >= 124) result.can_edit_creator_fee = data[123] === 1;
  if (data.length >= 125) result.is_holder_reward = data[124] === 1;
  return result;
}

function decodeTokenAccount(data) {
  // SPL Token and Token-2022 retain the common 165-byte base account layout.
  if (data.length < 165) return null;
  return {
    account_type: "spl_token_account",
    mint_bytes_hex: readPubkey(data, 0),
    owner_bytes_hex: readPubkey(data, 32),
    amount_raw: readU64LE(data, 64),
    state: data[108],
    data_length: data.length
  };
}

const roles = new Map();
for (const launch of readJsonl(launchesPath)) {
  if (launch.mint) roles.set(launch.mint, { mint: launch.mint, role: "mint" });
  if (launch.bonding_curve) roles.set(launch.bonding_curve, { mint: launch.mint ?? null, role: "bonding_curve" });
  if (launch.associated_bonding_curve) roles.set(launch.associated_bonding_curve, { mint: launch.mint ?? null, role: "associated_bonding_curve" });
}

const updates = readJsonl(inputPath);
const output = fs.createWriteStream(outputPath, { flags: "w" });
let decodedBondingCurves = 0;
let decodedTokenAccounts = 0;
let undecoded = 0;

for (const update of updates) {
  const accountRole = roles.get(update.account) ?? { mint: null, role: "unmapped_account" };
  const rawData = update.value?.data;
  const base64 = Array.isArray(rawData) && rawData[1] === "base64" ? rawData[0] : null;
  const data = base64 ? Buffer.from(base64, "base64") : Buffer.alloc(0);
  let decoded = null;

  if (accountRole.role === "bonding_curve") {
    decoded = decodeBondingCurve(data);
    if (decoded) decodedBondingCurves += 1;
  } else if (accountRole.role === "associated_bonding_curve") {
    decoded = decodeTokenAccount(data);
    if (decoded) decodedTokenAccounts += 1;
  }

  if (!decoded) undecoded += 1;
  output.write(JSON.stringify({
    account: update.account,
    mint: accountRole.mint,
    role: accountRole.role,
    slot: update.slot ?? null,
    received_at: update.received_at ?? null,
    lamports: update.value?.lamports ?? null,
    owner_program: update.value?.owner ?? null,
    executable: update.value?.executable ?? null,
    decoded,
    raw_data_base64: base64
  }) + "\n");
}

await new Promise((resolve, reject) => output.end((error) => error ? reject(error) : resolve()));
console.log(JSON.stringify({
  input_updates: updates.length,
  decoded_bonding_curve_updates: decodedBondingCurves,
  decoded_associated_token_account_updates: decodedTokenAccounts,
  undecoded_or_unmapped_updates: undecoded,
  output: outputPath
}, null, 2));
