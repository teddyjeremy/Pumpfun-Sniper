import { spawn } from "node:child_process";
import path from "node:path";

export function capturePumpSdkQuote({ mint, buyLamports, apiKey, timeoutMs = 2500 }) {
  return new Promise((resolve) => {
    if (!mint || !apiKey || !Number.isSafeInteger(buyLamports) || buyLamports <= 0) {
      resolve({ status: "unknown", reason: "mint_rpc_key_or_positive_buy_size_missing" });
      return;
    }
    const script = path.resolve("tools/pump-sdk-quote-harness/quote.mjs");
    const rpcUrl = "https://mainnet.helius-rpc.com/?api-key=" + encodeURIComponent(apiKey);
    const child = spawn(process.execPath, [script, "--mint", mint, "--buy-lamports", String(buyLamports)], {
      cwd: process.cwd(),
      env: { ...process.env, SOLANA_RPC_URL: rpcUrl },
      stdio: ["ignore", "pipe", "pipe"],
    });
    let stdout = "";
    let stderr = "";
    let settled = false;
    const finish = (value) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      resolve(value);
    };
    const timer = setTimeout(() => {
      child.kill("SIGKILL");
      finish({ status: "unknown", reason: "official_sdk_quote_timeout", timeout_ms: timeoutMs });
    }, timeoutMs);
    child.stdout.setEncoding("utf8");
    child.stderr.setEncoding("utf8");
    child.stdout.on("data", chunk => { stdout += chunk; });
    child.stderr.on("data", chunk => { stderr += chunk; });
    child.on("error", error => finish({ status: "unknown", reason: "official_sdk_quote_process_error", detail: error.message }));
    child.on("close", code => {
      if (code !== 0) {
        finish({ status: "unknown", reason: "official_sdk_quote_failed", exit_code: code,
          detail: stderr.slice(-2000), observed_at: new Date().toISOString() });
        return;
      }
      try {
        const observation = JSON.parse(stdout);
        finish({ ...observation, capture_status: "observed" });
      } catch {
        finish({ status: "unknown", reason: "official_sdk_quote_invalid_json",
          detail: stdout.slice(-2000), observed_at: new Date().toISOString() });
      }
    });
  });
}
