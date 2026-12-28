#!/usr/bin/env python3
"""Enumerate Token-2022 token accounts for the documented PumpSwap LP mint.
This one-request batch follows the separately captured pool/curve linkage.

Hard limit: one getProgramAccounts RPC request, one LP mint, finalized
commitment, no retries or key rotation. A 165-byte data slice returns the common
token-account base; original account space is retained so extension-bearing
accounts remain explicitly partial.
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

TOKEN_2022_PROGRAM = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
LP_MINT = "6dpnPD6UWDw5hbJEuPQwnCCMba1JYwHANKuL6GQ6otAH"
POOL_ADDRESS = "GseMAnNDvntR5uFePZ51yZBXzNSn7GdFPkfHwfr6d77J"
MAX_RPC_REQUESTS = 1
MAX_ACCOUNTS = 1000


def main():
    api_key = os.environ.get("HELIUS_API_KEY")
    if not api_key:
        raise RuntimeError("HELIUS_API_KEY is not configured; no RPC request was made")
    body = {
        "jsonrpc": "2.0",
        "id": "pumpswap-lp-holders-v1",
        "method": "getProgramAccounts",
        "params": [
            TOKEN_2022_PROGRAM,
            {
                "encoding": "base64",
                "commitment": "finalized",
                "withContext": True,
                "filters": [{"memcmp": {"offset": 0, "bytes": LP_MINT}}],
                "dataSlice": {"offset": 0, "length": 165},
            },
        ],
    }
    request = urllib.request.Request(
        "https://mainnet.helius-rpc.com/?api-key=" + api_key,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "Pumpfun-Sniper-LP-Holders/1"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=40) as response:
            payload = json.loads(response.read())
            http_status = response.status
    except Exception as exc:
        raise RuntimeError(f"Helius LP-account scan failed ({type(exc).__name__}); key redacted") from None
    if "error" in payload:
        raise RuntimeError("Helius returned a JSON-RPC error; response details omitted from logs")
    result = payload.get("result", {})
    context, values = result.get("context"), result.get("value")
    if not isinstance(context, dict) or not isinstance(values, list):
        raise RuntimeError("Unexpected getProgramAccounts response shape")
    if len(values) > MAX_ACCOUNTS:
        raise RuntimeError("LP-account result exceeded the 1000-account safety ceiling; no pagination attempted")
    accounts = []
    for row in values:
        account = row.get("account")
        if not isinstance(account, dict):
            raise RuntimeError("Malformed token-account result")
        accounts.append({
            "address": row.get("pubkey"),
            "roles": [{"role": "token_account"}],
            "account": account,
        })
    snapshot = {
        "schema_version": "pumpfun-lp-holder-snapshot-v1",
        "capture_kind": "current_state_not_historical_state",
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "provider": "Helius Mainnet RPC",
        "method": "getProgramAccounts",
        "commitment": "finalized",
        "http_status": http_status,
        "context": context,
        "filter": {
            "program_id": TOKEN_2022_PROGRAM,
            "memcmp_offset": 0,
            "mint": LP_MINT,
            "data_slice": {"offset": 0, "length": 165},
            "pool": POOL_ADDRESS,
        },
        "request_budget": {
            "rpc_requests_max": MAX_RPC_REQUESTS,
            "rpc_requests_used": 1,
            "accounts_max": MAX_ACCOUNTS,
            "accounts_returned": len(accounts),
            "pagination": False,
            "retry_count": 0,
            "key_rotation": False,
        },
        "accounts": accounts,
        "warning": (
            "The 165-byte slice captures token-account mint/authority/amount/state only. "
            "Original account space is retained; Token-2022 extensions, if present, remain unknown. "
            "Account authority is not proof of beneficial ownership or locker semantics."
        ),
    }
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "lp-holder-fixtures/raw_lp_accounts.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(snapshot, indent=2) + "\n")
    print(json.dumps({
        "status": "captured",
        "rpc_requests_used": 1,
        "accounts_returned": len(accounts),
        "context_slot": context.get("slot"),
        "output": str(out),
    }))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
