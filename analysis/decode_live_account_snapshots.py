"""Decode raw live account snapshots into point-in-time security fixtures.

The output is decoder evidence only. Unknown layouts stay unknown; no safety
or profitability decision is inferred by this module.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
from pathlib import Path

from analysis.security_fixture_decoder import (
    decode_mint_account,
    decode_bonding_curve_account,
    decode_metaplex_metadata_account,
    decode_pumpswap_pool_account,
    decode_token_account,
)


def decode_row(snapshot: dict) -> dict:
    items = []
    for account_row in snapshot.get("accounts", []):
        if not isinstance(account_row, dict):
            continue
        encoded = account_row.get("data_base64")
        account = {
            "owner": account_row.get("owner"),
            "lamports": account_row.get("lamports"),
            "data": [encoded, "base64"] if isinstance(encoded, str) else None,
        }
        role = account_row.get("role", "unknown")
        address = account_row.get("address")
        mint = snapshot.get("mint")
        if account_row.get("status") != "present":
            decoded = {"status": "unknown", "reason": "account_missing"}
        elif role in {"mint", "lp_mint", "base_mint", "quote_mint"}:
            decoded = decode_mint_account(account, mint_address=mint)
        elif role == "bonding_curve":
            decoded = decode_bonding_curve_account(
                account, mint_address=mint, curve_address=address
            )
        elif role == "metaplex_metadata":
            decoded = decode_metaplex_metadata_account(
                account, mint_address=mint, metadata_address=address
            )
        elif role == "pumpswap_pool":
            decoded = decode_pumpswap_pool_account(account)
        elif role in {"pool_base_vault", "pool_quote_vault", "associated_bonding_curve"}:
            decoded = decode_token_account(account)
        else:
            decoded = {"status": "unknown", "reason": "account_role_not_decoded"}
        items.append({
            "address": address,
            "role": role,
            "status": account_row.get("status"),
            "owner": account_row.get("owner"),
            "data_sha256": account_row.get("data_sha256"),
            "decoded": decoded,
        })
    return {
        "schema_version": "pumpfun-live-security-decode-v1",
        "mint": snapshot.get("mint"),
        "snapshot_kind": snapshot.get("snapshot_kind"),
        "triggering_signature": snapshot.get("triggering_signature"),
        "triggering_slot": snapshot.get("triggering_slot"),
        "decision_slot": snapshot.get("decision_slot"),
        "rpc_context_slot": snapshot.get("rpc_context_slot"),
        "observed_at": snapshot.get("observed_at"),
        "launch_block_time_seconds": snapshot.get("launch_block_time_seconds"),
        "source_snapshot_status": snapshot.get("status"),
        "source_snapshot_reason_codes": snapshot.get("reason_codes", []),
        "items": items,
        "interpretation": "Decoded account evidence only; policy checks, point-in-time freshness, liquidity lock and sellability remain separate gates.",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshots", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    count = 0
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.snapshots.open("r", encoding="utf-8") as source, args.output.open("w", encoding="utf-8") as target:
        for line in source:
            if not line.strip():
                continue
            row = json.loads(line)
            target.write(json.dumps(decode_row(row), separators=(",", ":")) + "\n")
            count += 1
    print(json.dumps({"snapshots_decoded": count, "output": str(args.output)}))


if __name__ == "__main__":
    main()
