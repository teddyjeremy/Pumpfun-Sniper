import unittest

from analysis.security_evidence_builder import build_security_evidence_records
from analysis.security_evidence_contract import validate_record
from analysis.security_fixture_decoder import (
    PUMP_PROGRAM, TOKEN_LEGACY, METAPLEX_TOKEN_METADATA_PROGRAM,
)
from analysis.security_policy_v1 import SYSTEM_PROGRAM


MINT = "Mint111111111111111111111111111111111"
CURVE = "Curve1111111111111111111111111111111"
META = "Metadata1111111111111111111111111111"


def snapshot_inputs(metadata=True, curve_pda=True):
    mint = {
        "status": "decoded", "owner_program": TOKEN_LEGACY, "initialized": True,
        "mint_authority": {"state": "none", "pubkey": None},
        "freeze_authority": {"state": "none", "pubkey": None},
        "extension_parse_status": "decoded", "extensions": [],
    }
    curve = {
        "status": "decoded", "owner_program": PUMP_PROGRAM,
        "idl_fields_complete": True, "curve_pda_matches": curve_pda,
        "quote_mint": SYSTEM_PROGRAM, "virtual_sol_reserves": "100",
        "real_token_reserves": "200", "complete": False,
    }
    items = [
        {"mint": MINT, "role": "mint", "address": MINT,
         "context_slot": 500, "captured_at": "2026-12-28T11:00:00Z",
         "decoded": mint},
        {"mint": MINT, "role": "bonding_curve", "address": CURVE,
         "context_slot": 500, "captured_at": "2026-12-28T11:00:00Z",
         "decoded": curve},
    ]
    if metadata:
        items.append({
            "mint": MINT, "role": "metaplex_metadata", "address": META,
            "context_slot": 500, "captured_at": "2026-12-28T11:00:00Z",
            "decoded": {
                "status": "decoded", "owner_program": METAPLEX_TOKEN_METADATA_PROGRAM,
                "metadata_pda_matches": True, "mint": MINT,
                "is_mutable": False, "update_authority": "UpdateAuthority111",
            },
        })
    raw = {
        "capture_kind": "current_state_not_historical_state",
        "provider": "Helius Mainnet RPC", "method": "getMultipleAccounts",
        "captured_at": "2026-12-28T11:00:00Z",
        "context": {"slot": 500},
        "selection": [{"mint": MINT, "launch_signature": "LaunchSignature111"}],
    }
    decoded = {"items": items}
    return raw, decoded


class SecurityEvidenceBuilderTests(unittest.TestCase):
    def test_builds_contract_valid_record_but_abstains_on_missing_domains(self):
        raw, decoded = snapshot_inputs()
        record = build_security_evidence_records(raw, decoded)[0]
        self.assertEqual(validate_record(record), [])
        self.assertEqual(record["checks"]["mint_authority"]["status"], "pass")
        self.assertEqual(record["checks"]["freeze_authority"]["status"], "pass")
        self.assertEqual(record["checks"]["metadata_authority"]["status"], "pass")
        self.assertEqual(record["checks"]["bonding_curve"]["status"], "pass")
        self.assertEqual(record["checks"]["migration"]["status"], "pass")
        self.assertEqual(record["checks"]["migration"]["evidence"]["complete"], False)
        self.assertEqual(record["checks"]["migration"]["evidence"]["state"], "not_migrated")
        self.assertEqual(record["checks"]["liquidity"]["status"], "not_applicable")
        self.assertIn("pump-public-docs", record["checks"]["migration"]["evidence"]["protocol_semantics_source"])
        self.assertEqual(record["checks"]["sellability"]["status"], "unknown")
        self.assertEqual(record["policy_decision"], "abstain")
        self.assertEqual(record["contract_evaluation"]["status"], "abstain")
        self.assertEqual(record["capture_kind"], "current_state_not_historical_state")

    def test_missing_metaplex_account_stays_unknown(self):
        raw, decoded = snapshot_inputs(metadata=False)
        record = build_security_evidence_records(raw, decoded)[0]
        self.assertEqual(record["checks"]["metadata_authority"]["status"], "unknown")
        self.assertEqual(record["policy_decision"], "abstain")
        self.assertEqual(validate_record(record), [])

    def test_unverified_curve_pda_stays_unknown(self):
        raw, decoded = snapshot_inputs(curve_pda=False)
        record = build_security_evidence_records(raw, decoded)[0]
        self.assertEqual(record["checks"]["bonding_curve"]["status"], "unknown")
        self.assertEqual(record["policy_decision"], "abstain")

    def test_missing_decoded_mint_does_not_create_passes(self):
        raw, decoded = snapshot_inputs()
        decoded["items"] = [x for x in decoded["items"] if x["role"] != "mint"]
        record = build_security_evidence_records(raw, decoded)[0]
        self.assertEqual(record["checks"]["mint_authority"]["status"], "unknown")
        self.assertEqual(record["checks"]["token_program"]["status"], "unknown")
        self.assertEqual(record["policy_decision"], "abstain")


if __name__ == "__main__":
    unittest.main()
