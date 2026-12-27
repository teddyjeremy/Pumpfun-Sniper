import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
from session5_creator_identity_signer_audit import build_audit, build_launch_creator_map, signer_evidence


class Session5CreatorIdentitySignerAuditTests(unittest.TestCase):
    def test_create_event_creator_is_used_not_create_transaction_user(self):
        rows = [
            (1, {"mint": "mint-x", "slot": 10, "is_create_transaction": False,
                 "classification": ["buy"], "creator": "updated-creator"}),
            (2, {"mint": "mint-x", "slot": 5, "is_create_transaction": True,
                 "classification": ["create", "buy"], "user": "transaction-user",
                 "creator": "launch-creator"}),
        ]
        self.assertEqual(build_launch_creator_map(rows), {"mint-x": "launch-creator"})

    def test_signer_evidence_requires_fee_payer_or_explicit_signer(self):
        tx = {
            "facts": {"fee_payer": "creator-wallet"},
            "parsed_instructions": [{
                "decoded": {"accounts": [
                    {"pubkey": "creator-wallet", "isSigner": True},
                    {"pubkey": "other", "isSigner": False},
                ]}
            }],
        }
        result = signer_evidence(tx, "creator-wallet")
        self.assertTrue(result["wallet_is_fee_payer"])
        self.assertTrue(result["wallet_is_explicit_signer"])
        self.assertFalse(signer_evidence(tx, "other")["wallet_is_explicit_signer"])

    def test_mismatch_sell_is_verified_by_raw_transaction_signer(self):
        trade_rows = [
            (1, {"mint": "mint-x", "slot": 1, "is_create_transaction": True,
                 "classification": ["create", "buy"], "creator": "launch-creator",
                 "user": "creator-buyer", "is_buy": True, "sol_amount": 100,
                 "signature": "create-sig"}),
            (2, {"mint": "mint-x", "slot": 2, "is_create_transaction": False,
                 "classification": ["sell"], "creator": "updated-creator",
                 "user": "launch-creator", "is_buy": False, "sol_amount": 50,
                 "signature": "sell-sig"}),
        ]
        tx_rows = [
            (1, {"signature": "sell-sig", "facts": {"fee_payer": "launch-creator"},
                 "parsed_instructions": [{"decoded": {"accounts": [
                     {"pubkey": "launch-creator", "isSigner": True}
                 ]}}]}),
        ]
        result = build_audit(trade_rows, tx_rows)
        self.assertEqual(result["summary"]["launch_creator_mismatch_sell_events"], 1)
        self.assertEqual(result["summary"]["raw_transactions_found"], 1)
        self.assertEqual(result["summary"]["matched_wallet_fee_payer_count"], 1)
        self.assertEqual(result["summary"]["matched_wallet_explicit_signer_count"], 1)

    def test_targeted_rpc_signer_evidence_completes_missing_archive_coverage(self):
        trade_rows = [
            (1, {"mint": "mint-x", "slot": 1, "is_create_transaction": True,
                 "classification": ["create"], "creator": "launch-creator"}),
            (2, {"mint": "mint-x", "slot": 2, "classification": ["sell"],
                 "creator": "updated-creator", "user": "launch-creator",
                 "is_buy": False, "sol_amount": 50, "signature": "sell-sig"}),
        ]
        targeted_rows = [{
            "signature": "sell-sig",
            "inspection": {
                "status": "success",
                "fee_payer": "launch-creator",
                "launch_creator_is_fee_payer": True,
                "launch_creator_is_signer": True,
                "signer_count": 1,
            },
        }]
        result = build_audit(trade_rows, [], targeted_rows)
        self.assertEqual(result["summary"]["raw_transactions_found"], 0)
        self.assertEqual(result["summary"]["targeted_rpc_transactions_found"], 1)
        self.assertEqual(result["summary"]["transactions_with_any_detail"], 1)
        self.assertEqual(result["summary"]["signer_confirmed_mismatch_sells"], 1)
        self.assertEqual(result["mismatch_sells"][0]["transaction_evidence_source"], "targeted_getTransaction")

    def test_missing_raw_transaction_is_not_counted_as_non_signer(self):
        trade_rows = [
            (1, {"mint": "mint-x", "slot": 1, "is_create_transaction": True,
                 "classification": ["create"], "creator": "launch-creator"}),
            (2, {"mint": "mint-x", "slot": 2, "classification": ["sell"],
                 "creator": "updated-creator", "user": "launch-creator",
                 "is_buy": False, "sol_amount": 50, "signature": "missing"}),
        ]
        result = build_audit(trade_rows, [])
        self.assertEqual(result["summary"]["transactions_missing_detail"], 1)
        self.assertEqual(result["summary"]["matched_wallet_fee_payer_count"], 0)


if __name__ == "__main__":
    unittest.main()
