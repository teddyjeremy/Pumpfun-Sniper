#!/usr/bin/env python3
"""Capture one official PumpSwap example pool and linked accounts in one RPC call.
This bounded batch is intentionally independent of the Run13 launch fixture batch.
It also includes the curve PDA derived from the documented Pump.fun seed tuple.

Hard limits: one getMultipleAccounts request, six known accounts, no retries,
pagination, transaction scans or key rotation. Source addresses are taken from
Pump.fun's published PumpSwap program documentation.
"""
import base64
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from solders.pubkey import Pubkey
from pathlib import Path

PUMPSWAP_PROGRAM = "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA"
PUMP_PROGRAM = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
BASE_MINT = "7LSsEoJGhLeZzGvDofTdNg7M3JttxQqGWNLo6vWMpump"
POOL_ADDRESS = "GseMAnNDvntR5uFePZ51yZBXzNSn7GdFPkfHwfr6d77J"
FIXTURE = [
    {
        "address": "GseMAnNDvntR5uFePZ51yZBXzNSn7GdFPkfHwfr6d77J",
        "roles": [{"role": "pumpswap_pool"}],
    },
    {
        "address": "CURVE_PDA_PLACEHOLDER",
        "roles": [{"role": "bonding_curve", "mint": BASE_MINT}],
    },
    {
        "address": "6dpnPD6UWDw5hbJEuPQwnCCMba1JYwHANKuL6GQ6otAH",
        "roles": [{"role": "lp_mint", "mint": "6dpnPD6UWDw5hbJEuPQwnCCMba1JYwHANKuL6GQ6otAH"}],
    },
    {
        "address": "5jMpkf4JF4noHftLgNKyPNh6roVfPSGSjuEk3U4eLKRa",
        "roles": [{"role": "pool_base_vault"}],
    },
    {
        "address": "43DVcZR4kQFjh4Xm2i3DcneRxNjZp7HMud8yDrJWrDr8",
        "roles": [{"role": "pool_quote_vault"}],
    },
    {
        "address": "7LSsEoJGhLeZzGvDofTdNg7M3JttxQqGWNLo6vWMpump",
        "roles": [{"role": "base_mint", "mint": "7LSsEoJGhLeZzGvDofTdNg7M3JttxQqGWNLo6vWMpump"}],
    },
    {
        "address": "So11111111111111111111111111111111111111112",
        "roles": [{"role": "quote_mint", "mint": "So11111111111111111111111111111111111111112"}],
    },
]
MAX_RPC_REQUESTS = 1
MAX_ACCOUNTS = 7
SOURCE_DOC = "https://github.com/pump-fun/pump-public-docs/blob/main/docs/PUMP_SWAP_README.md"


def main():
    api_key = os.environ.get("HELIUS_API_KEY")
    if not api_key:
        raise RuntimeError("HELIUS_API_KEY is not configured; no RPC request was made")
    mint = Pubkey.from_string(BASE_MINT)
    pump_program = Pubkey.from_string(PUMP_PROGRAM)
    curve_pda, _bump = Pubkey.find_program_address([b"bonding-curve", bytes(mint)], pump_program)
    fixture = [dict(item) for item in FIXTURE]
    for item in fixture:
        if item["address"] == "CURVE_PDA_PLACEHOLDER":
            item["address"] = str(curve_pda)
    pubkeys = [item["address"] for item in fixture]
    if len(pubkeys) != MAX_ACCOUNTS or len(set(pubkeys)) != MAX_ACCOUNTS:
        raise RuntimeError("PumpSwap linked fixture account list failed its fixed seven-account budget")
    request_body = {
        "jsonrpc": "2.0",
        "id": "pumpswap-fixture-v1",
        "method": "getMultipleAccounts",
        "params": [pubkeys, {"encoding": "base64", "commitment": "finalized"}],
    }
    request = urllib.request.Request(
        "https://mainnet.helius-rpc.com/?api-key=" + api_key,
        data=json.dumps(request_body).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "Pumpfun-Sniper-PumpSwap-Fixture/1"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            payload = json.loads(response.read())
            http_status = response.status
    except Exception as exc:
        raise RuntimeError(f"Helius RPC request failed ({type(exc).__name__}); key redacted") from None
    if "error" in payload:
        raise RuntimeError("Helius returned a JSON-RPC error; details omitted from public logs")
    result = payload.get("result", {})
    values, context = result.get("value"), result.get("context")
    if not isinstance(values, list) or len(values) != MAX_ACCOUNTS or not isinstance(context, dict):
        raise RuntimeError("Unexpected getMultipleAccounts response shape")
    accounts = []
    for item, value in zip(fixture, values):
        accounts.append({
            "address": item["address"],
            "roles": item["roles"],
            "account": value,
        })
    snapshot = {
        "schema_version": "pumpfun-pumpswap-fixture-v1",
        "capture_kind": "current_state_not_historical_state",
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "provider": "Helius Mainnet RPC",
        "method": "getMultipleAccounts",
        "commitment": "finalized",
        "http_status": http_status,
        "context": context,
        "source_documentation": SOURCE_DOC,
        "request_budget": {
            "rpc_requests_max": MAX_RPC_REQUESTS,
            "rpc_requests_used": 1,
            "accounts_max": MAX_ACCOUNTS,
            "accounts_requested": len(accounts),
            "derived_bonding_curve": str(curve_pda),
            "retry_count": 0,
            "key_rotation": False,
        },
        "accounts": accounts,
        "warning": (
            "Official documentation example pool and its derived Pump.fun bonding curve; present-day state only. "
            "Pool::lp_supply is not current LP mint supply and does not alone prove burn or lock disposition."
        ),
    }
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "pumpswap-fixtures/raw_pumpswap_snapshot.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(snapshot, indent=2) + "\n")
    print(json.dumps({
        "status": "captured",
        "rpc_requests_used": 1,
        "accounts": len(accounts),
        "context_slot": context.get("slot"),
        "pool_account_present": accounts[0]["account"] is not None,
        "output": str(out),
    }))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
