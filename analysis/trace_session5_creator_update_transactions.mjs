import fs from "node:fs/promises";
import { createHash } from "node:crypto";

const BASE58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
const PUMP_PROGRAM_ID = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P";
const PUMP_AMM_PROGRAM_ID = "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA";
const MAX_SIGNATURE_PAGES_PER_ADDRESS = 2;\nconst RPC_CONCURRENCY = 1;
const CREATOR_UPDATE_PATTERN = /set[_\s-]?(?:metaplex[_\s-]?)?(?:bonding[_\s-]?curve[_\s-]?)?(?:coin[_\s-]?)?creator|creator[_\s-]?update|admin[_\s-]?cto(?:[_\s-]?pool)?|migrate[_\s-]?(?:bonding[_\s-]?curve|pool[_\s-]?coin)[_\s-]?creator/i;

export function parseJsonlContent(content) {
  const rows = [];
  let index = 0;
  while (index < content.length) {
    while (/\s/.test(content[index] ?? "")) index += 1;
    if (index >= content.length) break;
    const start = index;
    let depth = 0;
    let inString = false;
    let escaped = false;
    for (; index < content.length; index += 1) {
      const character = content[index];
      if (inString) {
        if (escaped) escaped = false;
        else if (character === "\\") escaped = true;
        else if (character === '"') inString = false;
        continue;
      }
      if (character === '"') inString = true;
      else if (character === "{" || character === "[") depth += 1;
      else if (character === "}" || character === "]") {
        depth -= 1;
        if (depth === 0) {
          index += 1;
          break;
        }
      }
    }
    if (depth !== 0 || inString) {
      throw new Error("Malformed JSON payload near character " + start);
    }
    rows.push(JSON.parse(content.slice(start, index)));
  }
  return rows;
}

async function readJsonl(path) {
  const content = await fs.readFile(path, "utf8");
  try {
    return parseJsonlContent(content);
  } catch (error) {
    throw new Error("Could not parse " + path + ": " + error.message);
  }
}

function parseArgs(argv) {
  const args = new Map();
  for (let index = 2; index < argv.length; index += 2) {
    args.set(argv[index], argv[index + 1]);
  }
  return args;
}

async function mapLimit(items, limit, mapper) {
  const output = new Array(items.length);
  let nextIndex = 0;
  const workers = Array.from({ length: Math.min(limit, items.length) }, async () => {
    while (true) {
      const index = nextIndex++;
      if (index >= items.length) return;
      output[index] = await mapper(items[index], index);
    }
  });
  await Promise.all(workers);
  return output;
}

export function retryDelayMs(attempt, retryAfterMs = null) {
  if (Number.isFinite(retryAfterMs) && retryAfterMs > 0) {
    return Math.min(Math.max(retryAfterMs, 1000), 120000);
  }
  const base = Math.min(2000 * (2 ** attempt), 30000);
  return Math.round(base * (0.8 + Math.random() * 0.4));
}

async function withRetry(fn, attempts = 4) {
  let lastError;
  for (let attempt = 0; attempt < attempts; attempt += 1) {
    try {
      return await fn();
    } catch (error) {
      lastError = error;
      const retryable = [429, 500, 502, 503, 504].includes(error.status)
        || /rate.?limit|too many requests|temporar|timeout/i.test(error.message ?? "");
      if (!retryable || attempt === attempts - 1) break;
      const delay = retryDelayMs(attempt, error.retryAfterMs);
      console.warn(JSON.stringify({ event: "helius_rpc_retry", attempt: attempt + 1, status: error.status ?? null, delay_ms: delay, message: error.message }));
      await new Promise((resolve) => setTimeout(resolve, delay));
    }
  }
  throw lastError ?? new Error("RPC request failed");
}

let lastRpcStartedAt = 0;

async function rpc(endpoint, method, params) {
  const waitMs = Math.max(0, 300 - (Date.now() - lastRpcStartedAt));
  if (waitMs) await new Promise((resolve) => setTimeout(resolve, waitMs));
  lastRpcStartedAt = Date.now();
  const response = await fetch(endpoint, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method, params }),
    signal: AbortSignal.timeout(30000)
  });
  const body = await response.json();
  if (!response.ok || body.error) {
    const error = new Error(body.error?.message ?? `HTTP ${response.status}`);
    error.status = response.status;
    const retryAfter = response.headers.get("retry-after");
    if (retryAfter) {
      const seconds = Number(retryAfter);
      const dateDelay = Date.parse(retryAfter) - Date.now();
      error.retryAfterMs = Number.isFinite(seconds) ? seconds * 1000 : Math.max(0, dateDelay);
    }
    throw error;
  }
  return body.result;
}

export function buildCreatorTransitionIntervals(tradeRows, launchRows = []) {
  const createRows = tradeRows
    .filter((row) => row.is_create_transaction || (row.classification ?? []).includes("create"))
    .filter((row) => row.mint && row.creator)
    .map((row, index) => ({
      slot: Number(row.slot ?? Number.MAX_SAFE_INTEGER),
      index,
      mint: String(row.mint),
      creator: String(row.creator)
    }))
    .sort((a, b) => a.slot - b.slot || a.index - b.index);
  const launchCreatorByMint = new Map();
  for (const row of createRows) {
    if (!launchCreatorByMint.has(row.mint)) launchCreatorByMint.set(row.mint, row.creator);
  }
  const bondingCurveByMint = new Map();
  for (const row of launchRows) {
    if (row.mint && row.bonding_curve) bondingCurveByMint.set(String(row.mint), String(row.bonding_curve));
  }
  const byMint = new Map();
  for (const [index, row] of tradeRows.entries()) {
    if (!row.mint || !row.creator || row.slot == null) continue;
    const mint = String(row.mint);
    const list = byMint.get(mint) ?? [];
    list.push({ row, index });
    byMint.set(mint, list);
  }
  const output = [];
  for (const [mint, values] of byMint) {
    const launchCreator = launchCreatorByMint.get(mint);
    if (!launchCreator) continue;
    const ordered = values.sort((a, b) =>
      Number(a.row.slot) - Number(b.row.slot) || a.index - b.index
    );
    const transitionIndex = ordered.findIndex(({ row }) => String(row.creator) !== launchCreator);
    if (transitionIndex <= 0) continue;
    const oldRow = [...ordered.slice(0, transitionIndex)].reverse()
      .find(({ row }) => String(row.creator) === launchCreator)?.row;
    const newRow = ordered[transitionIndex].row;
    if (!oldRow || !newRow.signature) continue;
    const low = Number(oldRow.slot);
    const high = Number(newRow.slot);
    const knownTradeSignatures = [...new Set(ordered
      .filter(({ row }) => Number(row.slot) >= low && Number(row.slot) <= high)
      .map(({ row }) => row.signature).filter(Boolean))];
    const addresses = [...new Set([mint, bondingCurveByMint.get(mint)].filter(Boolean))];
    output.push({
      mint,
      launch_creator: launchCreator,
      new_trade_event_creator: String(newRow.creator),
      last_old_creator_slot: low,
      first_new_creator_slot: high,
      slot_gap: high - low,
      last_old_creator_signature: oldRow.signature,
      first_new_creator_signature: newRow.signature,
      known_trade_signatures: knownTradeSignatures,
      query_addresses: addresses
    });
  }
  return output.sort((a, b) => a.first_new_creator_slot - b.first_new_creator_slot);
}

export function collectCreatorTransitionCandidates(signatureResults) {
  const candidateMap = new Map();
  for (const result of signatureResults) {
    for (const signatureRow of result.signatures ?? []) {
      const slot = Number(signatureRow.slot);
      if (slot < result.interval.last_old_creator_slot
          || slot > result.interval.first_new_creator_slot) continue;
      const signature = signatureRow.signature;
      const isLastOldBoundary = signature === result.interval.last_old_creator_signature;
      if (!signature || (result.interval.known_trade_signatures.includes(signature) && !isLastOldBoundary)) continue;
      const candidateKey = `${result.interval.mint}::${signature}`;
      const current = candidateMap.get(candidateKey) ?? {
        signature,
        slot,
        mint: result.interval.mint,
        launch_creator: result.interval.launch_creator,
        new_trade_event_creator: result.interval.new_trade_event_creator,
        address_sources: [],
        interval: result.interval
      };
      if (!current.address_sources.includes(result.address)) current.address_sources.push(result.address);
      candidateMap.set(candidateKey, current);
    }
  }
  return [...candidateMap.values()].sort((a, b) =>
    a.slot - b.slot || a.mint.localeCompare(b.mint) || a.signature.localeCompare(b.signature)
  );
}

const CREATOR_EVENT_DEFINITIONS = [
  { event_type: "MigrateBondingCurveCreatorEvent", length: 176 },
  { event_type: "SetCreatorEvent", length: 112 },
  { event_type: "SetMetaplexCreatorEvent", length: 144 },
  { event_type: "AdminCtoEvent", length: 176 },
  { event_type: "MigratePoolCoinCreatorEvent", length: 176 },
  { event_type: "AdminCtoPoolEvent", length: 144 },
  { event_type: "SetBondingCurveCoinCreatorEvent", length: 144 },
  { event_type: "SetMetaplexCoinCreatorEvent", length: 144 }
].map((definition) => ({
  ...definition,
  discriminator: createHash("sha256")
    .update("event:" + definition.event_type)
    .digest()
    .subarray(0, 8)
}));

export function encodeBase58(bytes) {
  const buffer = Buffer.from(bytes);
  let value = BigInt("0x" + buffer.toString("hex"));
  let encoded = "";
  while (value > 0n) {
    const remainder = Number(value % 58n);
    value /= 58n;
    encoded = BASE58_ALPHABET[remainder] + encoded;
  }
  let leadingZeroes = 0;
  while (leadingZeroes < buffer.length && buffer[leadingZeroes] === 0) leadingZeroes += 1;
  return "1".repeat(leadingZeroes) + encoded;
}

function pubkeyAt(bytes, offset) {
  return encodeBase58(bytes.subarray(offset, offset + 32));
}

export function decodeCreatorFieldUpdateEvents(logs = []) {
  const events = [];
  for (const line of logs) {
    const marker = "Program data: ";
    const index = line.indexOf(marker);
    if (index < 0) continue;
    let bytes;
    try { bytes = Buffer.from(line.slice(index + marker.length).trim(), "base64"); }
    catch { continue; }
    const definition = CREATOR_EVENT_DEFINITIONS.find((candidate) =>
      bytes.length >= candidate.length && bytes.subarray(0, 8).equals(candidate.discriminator)
    );
    if (!definition) continue;
    const timestamp = Number(bytes.readBigInt64LE(8));
    let event;
    switch (definition.event_type) {
      case "MigrateBondingCurveCreatorEvent": {
        const sharingConfig = pubkeyAt(bytes, 80);
        const newCreator = pubkeyAt(bytes, 144);
        event = {
          timestamp, mint: pubkeyAt(bytes, 16), bonding_curve: pubkeyAt(bytes, 48),
          sharing_config: sharingConfig, old_creator: pubkeyAt(bytes, 112),
          new_creator: newCreator, new_creator_equals_sharing_config: newCreator === sharingConfig
        };
        break;
      }
      case "SetCreatorEvent":
        event = {
          timestamp, mint: pubkeyAt(bytes, 16), bonding_curve: pubkeyAt(bytes, 48),
          creator: pubkeyAt(bytes, 80), new_creator: pubkeyAt(bytes, 80)
        };
        break;
      case "SetMetaplexCreatorEvent":
        event = {
          timestamp, mint: pubkeyAt(bytes, 16), bonding_curve: pubkeyAt(bytes, 48),
          metadata: pubkeyAt(bytes, 80), creator: pubkeyAt(bytes, 112),
          new_creator: pubkeyAt(bytes, 112)
        };
        break;
      case "AdminCtoEvent":
        event = {
          timestamp, authority: pubkeyAt(bytes, 16), mint: pubkeyAt(bytes, 48),
          bonding_curve: pubkeyAt(bytes, 80), old_creator: pubkeyAt(bytes, 112),
          new_creator: pubkeyAt(bytes, 144)
        };
        break;
      case "MigratePoolCoinCreatorEvent": {
        const sharingConfig = pubkeyAt(bytes, 80);
        const newCreator = pubkeyAt(bytes, 144);
        event = {
          timestamp, mint: pubkeyAt(bytes, 16), pool: pubkeyAt(bytes, 48),
          sharing_config: sharingConfig, old_creator: pubkeyAt(bytes, 112),
          new_creator: newCreator, new_creator_equals_sharing_config: newCreator === sharingConfig
        };
        break;
      }
      case "AdminCtoPoolEvent":
        event = {
          timestamp, mint: pubkeyAt(bytes, 16), pool: pubkeyAt(bytes, 48),
          old_creator: pubkeyAt(bytes, 80), new_creator: pubkeyAt(bytes, 112)
        };
        break;
      case "SetBondingCurveCoinCreatorEvent":
        event = {
          timestamp, mint: pubkeyAt(bytes, 16), pool: pubkeyAt(bytes, 48),
          bonding_curve: pubkeyAt(bytes, 80), creator: pubkeyAt(bytes, 112),
          new_creator: pubkeyAt(bytes, 112)
        };
        break;
      case "SetMetaplexCoinCreatorEvent":
        event = {
          timestamp, mint: pubkeyAt(bytes, 16), pool: pubkeyAt(bytes, 48),
          metadata: pubkeyAt(bytes, 80), creator: pubkeyAt(bytes, 112),
          new_creator: pubkeyAt(bytes, 112)
        };
        break;
      default:
        continue;
    }
    events.push({ event_type: definition.event_type, ...event });
  }
  return events;
}

export function decodeMigrateBondingCurveCreatorEvents(logs = []) {
  return decodeCreatorFieldUpdateEvents(logs)
    .filter((event) => event.event_type === "MigrateBondingCurveCreatorEvent");
}


export function inspectCreatorTransitionTransaction(transaction, interval, signature) {
  if (!transaction) return { status: "not_found", signature };
  const message = transaction.transaction?.message ?? {};
  const accountKeys = message.accountKeys ?? [];
  const normalizedKeys = accountKeys.map((key) =>
    typeof key === "string" ? { pubkey: key, signer: null } : key
  );
  const signers = normalizedKeys.filter((key) => key?.signer === true)
    .map((key) => String(key.pubkey));
  const logs = transaction.meta?.logMessages ?? [];
  const instructions = message.instructions ?? [];
  const innerInstructions = (transaction.meta?.innerInstructions ?? [])
    .flatMap((group) => group.instructions ?? []);
  const allInstructions = [...instructions, ...innerInstructions];
  const programInstructions = allInstructions.filter((ix) => ix.programId === PUMP_PROGRAM_ID);
  const pumpAmmProgramInstructions = allInstructions.filter((ix) => ix.programId === PUMP_AMM_PROGRAM_ID);
  const instructionNames = [
    ...logs.filter((line) => /Instruction:/i.test(line)),
    ...allInstructions.map((ix) => ix.parsed?.type ?? ix.parsed?.info?.instruction ?? null).filter(Boolean)
  ];
  const creatorFieldUpdateEvents = decodeCreatorFieldUpdateEvents(logs);
  const creatorMigrationEvents = creatorFieldUpdateEvents.filter((event) =>
    event.event_type === "MigrateBondingCurveCreatorEvent"
    || event.event_type === "MigratePoolCoinCreatorEvent"
  );
  const creatorUpdateInstructionMatches = instructionNames.filter((name) => CREATOR_UPDATE_PATTERN.test(name));
  return {
    status: transaction.meta?.err == null ? "success" : "failed",
    signature,
    slot: transaction.slot ?? null,
    fee_payer: normalizedKeys[0]?.pubkey ?? null,
    signer_wallets: signers,
    launch_creator_is_signer: signers.includes(interval.launch_creator),
    new_creator_is_signer: signers.includes(interval.new_trade_event_creator),
    launch_creator_in_account_keys: normalizedKeys.some((key) => key?.pubkey === interval.launch_creator),
    new_creator_in_account_keys: normalizedKeys.some((key) => key?.pubkey === interval.new_trade_event_creator),
    creator_update_log_matches: logs.filter((line) => CREATOR_UPDATE_PATTERN.test(line)),
    creator_update_instruction_matches: creatorUpdateInstructionMatches,
    creator_field_update_events: creatorFieldUpdateEvents,
    creator_migration_events: creatorMigrationEvents,
    instruction_names: instructionNames,
    pump_program_instruction_count: programInstructions.length,
    pump_amm_program_instruction_count: pumpAmmProgramInstructions.length,
    pump_amm_program_instruction_data: pumpAmmProgramInstructions.map((ix) => ({
      data: ix.data ?? null,
      accounts: ix.accounts ?? null
    })),
    pump_program_instruction_data: programInstructions.map((ix) => ({
      data: ix.data ?? null,
      accounts: ix.accounts ?? null
    })),
    logs
  };
}

export function signaturePageCoversInterval(batch, intervalLow) {
  if (!Array.isArray(batch) || batch.length < 1000) return true;
  const oldestSlot = Number(batch[batch.length - 1]?.slot);
  return Number.isFinite(oldestSlot) && oldestSlot < intervalLow;
}

function signatureCacheKey(interval, address) {
  return [interval.mint, address, interval.last_old_creator_slot, interval.first_new_creator_slot].join("::");
}

async function fetchAddressSignatureRange(endpoint, interval, address, maxPages = MAX_SIGNATURE_PAGES_PER_ADDRESS, cached = null) {
  if (cached?.complete) return { ...cached, interval, address, reused: true };
  const signatures = [...(cached?.signatures ?? [])];
  let before = cached?.next_before ?? null;
  let pages = 0;
  let complete = false;
  let error = null;
  while (pages < maxPages) {
    const options = { limit: 1000, commitment: "finalized" };
    if (before) options.before = before;
    let batch;
    try {
      const result = await withRetry(() => rpc(endpoint, "getSignaturesForAddress", [address, options]));
      batch = Array.isArray(result) ? result : [];
    } catch (caught) {
      error = caught.message;
      break;
    }
    pages += 1;
    if (batch.length === 0) {
      complete = true;
      before = null;
      break;
    }
    const seen = new Set(signatures.map((row) => row.signature));
    for (const row of batch) if (!seen.has(row.signature)) signatures.push(row);
    const oldest = batch[batch.length - 1];
    if (signaturePageCoversInterval(batch, interval.last_old_creator_slot)) {
      complete = true;
      before = null;
      break;
    }
    before = oldest.signature;
  }
  return {
    interval, address, signatures, error, pages, complete, next_before: before,
    oldest_slot: signatures.length ? Number(signatures[signatures.length - 1].slot) : null,
    reused: false
  };
}


async function main() {
  const args = parseArgs(process.argv);
  const tradePath = args.get("--trade-events");
  const launchPath = args.get("--launches");
  const rawPath = args.get("--raw-transactions");
  const priorPath = args.get("--prior-targeted");
  const priorHistoryPath = args.get("--prior-history");
  const outputPath = args.get("--output-jsonl");
  const summaryPath = args.get("--summary");
  const priorSignatureCachePath = args.get("--prior-signature-cache");
  const signatureCacheOutputPath = args.get("--signature-cache-output");
  const apiKey = process.env.HELIUS_API_KEY;
  if (!tradePath || !launchPath || !rawPath || !outputPath || !summaryPath || !signatureCacheOutputPath || !apiKey) {
    throw new Error("Required: --trade-events, --launches, --raw-transactions, --output-jsonl, --summary and HELIUS_API_KEY");
  }

  const [tradeRows, launchRows, rawRows, priorRows, priorHistoryRows] = await Promise.all([
    readJsonl(tradePath),
    readJsonl(launchPath),
    readJsonl(rawPath),
    priorPath ? readJsonl(priorPath) : Promise.resolve([]),
    priorHistoryPath ? readJsonl(priorHistoryPath) : Promise.resolve([])
  ]);
  const intervals = buildCreatorTransitionIntervals(tradeRows, launchRows);
  let priorSignatureCache = [];
  if (priorSignatureCachePath) {
    try { priorSignatureCache = JSON.parse(await fs.readFile(priorSignatureCachePath, "utf8")); }
    catch (error) { if (error.code !== "ENOENT") throw error; }
  }
  const signatureCache = new Map(priorSignatureCache.map((row) => [row.key, row]));
  const archivedBySignature = new Map(rawRows.filter((row) => row.signature).map((row) => [row.signature, row]));
  const priorBySignature = new Map(priorRows.filter((row) => row.signature).map((row) => [row.signature, row]));
  const priorHistoryBySignature = new Map(priorHistoryRows.filter((row) => row.signature).map((row) => [row.signature, row]));
  const addressQueries = intervals.flatMap((interval) =>
    interval.query_addresses.map((address) => ({ interval, address }))
  );
  const endpoint = "https://mainnet.helius-rpc.com/?api-key=" + encodeURIComponent(apiKey);
  const signatureResults = await mapLimit(addressQueries, RPC_CONCURRENCY, async ({ interval, address }) => {
    const key = signatureCacheKey(interval, address);
    const cached = signatureCache.get(key) ?? null;
    const result = await fetchAddressSignatureRange(
      endpoint, interval, address, MAX_SIGNATURE_PAGES_PER_ADDRESS, cached
    );
    signatureCache.set(key, { key, ...result });
    await fs.writeFile(signatureCacheOutputPath, JSON.stringify([...signatureCache.values()]) + "\\n");
    return result;
  });

  const candidates = collectCreatorTransitionCandidates(signatureResults);
  const results = await mapLimit(candidates, RPC_CONCURRENCY, async (candidate) => {
    const archived = archivedBySignature.get(candidate.signature);
    const prior = priorBySignature.get(candidate.signature);
    const priorHistory = priorHistoryBySignature.get(candidate.signature);
    if (priorHistory && ["success", "failed"].includes(priorHistory.inspection?.status)
        && (priorHistory.transaction || priorHistory.source === "raw_transaction_archive")) {
      const inspection = priorHistory.transaction
        ? inspectCreatorTransitionTransaction(priorHistory.transaction, candidate.interval, candidate.signature)
        : priorHistory.inspection;
      return {
        ...candidate,
        source: "prior_history_reused",
        inspection,
        transaction: priorHistory.transaction ?? null
      };
    }
    if (prior?.transaction) {
      const inspection = inspectCreatorTransitionTransaction(prior.transaction, candidate.interval, candidate.signature);
      return { ...candidate, source: "prior_targeted_getTransaction", inspection, transaction: prior.transaction };
    }
    if (archived) {
      const parsed = archived.parsed_instructions ?? [];
      const names = parsed.map((ix) => ix.instructionName).filter(Boolean);
      const creatorMatches = names.filter((name) => CREATOR_UPDATE_PATTERN.test(name));
      const signerWallets = new Set();
      for (const instruction of parsed) {
        for (const account of (instruction.decoded?.accounts ?? [])) {
          if (account?.isSigner && account?.pubkey) signerWallets.add(String(account.pubkey));
        }
      }
      const feePayer = archived.facts?.fee_payer ?? archived.transaction?.feePayer ?? null;
      return {
        ...candidate,
        source: "raw_transaction_archive",
        inspection: {
          status: archived.failed ? "failed" : "success",
          signature: candidate.signature,
          slot: archived.slot ?? candidate.slot,
          fee_payer: feePayer,
          launch_creator_is_fee_payer: feePayer === candidate.launch_creator,
          launch_creator_is_signer: signerWallets.has(candidate.launch_creator),
          new_creator_is_signer: signerWallets.has(candidate.new_trade_event_creator),
          launch_creator_in_account_keys: archived.account_keys_full?.includes(candidate.launch_creator) ?? false,
          new_creator_in_account_keys: archived.account_keys_full?.includes(candidate.new_trade_event_creator) ?? false,
          instruction_names: names,
          creator_update_log_matches: creatorMatches,
          creator_update_instruction_matches: creatorMatches,
          pump_program_instruction_count: names.filter((name) => /buy|sell|set.?creator|migrate/i.test(name)).length
        },
        transaction: null
      };
    }
    try {
      const transaction = await withRetry(() => rpc(endpoint, "getTransaction", [
        candidate.signature, {
          encoding: "jsonParsed",
          commitment: "finalized",
          maxSupportedTransactionVersion: 1
        }
      ]));
      return {
        ...candidate,
        source: "targeted_getTransaction",
        inspection: inspectCreatorTransitionTransaction(transaction, candidate.interval, candidate.signature),
        transaction
      };
    } catch (error) {
      return {
        ...candidate,
        source: "targeted_getTransaction",
        inspection: { status: "rpc_error", error: error.message },
        transaction: null
      };
    }
  });

  const updateHits = results.filter((row) =>
    row.inspection.creator_update_log_matches?.length > 0
    || row.inspection.creator_update_instruction_matches?.length > 0
  );
  const creatorFieldUpdateEvents = results.flatMap((row) =>
    (row.inspection.creator_field_update_events ?? []).map((event) => ({
      mint: row.mint,
      signature: row.signature,
      slot: row.slot,
      ...event,
      old_creator_matches_launch_creator: event.old_creator
        ? event.old_creator === row.launch_creator : null,
      new_creator_matches_trade_event_creator: event.new_creator
        ? event.new_creator === row.new_trade_event_creator : null
    }))
  );
  const creatorMigrationEvents = creatorFieldUpdateEvents.filter((event) =>
    event.event_type === "MigrateBondingCurveCreatorEvent"
    || event.event_type === "MigratePoolCoinCreatorEvent"
  );
  const summary = {
    research_only: true,
    creator_transition_mint_count: intervals.length,
    address_query_count: addressQueries.length,
    address_queries_with_errors: signatureResults.filter((row) => row.error).length,
    address_queries_reused_from_cache: signatureResults.filter((row) => row.reused).length,
    address_queries_resumed_from_cache: signatureResults.filter((row) => !row.reused && (row.pages > 0 || row.signatures.length > 0) && priorSignatureCache.some((cached) => cached.key === signatureCacheKey(row.interval, row.address))).length,
    address_query_errors: signatureResults.filter((row) => row.error).map((row) => ({
      address: row.address, mint: row.interval.mint, error: row.error
    })),
    signature_rows_returned: signatureResults.reduce((sum, row) => sum + row.signatures.length, 0),
    address_queries_at_limit: signatureResults.filter((row) => row.signatures.length >= 1000).length,
    address_queries_paged: signatureResults.filter((row) => row.pages > 1).length,
    additional_signature_pages: signatureResults.reduce((sum, row) => sum + Math.max(0, row.pages - 1), 0),
    address_queries_interval_coverage_complete: signatureResults.filter((row) => row.complete).length,
    address_queries_interval_coverage_incomplete: signatureResults.filter((row) => !row.complete).length,
    address_queries_at_page_cap: signatureResults.filter((row) => row.pages === MAX_SIGNATURE_PAGES_PER_ADDRESS && !row.complete).length,
    max_signature_pages_per_address: MAX_SIGNATURE_PAGES_PER_ADDRESS,
    address_query_coverage_details: signatureResults.filter((row) => !row.complete).map((row) => ({
      address: row.address, mint: row.interval.mint, pages: row.pages, oldest_slot: row.oldest_slot,
      interval_low_slot: row.interval.last_old_creator_slot, error: row.error
    })),
    candidate_transaction_count: candidates.length,
    candidate_transactions_from_raw_archive: results.filter((row) => row.source === "raw_transaction_archive").length,
    candidate_transactions_from_prior_targeted: results.filter((row) => row.source === "prior_targeted_getTransaction").length,
    candidate_transactions_from_prior_history: results.filter((row) => row.source === "prior_history_reused").length,
    candidate_transactions_fetched_now: results.filter((row) => row.source === "targeted_getTransaction"
      && ["success", "failed"].includes(row.inspection.status)).length,
    candidate_transaction_rpc_errors: results.filter((row) => row.inspection.status === "rpc_error").length,
    creator_update_instruction_candidates_found: updateHits.length,
    creator_field_update_event_count: creatorFieldUpdateEvents.length,
    creator_field_update_events: creatorFieldUpdateEvents,
    creator_migration_event_count: creatorMigrationEvents.length,
    creator_migration_events: creatorMigrationEvents,
    creator_update_log_matches: updateHits.map((row) => ({
      mint: row.mint,
      signature: row.signature,
      slot: row.slot,
      matches: row.inspection.creator_update_log_matches,
      instructions: row.inspection.creator_update_instruction_matches
    })),
    intervals_with_no_nontrade_candidate: intervals.filter((interval) =>
      !candidates.some((candidate) => candidate.mint === interval.mint
        && !interval.known_trade_signatures.includes(candidate.signature))).length
  };

  await fs.writeFile(outputPath, results.map((row) => JSON.stringify(row)).join("\n")
    + (results.length ? "\n" : ""));
  await fs.writeFile(summaryPath, JSON.stringify(summary, null, 2) + "\n");
  console.log(JSON.stringify(summary, null, 2));
  // Partial interval recovery is still useful; artifacts are preserved and errors are explicit.
}

if (process.argv[1]?.endsWith("trace_session5_creator_update_transactions.mjs")) {
  main().catch((error) => {
    console.error(error);
    process.exitCode = 1;
  });
}
