import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const tempDir = fs.mkdtempSync(path.join(os.tmpdir(), "pumpfun-account-decoder-"));
const decoderPath = path.resolve("analysis/decode-account-updates.mjs");

function writeJsonl(filePath, rows) {
  fs.writeFileSync(filePath, rows.map((row) => JSON.stringify(row)).join("\n") + "\n");
}

try {
  const mint = "Mint111111111111111111111111111111111111111";
  const curve = "Curve111111111111111111111111111111111111";
  const associated = "Ata111111111111111111111111111111111111111";

  const curveData = Buffer.alloc(81);
  Buffer.from([23, 183, 248, 55, 96, 216, 172, 96]).copy(curveData, 0);
  curveData.writeBigUInt64LE(1000n, 8);
  curveData.writeBigUInt64LE(2000n, 16);
  curveData.writeBigUInt64LE(3000n, 24);
  curveData.writeBigUInt64LE(4000n, 32);
  curveData.writeBigUInt64LE(5000n, 40);
  curveData[48] = 1;
  Buffer.alloc(32, 7).copy(curveData, 49);

  const tokenData = Buffer.alloc(165);
  Buffer.alloc(32, 1).copy(tokenData, 0);
  Buffer.alloc(32, 2).copy(tokenData, 32);
  tokenData.writeBigUInt64LE(987654321n, 64);
  tokenData[108] = 1;

  writeJsonl(path.join(tempDir, "launches.jsonl"), [{
    mint, bonding_curve: curve, associated_bonding_curve: associated
  }]);
  writeJsonl(path.join(tempDir, "account_updates.jsonl"), [
    { account: curve, slot: 10, received_at: "2026-01-01T00:00:00.000Z", value: { lamports: 1, owner: "PumpProgram", data: [curveData.toString("base64"), "base64"] } },
    { account: associated, slot: 11, received_at: "2026-01-01T00:00:00.100Z", value: { lamports: 2, owner: "TokenProgram", data: [tokenData.toString("base64"), "base64"] } }
  ]);

  execFileSync(process.execPath, [decoderPath, tempDir], { stdio: "pipe" });
  const decoded = fs.readFileSync(path.join(tempDir, "decoded_account_updates.jsonl"), "utf8")
    .trim().split(/\r?\n/).map((line) => JSON.parse(line));

  assert.equal(decoded.length, 2);
  assert.equal(decoded[0].decoded.account_type, "pumpfun_bonding_curve");
  assert.equal(decoded[0].decoded.virtual_token_reserves, "1000");
  assert.equal(decoded[0].decoded.virtual_sol_reserves, "2000");
  assert.equal(decoded[0].decoded.complete, true);
  assert.equal(decoded[1].decoded.account_type, "spl_token_account");
  assert.equal(decoded[1].decoded.amount_raw, "987654321");
  console.log("Account decoder tests passed.");
} finally {
  fs.rmSync(tempDir, { recursive: true, force: true });
}
