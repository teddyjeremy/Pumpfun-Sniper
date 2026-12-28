#!/usr/bin/env python3
"""Capture one bounded current-state security fixture snapshot from Helius.

Hard limits: exactly one JSON-RPC request; at most eight mints and sixteen
accounts (mint + bonding curve). No retries, pagination, key rotation or
transaction-history calls. The response preserves raw account bytes.
"""
import argparse
import base64
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

# Direct script execution sets sys.path[0] to analysis/, not the repository root.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from analysis.security_fixture_decoder import derive_metaplex_metadata_pda

TOKEN_LEGACY = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
TOKEN_2022 = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
BASE58 = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")
MAX_MINTS = 8
MAX_ACCOUNTS = 17
MAX_RPC_REQUESTS = 1


def load_launches(path):
    rows = []
    with Path(path).open() as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid launches JSONL line {line_number}") from exc
            if row.get("mayhem_mode") is not False:
                continue
            mint, curve = row.get("mint"), row.get("bonding_curve")
            if not isinstance(mint, str) or not BASE58.fullmatch(mint):
                continue
            if not isinstance(curve, str) or not BASE58.fullmatch(curve):
                continue
            accounts = row.get("create_instruction_accounts") or []
            token_program = next(
                (a.get("pubkey") for a in accounts
                 if isinstance(a, dict) and a.get("name") == "token_program"),
                None,
            )
            if token_program not in {TOKEN_LEGACY, TOKEN_2022}:
                continue
            rows.append({
                "mint": mint,
                "bonding_curve": curve,
                "token_program_from_create_instruction": token_program,
                "create_instruction_name": row.get("create_instruction_name"),
                "launch_slot": row.get("slot"),
                "launch_received_at": row.get("notification_received_at"),
                "launch_signature": row.get("signature"),
            })
    rows.sort(key=lambda r: (r["launch_slot"] is None, r["launch_slot"] or 0, r["mint"]))
    return rows


def select_fixture_mints(rows):
    legacy = [r for r in rows if r["token_program_from_create_instruction"] == TOKEN_LEGACY]
    token2022 = [r for r in rows if r["token_program_from_create_instruction"] == TOKEN_2022]
    if not legacy or len(token2022) < MAX_MINTS - 1:
        raise ValueError("Run13 archive lacks the required legacy SPL + Token-2022 fixture mix")
    # Keep the sole/earliest legacy fixture and seven evenly spaced Token-2022
    # examples. Selection is deterministic and independent of outcome labels.
    chosen_legacy = legacy[0]
    if len(token2022) == MAX_MINTS - 1:
        chosen_2022 = token2022
    else:
        n = len(token2022)
        indices = [round(i * (n - 1) / (MAX_MINTS - 2)) for i in range(MAX_MINTS - 1)]
        chosen_2022 = [token2022[i] for i in indices]
    chosen = [chosen_legacy, *chosen_2022]
    if len({r["mint"] for r in chosen}) != MAX_MINTS:
        raise ValueError("Fixture selection did not produce eight unique mints")
    return chosen


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--launches", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    api_key = os.environ.get("HELIUS_API_KEY")
    if not api_key:
        raise RuntimeError("HELIUS_API_KEY is not configured; no RPC request was made")

    selected = select_fixture_mints(load_launches(args.launches))
    account_roles = {}
    for row in selected:
        account_roles.setdefault(row["mint"], []).append({"mint": row["mint"], "role": "mint"})
        account_roles.setdefault(row["bonding_curve"], []).append(
            {"mint": row["mint"], "role": "bonding_curve"}
        )
        if row["token_program_from_create_instruction"] == TOKEN_LEGACY:
            metadata_pda = derive_metaplex_metadata_pda(row["mint"])["address"]
            row["metaplex_metadata"] = metadata_pda
            account_roles.setdefault(metadata_pda, []).append(
                {"mint": row["mint"], "role": "metaplex_metadata"}
            )
    pubkeys = list(account_roles)
    if len(pubkeys) > MAX_ACCOUNTS:
        raise RuntimeError("Internal account budget exceeded")

    request_body = {
        "jsonrpc": "2.0",
        "id": "security-fixture-v1",
        "method": "getMultipleAccounts",
        "params": [pubkeys, {"encoding": "base64", "commitment": "finalized"}],
    }
    request = urllib.request.Request(
        "https://mainnet.helius-rpc.com/?api-key=" + api_key,
        data=json.dumps(request_body).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "Pumpfun-Sniper-Security-Fixture/1"},
        method="POST",
    )
    # One attempt only. No retries: the hard request budget is one.
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            payload = json.loads(response.read())
            http_status = response.status
    except Exception as exc:
        # Do not echo the exception: URL exceptions can contain the API key.
        raise RuntimeError(f"Helius RPC request failed ({type(exc).__name__}); key redacted") from None

    if "error" in payload:
        raise RuntimeError("Helius returned a JSON-RPC error; response details retained only in the failed-run logs")
    values = payload.get("result", {}).get("value")
    context = payload.get("result", {}).get("context")
    if not isinstance(values, list) or len(values) != len(pubkeys) or not isinstance(context, dict):
        raise RuntimeError("Unexpected getMultipleAccounts response shape")

    accounts = []
    for pubkey, value in zip(pubkeys, values):
        accounts.append({
            "address": pubkey,
            "roles": account_roles[pubkey],
            "account": value,
        })

    result = {
        "schema_version": "pumpfun-security-fixture-snapshot-v1",
        "capture_kind": "current_state_not_historical_state",
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "provider": "Helius Mainnet RPC",
        "method": "getMultipleAccounts",
        "commitment": "finalized",
        "http_status": http_status,
        "context": context,
        "request_budget": {
            "rpc_requests_max": MAX_RPC_REQUESTS,
            "rpc_requests_used": 1,
            "mints_max": MAX_MINTS,
            "mints_selected": len(selected),
            "accounts_max": MAX_ACCOUNTS,
            "accounts_requested": len(pubkeys),
            "retry_count": 0,
            "key_rotation": False,
        },
        "selection": selected,
        "accounts": accounts,
        "warning": (
            "This is a present-day finalized snapshot. It cannot prove historical state at launch. "
            "It does not establish security pass/fail, metadata authority, LP burn/lock, or sellability."
        ),
    }
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({
        "status": "captured",
        "rpc_requests_used": 1,
        "mints": len(selected),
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
