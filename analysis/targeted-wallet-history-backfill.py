#!/usr/bin/env python3
"""Bounded Helius getTransactionsForAddress backfill for selected wallet cohorts.

Stores full raw transaction/meta records. It does not infer ownership or classify
funding. Slot ranges and per-wallet page limits are explicit in the target file.
"""
import argparse
import datetime as dt
import json
import os
import time
import urllib.error
import urllib.request
from collections import defaultdict


RPC_URL = "https://mainnet.helius-rpc.com/?api-key={api_key}"


def utc_now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def request_page(api_key, address, options, retries=5):
    url = RPC_URL.format(api_key=api_key)
    payload = {
        "jsonrpc": "2.0",
        "id": "targeted-wallet-backfill",
        "method": "getTransactionsForAddress",
        "params": [address, options],
    }
    body = json.dumps(payload).encode("utf-8")
    for attempt in range(retries):
        req = urllib.request.Request(
            url, data=body,
            headers={"Content-Type": "application/json", "User-Agent": "Pumpfun-Sniper-Research/1.0"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=45) as response:
                data = json.loads(response.read().decode("utf-8"))
            if data.get("error"):
                error = data["error"]
                message = str(error.get("message", error))
                retryable = any(s in message.lower() for s in ("rate limit", "too many", "429", "temporarily unavailable"))
                if retryable and attempt + 1 < retries:
                    time.sleep(min(30, 2 ** attempt))
                    continue
                raise RuntimeError(f"Helius JSON-RPC error: {message}")
            return data.get("result") or {}
        except urllib.error.HTTPError as exc:
            if exc.code in {429, 500, 502, 503, 504} and attempt + 1 < retries:
                time.sleep(min(30, 2 ** attempt))
                continue
            detail = exc.read().decode("utf-8", errors="replace")[:1000]
            raise RuntimeError(f"Helius HTTP {exc.code}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt + 1 < retries:
                time.sleep(min(30, 2 ** attempt))
                continue
            raise RuntimeError(f"Helius request failed after retries: {exc}") from exc
    raise RuntimeError("Helius request exhausted retries")


def transaction_signature(row):
    tx = row.get("transaction") or {}
    signatures = tx.get("signatures") or []
    return row.get("signature") or (signatures[0] if signatures else None)


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, separators=(",", ":")) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--targets", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--api-key-env", default="HELIUS_API_KEY")
    args = ap.parse_args()

    api_key = os.environ.get(args.api_key_env)
    if not api_key:
        raise SystemExit(f"Missing API key environment variable: {args.api_key_env}")
    with open(args.targets, encoding="utf-8") as f:
        config = json.load(f)

    page_limit = min(1000, max(1, int(config.get("page_limit", 1000))))
    max_pages = max(1, int(config.get("max_pages_per_wallet", 3)))
    sort_order = config.get("sort_order", "desc")
    if sort_order not in {"asc", "desc"}:
        raise SystemExit("sort_order must be asc or desc")
    targets = config.get("targets") or []
    if not targets:
        raise SystemExit("Target list is empty")

    os.makedirs(args.output_dir, exist_ok=True)
    transactions = {}
    target_summaries = []
    errors = []
    api_requests = 0
    duplicate_matches = 0

    for target in targets:
        address = target.get("address")
        if not address:
            errors.append({"target": target, "error": "missing address"})
            continue
        slot_gte = int(target["slot_gte"])
        slot_lte = int(target["slot_lte"])
        if slot_gte > slot_lte:
            errors.append({"address": address, "error": "slot_gte exceeds slot_lte"})
            continue

        pagination_token = None
        pages = 0
        returned = 0
        min_slot = None
        max_slot = None
        wallet_signatures = set()
        page_error = None
        auth_failed = False

        while pages < max_pages:
            options = {
                "transactionDetails": "full",
                "sortOrder": sort_order,
                "limit": page_limit,
                "commitment": "finalized",
                "filters": {
                    "slot": {"gte": slot_gte, "lte": slot_lte},
                    "status": "succeeded",
                    "tokenAccounts": "all",
                },
            }
            if pagination_token:
                options["paginationToken"] = pagination_token
            api_requests += 1
            try:
                result = request_page(api_key, address, options)
            except Exception as exc:
                page_error = str(exc)
                errors.append({"address": address, "role": target.get("role"), "page": pages + 1, "error": page_error})
                auth_failed = "HTTP 401" in page_error or "HTTP 403" in page_error
                break

            pages += 1
            data = result.get("data") or []
            for row in data:
                signature = transaction_signature(row)
                if not signature:
                    continue
                wallet_signatures.add(signature)
                slot = row.get("slot")
                if isinstance(slot, int):
                    min_slot = slot if min_slot is None else min(min_slot, slot)
                    max_slot = slot if max_slot is None else max(max_slot, slot)
                existing = transactions.get(signature)
                query_meta = {
                    "address": address,
                    "role": target.get("role"),
                    "requested_slot_gte": slot_gte,
                    "requested_slot_lte": slot_lte,
                }
                if existing is None:
                    transactions[signature] = {
                        "signature": signature,
                        "slot": slot,
                        "transaction_index": row.get("transactionIndex"),
                        "block_time": row.get("blockTime"),
                        "queried_wallets": [address],
                        "query_roles": [target.get("role")],
                        "query_windows": [query_meta],
                        "fetched_at": utc_now(),
                        "source_method": "getTransactionsForAddress",
                        "transaction_record": row,
                    }
                else:
                    duplicate_matches += 1
                    if address not in existing["queried_wallets"]:
                        existing["queried_wallets"].append(address)
                    if target.get("role") not in existing["query_roles"]:
                        existing["query_roles"].append(target.get("role"))
                    existing["query_windows"].append(query_meta)

            pagination_token = result.get("paginationToken")
            if not pagination_token or not data:
                break
            time.sleep(0.15)

        target_summaries.append({
            "address": address,
            "role": target.get("role"),
            "first_observed_slot": target.get("first_observed_slot"),
            "last_observed_slot": target.get("last_observed_slot"),
            "requested_slot_gte": slot_gte,
            "requested_slot_lte": slot_lte,
            "transactions_returned": returned + len(wallet_signatures),
            "unique_signatures": len(wallet_signatures),
            "pages": pages,
            "page_limit": page_limit,
            "truncated_by_page_limit": bool(pagination_token),
            "min_returned_slot": min_slot,
            "max_returned_slot": max_slot,
            "error": page_error,
        })
        if auth_failed:
            break

    output_rows = list(transactions.values())
    output_rows.sort(key=lambda r: (
        r.get("slot") if isinstance(r.get("slot"), int) else 2**63,
        r.get("transaction_index") if isinstance(r.get("transaction_index"), int) else 2**31,
        r["signature"],
    ))
    write_jsonl(os.path.join(args.output_dir, "targeted_wallet_transactions.jsonl"), output_rows)

    summary = {
        "source_session": config.get("source_session"),
        "source_collection_run_id": config.get("source_collection_run_id"),
        "api_method": "getTransactionsForAddress",
        "transaction_details": "full",
        "token_accounts": "all",
        "status_filter": "succeeded",
        "page_limit": page_limit,
        "max_pages_per_wallet": max_pages,
        "sort_order": sort_order,
        "target_count": len(targets),
        "api_requests": api_requests,
        "unique_transactions": len(output_rows),
        "duplicate_matches_across_wallet_queries": duplicate_matches,
        "targets": target_summaries,
        "errors": errors,
        "coverage_warning": "This is a targeted address cohort and bounded slot window, not a complete wallet history. A returned transaction proves address participation, not common ownership.",
        "created_at": utc_now(),
    }
    with open(os.path.join(args.output_dir, "targeted_wallet_backfill_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))
    if errors:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
