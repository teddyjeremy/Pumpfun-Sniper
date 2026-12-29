#!/usr/bin/env python3
"""Fetch at most the earliest 100 successful transactions for one PumpSwap pool.
This bounded query is for the documented pool/curve pair only.

One Helius getTransactionsForAddress request only. Ascending order is used to
look for pool creation/migration evidence. No pagination, retries or key rotation.
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

POOL = "GseMAnNDvntR5uFePZ51yZBXzNSn7GdFPkfHwfr6d77J"
BASE_MINT = "7LSsEoJGhLeZzGvDofTdNg7M3JttxQqGWNLo6vWMpump"
CURVE = "3MUkKMbuornHohtAtzrToSzqkj1gEEhQqYVz8sZnmQg1"
MAX_RPC_REQUESTS = 1
MAX_TRANSACTIONS = 100


def main():
    api_key = os.environ.get("HELIUS_API_KEY")
    if not api_key:
        raise RuntimeError("HELIUS_API_KEY is not configured; no pool-history request was made")
    body = {
        "jsonrpc": "2.0",
        "id": "pumpswap-pool-creation-history-v1",
        "method": "getTransactionsForAddress",
        "params": [
            POOL,
            {
                "transactionDetails": "full",
                "sortOrder": "asc",
                "limit": MAX_TRANSACTIONS,
                "maxSupportedTransactionVersion": 1,
                "filters": {"status": "succeeded", "tokenAccounts": "all"},
            },
        ],
    }
    request = urllib.request.Request(
        "https://mainnet.helius-rpc.com/?api-key=" + api_key,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "Pumpfun-Sniper-PumpSwap-Pool-History/1"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            payload = json.loads(response.read())
            http_status = response.status
    except Exception as exc:
        raise RuntimeError(f"Helius pool-history request failed ({type(exc).__name__}); key redacted") from None
    if "error" in payload:
        raise RuntimeError("Helius returned a JSON-RPC error; response details omitted")
    result = payload.get("result", {})
    transactions = result.get("data") if isinstance(result, dict) else None
    if not isinstance(transactions, list) or len(transactions) > MAX_TRANSACTIONS:
        raise RuntimeError("Unexpected pool-history response or transaction ceiling exceeded")
    snapshot = {
        "schema_version": "pumpfun-pumpswap-pool-history-v1",
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "provider": "Helius Mainnet RPC",
        "method": "getTransactionsForAddress",
        "pool": POOL,
        "base_mint": BASE_MINT,
        "derived_curve": CURVE,
        "sort_order": "asc",
        "http_status": http_status,
        "request_budget": {
            "rpc_requests_max": MAX_RPC_REQUESTS,
            "rpc_requests_used": 1,
            "transactions_max": MAX_TRANSACTIONS,
            "transactions_returned": len(transactions),
            "pagination": False,
            "retry_count": 0,
            "key_rotation": False,
        },
        "pagination_token_present": bool(result.get("paginationToken")),
        "transactions": transactions,
        "warning": (
            "Only the earliest 100 successful transactions were requested. No pagination was performed. "
            "Transaction instruction/log interpretation must be verified against program IDs and discriminators."
        ),
    }
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "pumpswap-pool-history/pool_history.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(snapshot, indent=2) + "\n")
    print(json.dumps({
        "status": "captured",
        "rpc_requests_used": 1,
        "transactions_returned": len(transactions),
        "pagination_token_present": snapshot["pagination_token_present"],
        "output": str(out),
    }))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
