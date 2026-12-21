import fs from "node:fs";
import path from "node:path";

const sessionDir = process.argv[2];
const apiKey = process.env.HELIUS_API_KEY;
if (!sessionDir || !apiKey) {
  console.error("Usage: HELIUS_API_KEY=... node analysis/enrich-parsed-events.mjs <session-directory>");
  process.exit(1);
}

const input = path.join(sessionDir, "raw_transactions.jsonl");
if (!fs.existsSync(input)) {
  console.error("Session directory must contain raw_transactions.jsonl");
  process.exit(1);
}

const signatures = [...new Set(fs.readFileSync(input, "utf8")
  .split(/\r?\n/)
  .filter(Boolean)
  .map((line) => JSON.parse(line).signature)
  .filter(Boolean))];

const output = path.join(sessionDir, "parsed_events.jsonl");
const out = fs.createWriteStream(output, { flags: "a" });
const endpoint = "https://mainnet.helius-rpc.com/v1/parsed-events/transactions?api-key=" + encodeURIComponent(apiKey);

for (let offset = 0; offset < signatures.length; offset += 100) {
  const batch = signatures.slice(offset, offset + 100);
  let response;
  let lastError;

  for (let attempt = 0; attempt < 4; attempt += 1) {
    try {
      response = await fetch(endpoint, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ transactions: batch }),
        signal: AbortSignal.timeout(30000)
      });
      if (!response.ok) {
        const body = await response.text();
        throw new Error("Parsed Events HTTP " + response.status + ": " + body.slice(0, 500));
      }
      break;
    } catch (error) {
      lastError = error;
      if (attempt < 3) await new Promise((resolve) => setTimeout(resolve, 1000 * (attempt + 1)));
    }
  }

  if (!response?.ok) {
    out.write(JSON.stringify({
      type: "parsed_events_batch_error",
      offset,
      signatures: batch,
      error: lastError?.message ?? "Unknown Parsed Events error",
      recorded_at: new Date().toISOString()
    }) + "\n");
    continue;
  }

  const results = await response.json();
  if (!Array.isArray(results)) {
    out.write(JSON.stringify({
      type: "parsed_events_unexpected_response",
      offset,
      signatures: batch,
      response: results,
      recorded_at: new Date().toISOString()
    }) + "\n");
    continue;
  }

  for (const result of results) {
    out.write(JSON.stringify({
      type: "parsed_event",
      requested_batch_offset: offset,
      parsed_at: new Date().toISOString(),
      result
    }) + "\n");
  }

  console.log(JSON.stringify({
    parsed_signatures: Math.min(offset + batch.length, signatures.length),
    total_signatures: signatures.length
  }));
}

out.end(() => console.log(JSON.stringify({
  output,
  unique_signatures: signatures.length,
  note: "Parsed Events is supplemental; raw_transactions.jsonl remains the source of truth."
}, null, 2)));
