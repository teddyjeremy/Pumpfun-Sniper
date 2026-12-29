"""Build source-attributed security evidence records from decoded snapshots.

Migration may be derived only from the pinned Pump state-transition semantics
and a complete, PDA-verified curve snapshot. Pool disposition and sellability
are never inferred from missing accounts or curve state.
"""
from analysis.security_evidence_contract import evaluate_record
from analysis.security_fixture_decoder import decode_snapshot, PUMP_PROGRAM
from analysis.security_policy_v1 import POLICY_VERSION, evaluate_security_facts, verify_curve_migration_state

SCHEMA_VERSION = "pumpfun-security-evidence-v1"
DECODER_VERSION = "pumpfun-security-decoder-v1"


def _find_item(items, mint, role):
    return next((item for item in items
                 if item.get("mint") == mint and item.get("role") == role), None)


def _source(item, provider, method, fallback_account=None, fallback_program=None):
    decoded = item.get("decoded", {}) if isinstance(item, dict) else {}
    return {
        "provider": provider or "unknown_provider",
        "method": method or "unknown_method",
        "account": (item.get("address") if isinstance(item, dict) else None) or fallback_account,
        "program_id": decoded.get("owner_program") or fallback_program,
        "commitment": None,
        "decoder_version": DECODER_VERSION,
        "observation_scope": "account_snapshot" if item is not None else "not_observed",
    }


def build_security_evidence_records(raw_snapshot, decoded_snapshot=None):
    """Return one schema-shaped record per selected mint plus its policy decision."""
    if not isinstance(raw_snapshot, dict):
        raise ValueError("raw_snapshot must be an object")
    decoded_snapshot = decoded_snapshot or decode_snapshot(raw_snapshot)
    if not isinstance(decoded_snapshot, dict) or not isinstance(decoded_snapshot.get("items"), list):
        raise ValueError("decoded_snapshot.items must be a list")

    provider = raw_snapshot.get("provider")
    method = raw_snapshot.get("method")
    captured_at = raw_snapshot.get("captured_at")
    context = raw_snapshot.get("context") or {}
    observed_slot = context.get("slot")
    items = decoded_snapshot["items"]
    records = []

    for selected in raw_snapshot.get("selection", []):
        mint_address = selected.get("mint")
        if not isinstance(mint_address, str):
            continue
        mint_item = _find_item(items, mint_address, "mint")
        curve_item = _find_item(items, mint_address, "bonding_curve")
        metadata_item = _find_item(items, mint_address, "metaplex_metadata")
        mint = mint_item.get("decoded") if mint_item else None
        curve = curve_item.get("decoded") if curve_item else None
        metadata = metadata_item.get("decoded") if metadata_item else None

        curve_pda_matches = (
            curve.get("curve_pda_matches") if isinstance(curve, dict) else None
        )
        # Only a fully decoded, correctly linked incomplete curve with
        # positive real token reserves proves pre-migration at this slot.
        # A completed curve remains unknown until its PumpSwap pool is linked.
        migration = verify_curve_migration_state(curve, curve_pda_matches is True)
        policy = evaluate_security_facts(
            mint_address=mint_address,
            mint=mint,
            curve=curve,
            curve_address_matches=curve_pda_matches is True,
            migration=migration,
            liquidity=None,
            sellability=None,
            legacy_metadata=metadata,
        )

        source_items = {
            "mint_authority": mint_item,
            "freeze_authority": mint_item,
            "token_program": mint_item,
            "token_extensions": mint_item,
            "metadata_authority": metadata_item or mint_item,
            "bonding_curve": curve_item,
            "migration": curve_item,
            "liquidity": curve_item,
            "sellability": None,
        }
        checks = {}
        for name, policy_check in policy["checks"].items():
            source_item = source_items[name]
            if name == "sellability":
                source = _source(None, provider, "not_simulated")
            elif name in {"migration", "liquidity"}:
                source = _source(
                    source_item, provider, method,
                    fallback_account=curve_item.get("address") if curve_item else None,
                    fallback_program=PUMP_PROGRAM if curve_item else None,
                )
            else:
                source = _source(source_item, provider, method)
            row = {
                "status": policy_check["status"],
                "observed_at": captured_at,
                "observed_slot": observed_slot,
                "source": source,
            }
            if "evidence" in policy_check:
                row["evidence"] = policy_check["evidence"]
            if "reason" in policy_check:
                row["reason"] = policy_check["reason"]
            if policy_check["status"] == "not_applicable":
                row["not_applicable_reason"] = policy_check.get("evidence", {}).get(
                    "state", "explicitly not applicable"
                )
            checks[name] = row

        record = {
            "schema_version": SCHEMA_VERSION,
            "mint": mint_address,
            "launch_signature": selected.get("launch_signature"),
            "observed_at": captured_at,
            "observed_slot": observed_slot,
            "policy_version": POLICY_VERSION,
            "checks": checks,
            "capture_kind": raw_snapshot.get("capture_kind"),
            "policy_decision": policy["decision"],
        }
        record["contract_evaluation"] = evaluate_record(record)
        records.append(record)
    return records
