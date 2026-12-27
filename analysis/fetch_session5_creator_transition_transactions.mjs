import fs from "node:fs/promises";

function readJsonl(path) {
  return fs.readFile(path, "utf8").then((content) =>
    content.split(/\r?\n/).filter(Boolean).map((line) => JSON.parse(line))
  );
}

export function buildLaunchCreatorMap(tradeRows) {
  const creates = tradeRows
    .filter((row) => row.is_create_transaction || (row.classification ?? []).includes("create"))
    .filter((row) => row.mint && row.creator)
    .map((row, index) => ({
      slot: Number.isFinite(Number(row.slot)) ? Number(row.slot) : Number.MAX_SAFE_INTEGER,
      index,
      mint: String(row.mint),
      creator: String(row.creator)
    }))
    .sort((a, b) => a.slot - b.slot || a.index - b.index);
  const result = new Map();
  for (const row of creates) if (!result.has(row.mint)) result.set(row.mint, row.creator);
  return result;
}

export function buildTargets(tradeRows, existingSignatures = new Set()) {
  const launchCreators = buildLaunchCreatorMap(tradeRows);
  const targets = new Map();
  const add = (signature, item) => {
    if (!signature || existingSignatures.has(signature)) return;
    const current = targets.get(signature) ?? {
      signature,
      mint: item.mint,
      launch_creator_wallet: item.launch_creator_wallet,
      target_kinds: [],
      context: []
    };
    if (!current.target_kinds.includes(item.kind)) current.target_kinds.push(item.kind);
    current.context.push(item.context);
    targets.set(signature, current);
  };

  const byMint = new Map();
  for (const row of tradeRows) {
    if (!row.mint || !row.creator) continue;
    const list = byMint.get(String(row.mint)) ?? [];
    list.push(row);
    byMint.set(String(row.mint), list);
  }
  for (const [mint, rows] of byMint) {
    const launchCreator = launchCreators.get(mint);
    if (!launchCreator) continue;
    const ordered = rows.map((row, index) => ({ row, index })).sort((a, b) =>
      (Number(a.row.slot ?? Number.MAX_SAFE_INTEGER) - Number(b.row.slot ?? Number.MAX_SAFE_INTEGER))
      || (a.index - b.index)
    );
    let changed = false;
    for (const { row } of ordered) {
      if (!changed && String(row.creator) !== launchCreator) {
        changed = true;
        add(row.signature, {
          kind: "creator_field_transition_first_event",
          mint,
          launch_creator_wallet: launchCreator,
          context: { slot: row.slot ?? null, new_creator_field: String(row.creator) }
        });
      }
    }
  }

  for (const row of tradeRows) {
    const launchCreator = launchCreators.get(String(row.mint));
    if (!launchCreator || row.is_buy || !row.user || String(row.user) !== launchCreator) continue;
    if (String(row.creator ?? "") === launchCreator) continue;
    add(row.signature, {
      kind: "launch_creator_mismatch_sell",
      mint: String(row.mint),
      launch_creator_wallet: launchCreator,
      context: {
        slot: row.slot ?? null,
        row_creator_field: row.creator ?? null,
        sol_amount_lamports: Number(row.sol_amount ?? 0)
      }
    });
  }
  return [...targets.values()];
}

export function inspectTransaction(result, target) {
  if (!result) return {
    status: "not_found",
    fee_payer: null,
    launch_creator_is_fee_payer: false,
    launch_creator_is_signer: false,
    signer_count: 0,
    creator_update_log_matches: [],
    instruction_program_ids: []
  };
  const accountKeys = result.transaction?.message?.accountKeys ?? [];
  const normalized = accountKeys.map((key) =>
    typeof key === "string" ? { pubkey: key, signer: null } : key
  );
  const wallet = target.launch_creator_wallet;
  const feePayer = normalized[0]?.pubkey ?? null;
  const signers = normalized.filter((key) => key?.signer === true).map((key) => String(key.pubkey));
  const logs = result.meta?.logMessages ?? [];
  const updatePattern = /Instruction:.*(?:SetCreator|SetMetaplexCreator|AdminSetCreator|MigrateBondingCurveCreator)/i;
  const instructionProgramIds = (result.transaction?.message?.instructions ?? [])
    .map((ix) => ix.programId ?? null).filter(Boolean);
  return {
    status: result.meta?.err == null ? "success" : "failed",
    slot: result.slot ?? null,
    fee_payer: feePayer,
    launch_creator_is_fee_payer: Boolean(feePayer && feePayer === wallet),
    launch_creator_is_signer: signers.includes(wallet),
    signer_count: signers.length,
    creator_update_log_matches: logs.filter((line) => updatePattern.test(line)),
    instruction_program_ids: [...new Set(instructionProgramIds)],
    logs
  };
}

let lastRpcRequestAt = 0;

async function rpcGetTransaction(endpoint, signature, commitment) {
  const elapsed = Date.now() - lastRpcRequestAt;
  if (elapsed < 1000) await new Promise((resolve) => setTimeout(resolve, 1000 - elapsed));
  lastRpcRequestAt = Date.now();
  const response = await fetch(endpoint, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({
      jsonrpc: "2.0",
      id: signature,
      method: "getTransaction",
      params: [signature, {
        encoding: "jsonParsed",
        commitment,
        maxSupportedTransactionVersion: 1
      }]
    }),
    signal: AbortSignal.timeout(30000)
  });
  const body = await response.json();
  if (!response.ok || body.error) {
    const message = body.error?.message ?? `HTTP ${response.status}`;
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }
  return body.result ?? null;
}

async function fetchOne(endpoint, target) {
  let lastError = null;
  for (let attempt = 0; attempt < 5; attempt += 1) {
    try {
      let result = await rpcGetTransaction(endpoint, target.signature, "finalized");
      let commitment = "finalized";
      if (!result) {
        result = await rpcGetTransaction(endpoint, target.signature, "confirmed");
        commitment = "confirmed";
      }
      return {
        signature: target.signature,
        target,
        requested_commitment: commitment,
        inspection: inspectTransaction(result, target),
        transaction: result
      };
    } catch (error) {
      lastError = error;
      if (attempt === 4) break;
      const retryable = error.status === 429 || error.status >= 500 || !error.status;
      if (!retryable) break;
      await new Promise((resolve) => setTimeout(resolve, Math.min(1000 * (2 ** attempt), 12000)));
    }
  }
  return {
    signature: target.signature,
    target,
    requested_commitment: null,
    inspection: { status: "rpc_error", error: lastError?.message ?? "unknown error" },
    transaction: null
  };
}

async function mapLimit(items, limit, fn) {
  const output = new Array(items.length);
  let next = 0;
  await Promise.all(Array.from({ length: Math.min(limit, items.length) }, async () => {
    while (true) {
      const index = next++;
      if (index >= items.length) return;
      output[index] = await fn(items[index]);
    }
  }));
  return output;
}

async function main() {
  const args = new Map();
  for (let i = 2; i < process.argv.length; i += 2) args.set(process.argv[i], process.argv[i + 1]);
  const tradePath = args.get("--trade-events");
  const rawPath = args.get("--raw-transactions");
  const outputPath = args.get("--output-jsonl");
  const summaryPath = args.get("--summary");
  const priorTargetedPath = args.get("--prior-targeted");
  const apiKey = process.env.HELIUS_API_KEY;
  if (!tradePath || !rawPath || !outputPath || !summaryPath || !apiKey) {
    throw new Error("Required: --trade-events, --raw-transactions, --output-jsonl, --summary and HELIUS_API_KEY");
  }
  const [tradeRows, rawRows, priorRows] = await Promise.all([
    readJsonl(tradePath), readJsonl(rawPath),
    priorTargetedPath ? readJsonl(priorTargetedPath) : Promise.resolve([])
  ]);
  const existing = new Set(rawRows.map((row) => row.signature).filter(Boolean));
  const targets = buildTargets(tradeRows, existing);
  const reusableBySignature = new Map(priorRows
    .filter((row) => ["success", "failed"].includes(row.inspection?.status))
    .map((row) => [row.signature, row]));
  const reusable = targets
    .map((target) => reusableBySignature.get(target.signature))
    .filter(Boolean);
  const reusableSignatures = new Set(reusable.map((row) => row.signature));
  const pending = targets.filter((target) => !reusableSignatures.has(target.signature));
  const endpoint = "https://mainnet.helius-rpc.com/?api-key=" + encodeURIComponent(apiKey);
  const fetched = await mapLimit(pending, 4, (target) => fetchOne(endpoint, target));
  const results = [...reusable, ...fetched];
  await fs.writeFile(outputPath, results.map((row) => JSON.stringify(row)).join("\n") + "\n");
  const mismatch = results.filter((row) => row.target.target_kinds.includes("launch_creator_mismatch_sell"));
  const transitions = results.filter((row) => row.target.target_kinds.includes("creator_field_transition_first_event"));
  const fetchedMismatch = mismatch.filter((row) => row.inspection.status === "success");
  const summary = {
    research_only: true,
    target_signature_count: targets.length,
    requested_now_count: pending.length,
    reused_prior_transaction_count: reusable.length,
    mismatch_sell_signature_count: mismatch.length,
    transition_first_event_signature_count: transitions.length,
    fetched_transaction_count: results.filter((row) => ["success", "failed"].includes(row.inspection.status)).length,
    not_found_count: results.filter((row) => row.inspection.status === "not_found").length,
    rpc_error_count: results.filter((row) => row.inspection.status === "rpc_error").length,
    rpc_error_messages: Object.fromEntries(
      [...results.filter((row) => row.inspection.status === "rpc_error")
        .reduce((counts, row) => {
          const message = row.inspection.error ?? "unknown";
          counts.set(message, (counts.get(message) ?? 0) + 1);
          return counts;
        }, new Map()).entries()]
    ),
    mismatch_sell_transactions_fetched: fetchedMismatch.length,
    mismatch_launch_creator_fee_payer_matches: fetchedMismatch.filter((row) => row.inspection.launch_creator_is_fee_payer).length,
    mismatch_launch_creator_signer_matches: fetchedMismatch.filter((row) => row.inspection.launch_creator_is_signer).length,
    transition_transactions_with_creator_update_logs: transitions.filter((row) =>
      row.inspection.creator_update_log_matches?.length > 0).length,
    transition_transactions_not_found: transitions.filter((row) => row.inspection.status === "not_found").length
  };
  await fs.writeFile(summaryPath, JSON.stringify(summary, null, 2) + "\n");
  console.log(JSON.stringify(summary, null, 2));
  if (summary.rpc_error_count === targets.length && targets.length > 0) process.exitCode = 1;
}

if (process.argv[1]?.endsWith("fetch_session5_creator_transition_transactions.mjs")) {
  main().catch((error) => {
    console.error(error);
    process.exitCode = 1;
  });
}
