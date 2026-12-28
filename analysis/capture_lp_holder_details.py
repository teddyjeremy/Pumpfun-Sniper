#!/usr/bin/env python3
"""Fetch full LP token-account bytes plus its authority and mint in one RPC call.
This batch follows the one-request LP-mint account enumeration.

This follows the one-request getProgramAccounts enumeration. The account list is
fixed from that scan; this request does not enumerate or paginate.
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

TOKEN_2022_PROGRAM = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
LP_MINT = "6dpnPD6UWDw5hbJEuPQwnCCMba1JYwHANKuL6GQ6otAH"
AUTHORITY = "6CZgQJMuaWmwS4GehwFTVDkTSYodBbTHEUDCxvJQyD3u"
POOL = "GseMAnNDvntR5uFePZ51yZBXzNSn7GdFPkfHwfr6d77J"
TOKEN_ACCOUNTS = [
    "727mxvo5vjs9iZNoC2CpUxqC4Kdgipv4RnCu5bzKFkr1",
    "BFMHgnfMvKTzLoFZ6SsQV3HtDVAKu1MXmvGAw7RKdt6Y",
    "DMnguEibWMTkeLwWW2xef7pAmbwMPfxTSy2BrBddqwm2",
    "ELsZUahaKiaF7EDYHfqYqSKiRMbgVBCcMbhjExJ8uBRy",
    "GSFCnhyZNdtnMvh1jvs9xyPrSi2UdFRQCtuHtwZja2UH",
]
MAX_RPC_REQUESTS = 1
FIXTURE = [
    *[{"address": a, "roles": [{"role": "token_account"}]} for a in TOKEN_ACCOUNTS],
    {"address": AUTHORITY, "roles": [{"role": "authority_account"}]},
    {"address": LP_MINT, "roles": [{"role": "lp_mint", "mint": LP_MINT}]},
]


def main():
    api_key = os.environ.get("HELIUS_API_KEY")
    if not api_key:
        raise RuntimeError("HELIUS_API_KEY is not configured; no RPC request was made")
    pubkeys = [x["address"] for x in FIXTURE]
    if len(pubkeys) != 7 or len(set(pubkeys)) != 7:
        raise RuntimeError("LP detail fixture must contain exactly seven unique accounts")
    body = {
        "jsonrpc": "2.0",
        "id": "pumpswap-lp-details-v1",
        "method": "getMultipleAccounts",
        "params": [pubkeys, {"encoding": "base64", "commitment": "finalized"}],
    }
    request = urllib.request.Request(
        "https://mainnet.helius-rpc.com/?api-key=" + api_key,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "Pumpfun-Sniper-LP-Details/1"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read())
            http_status = response.status
    except Exception as exc:
        raise RuntimeError(f"Helius LP detail read failed ({type(exc).__name__}); key redacted") from None
    if "error" in payload:
        raise RuntimeError("Helius returned a JSON-RPC error; response details omitted")
    result = payload.get("result", {})
    values, context = result.get("value"), result.get("context")
    if not isinstance(values, list) or len(values) != len(FIXTURE) or not isinstance(context, dict):
        raise RuntimeError("Unexpected getMultipleAccounts response shape")
    accounts = []
    for item, value in zip(FIXTURE, values):
        accounts.append({"address": item["address"], "roles": item["roles"], "account": value})
    snapshot = {
        "schema_version": "pumpfun-lp-holder-detail-snapshot-v1",
        "capture_kind": "current_state_not_historical_state",
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "provider": "Helius Mainnet RPC",
        "method": "getMultipleAccounts",
        "commitment": "finalized",
        "http_status": http_status,
        "context": context,
        "pool": POOL,
        "lp_mint": LP_MINT,
        "authority": AUTHORITY,
        "request_budget": {
            "rpc_requests_max": MAX_RPC_REQUESTS,
            "rpc_requests_used": 1,
            "accounts_max": 7,
            "accounts_requested": len(accounts),
            "retry_count": 0,
            "key_rotation": False,
        },
        "accounts": accounts,
        "warning": (
            "Current state only. Full token-account extension bytes are retained. "
            "Authority account owner/program metadata alone does not establish beneficial ownership or locker semantics."
        ),
    }
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "lp-holder-details/raw_lp_details.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(snapshot, indent=2) + "\n")
    print(json.dumps({
        "status": "captured",
        "rpc_requests_used": 1,
        "accounts": len(accounts),
        "context_slot": context.get("slot"),
        "output": str(out),
    }))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
