#!/usr/bin/env python3
"""Fetch at most 100 recent successful transactions for one LP authority.
This is a separate bounded history request, not an open-ended wallet backfill.
Concurrency is isolated by event so the push capture cannot be cancelled by PR validation.

One Helius getTransactionsForAddress request only. No pagination, retries or
key rotation. Full transaction data is retained so signer/program evidence can
be audited rather than inferred from the account's System Program owner.
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

AUTHORITY = "6CZgQJMuaWmwS4GehwFTVDkTSYodBbTHEUDCxvJQyD3u"
LP_MINT = "6dpnPD6UWDw5hbJEuPQwnCCMba1JYwHANKuL6GQ6otAH"
POOL = "GseMAnNDvntR5uFePZ51yZBXzNSn7GdFPkfHwfr6d77J"
MAX_RPC_REQUESTS = 1
MAX_TRANSACTIONS = 100


def _account_key(value):
    if isinstance(value, str):
        return value, False
    if isinstance(value, dict):
        return value.get("pubkey") or value.get("key"), bool(value.get("signer", False))
    return None, False


def summarize_history(transactions):
    signer_tx_count = 0
    authority_key_tx_count = 0
    program_counts = {}
    total_instructions = 0
    slots = []
    signatures = []
    for tx in transactions:
        signatures.append(tx.get("signature"))
        if isinstance(tx.get("slot"), int):
            slots.append(tx["slot"])
        message = (tx.get("transaction") or {}).get("message") or {}
        keys = message.get("accountKeys") or []
        normalized = [_account_key(k) for k in keys]
        if any(k == AUTHORITY for k, _ in normalized):
            authority_key_tx_count += 1
        if any(k == AUTHORITY and signer for k, signer in normalized):
            signer_tx_count += 1
        instructions = list(message.get("instructions") or [])
        meta = tx.get("meta") or {}
        for group in meta.get("innerInstructions") or []:
            instructions.extend(group.get("instructions") or [])
        total_instructions += len(instructions)
        for instruction in instructions:
            program_id = instruction.get("programId")
            if not program_id and isinstance(instruction.get("programIdIndex"), int):
                idx = instruction["programIdIndex"]
                if 0 <= idx < len(normalized):
                    program_id = normalized[idx][0]
            if program_id:
                program_counts[program_id] = program_counts.get(program_id, 0) + 1
    return {
        "transactions_returned": len(transactions),
        "authority_in_account_keys": authority_key_tx_count,
        "authority_marked_signer": signer_tx_count,
        "instruction_count_top_level_plus_inner": total_instructions,
        "top_program_ids": sorted(program_counts.items(), key=lambda x: (-x[1], x[0]))[:20],
        "oldest_returned_slot": min(slots) if slots else None,
        "newest_returned_slot": max(slots) if slots else None,
        "signatures": signatures,
        "interpretation": (
            "A transaction where the authority is marked signer proves key-based signing capability. "
            "No signer appearance in this bounded window does not prove the address is a PDA or locker."
        ),
    }


def main():
    api_key = os.environ.get("HELIUS_API_KEY")
    if not api_key:
        raise RuntimeError("HELIUS_API_KEY is not configured; no history request was made")
    body = {
        "jsonrpc": "2.0",
        "id": "pumpswap-lp-authority-history-v1",
        "method": "getTransactionsForAddress",
        "params": [
            AUTHORITY,
            {
                "transactionDetails": "full",
                "sortOrder": "desc",
                "limit": MAX_TRANSACTIONS,
                "maxSupportedTransactionVersion": 1,
                "filters": {"status": "succeeded", "tokenAccounts": "all"},
            },
        ],
    }
    request = urllib.request.Request(
        "https://mainnet.helius-rpc.com/?api-key=" + api_key,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "Pumpfun-Sniper-LP-Authority-History/1"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            payload = json.loads(response.read())
            http_status = response.status
    except Exception as exc:
        raise RuntimeError(f"Helius authority-history request failed ({type(exc).__name__}); key redacted") from None
    if "error" in payload:
        raise RuntimeError("Helius returned a JSON-RPC error; response details omitted")
    result = payload.get("result", {})
    transactions = result.get("data") if isinstance(result, dict) else None
    if not isinstance(transactions, list):
        raise RuntimeError("Unexpected getTransactionsForAddress response shape")
    if len(transactions) > MAX_TRANSACTIONS:
        raise RuntimeError("History response exceeded the 100-transaction ceiling")
    snapshot = {
        "schema_version": "pumpfun-lp-authority-history-v1",
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "provider": "Helius Mainnet RPC",
        "method": "getTransactionsForAddress",
        "authority": AUTHORITY,
        "lp_mint": LP_MINT,
        "pool": POOL,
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
        "summary": summarize_history(transactions),
        "transactions": transactions,
        "warning": (
            "Only the newest 100 successful transactions were requested. No pagination was performed. "
            "Absence of a signer record in this window is not proof of PDA status or lock semantics."
        ),
    }
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "lp-authority-history/authority_history.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(snapshot, indent=2) + "\n")
    print(json.dumps({
        "status": "captured",
        "rpc_requests_used": 1,
        "transactions_returned": len(transactions),
        "authority_signer_tx_count": snapshot["summary"]["authority_marked_signer"],
        "pagination_token_present": snapshot["pagination_token_present"],
        "output": str(out),
    }))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
