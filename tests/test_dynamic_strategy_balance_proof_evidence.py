"""Tests for finalized aggregate token-account balance evidence."""
import hashlib
import unittest
from unittest.mock import patch

from analysis import dynamic_strategy_balance_proof_evidence as contract


class BalanceProofEvidenceTests(unittest.TestCase):
    def account(self, **overrides):
        value = {
            "token_account": "11111111111111111111111111111111",
            "mint": "So11111111111111111111111111111111111111112",
            "owner": "11111111111111111111111111111111",
            "token_program_id": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
            "state": "initialized", "amount_raw": 17, "extension_ids": [],
        }
        value.update(overrides)
        return value

    def evidence(self, **overrides):
        account = self.account()
        normalized = [{
            "token_account": account["token_account"], "mint": account["mint"],
            "owner": account["owner"], "token_program_id": account["token_program_id"],
            "state": account["state"], "amount_raw": account["amount_raw"],
            "extension_ids": [],
        }]
        digest = hashlib.sha256(contract.canonical_json(normalized).encode()).hexdigest()
        value = {
            "schema_version": contract.BALANCE_PROOF_SCHEMA,
            "status": "complete", "commitment": "finalized",
            "provider_id": "reviewed-provider", "provider_version": "1",
            "validation_id": "validation-1", "validation_report_sha256": "a" * 64,
            "proof_id": "proof-1", "manifest_id": "manifest-1", "position_id": "position-1",
            "mint": account["mint"], "token_owner": account["owner"],
            "token_program_id": account["token_program_id"],
            "observed_at_ms": 100, "expires_at_ms": 300,
            "observation_slot": 900, "account_count": 1,
            "aggregate_amount_raw": 17, "enumeration_complete": True,
            "all_pages_complete": True, "next_cursor": None,
            "extensions_review_status": "complete", "unsupported_extensions": [],
            "accounts": [account], "account_set_sha256": digest,
        }
        value.update(overrides)
        return value

    def expected(self):
        return {
            "manifest_id": "manifest-1",
            "position_id": "position-1",
            "mint": "So11111111111111111111111111111111111111112",
            "token_owner": "11111111111111111111111111111111",
            "token_program_id": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
        }

    def test_registry_is_empty_and_unapproved_provider_abstains(self):
        self.assertEqual(contract.APPROVED_BALANCE_PROOF_PROVIDERS, {})
        result = contract.validate_balance_proof(self.evidence(), self.expected(), now_ms=200)
        self.assertEqual(result["reason"], "balance_proof_provider_not_approved")

    def test_approved_complete_finalized_proof_passes_and_returns_aggregate(self):
        evidence = self.evidence()
        with patch.dict(contract.APPROVED_BALANCE_PROOF_PROVIDERS, {
            ("reviewed-provider", "1"): {
                "validation_id": "validation-1",
                "validation_report_sha256": "a" * 64,
            }
        }):
            result = contract.validate_balance_proof(evidence, self.expected(), now_ms=200)
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["aggregate_amount_raw"], 17)
        self.assertEqual(result["account_count"], 1)
        self.assertEqual(result["observation_slot"], 900)

    def test_zero_balance_is_valid_only_with_complete_zero_account_enumeration(self):
        evidence = self.evidence(
            account_count=0, aggregate_amount_raw=0, accounts=[],
            account_set_sha256=hashlib.sha256(b"[]").hexdigest(),
        )
        with patch.dict(contract.APPROVED_BALANCE_PROOF_PROVIDERS, {
            ("reviewed-provider", "1"): {
                "validation_id": "validation-1",
                "validation_report_sha256": "a" * 64,
            }
        }):
            result = contract.validate_balance_proof(evidence, self.expected(), now_ms=200)
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["aggregate_amount_raw"], 0)

    def test_incomplete_or_paginated_account_coverage_abstains(self):
        for changes in (
            {"enumeration_complete": False},
            {"all_pages_complete": False},
            {"next_cursor": "page-2"},
            {"account_count": 0},
        ):
            with self.subTest(changes=changes):
                result = contract.validate_balance_proof(
                    self.evidence(**changes), self.expected(), now_ms=200)
                self.assertIn(result["reason"], {
                    "balance_proof_account_coverage_incomplete",
                    "balance_proof_account_count_mismatch",
                })

    def test_duplicate_account_address_is_rejected(self):
        account = self.account()
        accounts = [account, dict(account, amount_raw=2)]
        result = contract.validate_balance_proof(
            self.evidence(accounts=accounts, account_count=2, aggregate_amount_raw=19),
            self.expected(), now_ms=200)
        self.assertEqual(result["reason"], "balance_proof_account_identity_invalid")

    def test_account_with_wrong_mint_owner_or_program_is_rejected(self):
        for field, value in (
            ("mint", "11111111111111111111111111111111"),
            ("owner", "So11111111111111111111111111111111111111112"),
            ("token_program_id", "11111111111111111111111111111111"),
        ):
            account = self.account(**{field: value})
            result = contract.validate_balance_proof(
                self.evidence(accounts=[account]), self.expected(), now_ms=200)
            self.assertEqual(result["reason"], "balance_proof_account_binding_mismatch")

    def test_aggregate_mismatch_and_account_set_tampering_are_rejected(self):
        result = contract.validate_balance_proof(
            self.evidence(aggregate_amount_raw=18), self.expected(), now_ms=200)
        self.assertEqual(result["reason"], "balance_proof_aggregate_mismatch")
        result = contract.validate_balance_proof(
            self.evidence(account_set_sha256="0" * 64), self.expected(), now_ms=200)
        self.assertEqual(result["reason"], "balance_proof_account_set_hash_mismatch")

    def test_token_2022_extensions_must_be_fully_reviewed(self):
        result = contract.validate_balance_proof(
            self.evidence(extensions_review_status="unknown"), self.expected(), now_ms=200)
        self.assertEqual(result["reason"], "balance_proof_token_extensions_unresolved")
        result = contract.validate_balance_proof(
            self.evidence(unsupported_extensions=["unknown-extension"]),
            self.expected(), now_ms=200)
        self.assertEqual(result["reason"], "balance_proof_token_extensions_unresolved")

    def test_stale_proof_and_unfinalized_commitment_are_rejected(self):
        result = contract.validate_balance_proof(
            self.evidence(expires_at_ms=199), self.expected(), now_ms=200)
        self.assertEqual(result["reason"], "balance_proof_stale_or_future")
        result = contract.validate_balance_proof(
            self.evidence(commitment="confirmed"), self.expected(), now_ms=200)
        self.assertEqual(result["reason"], "balance_proof_not_finalized_complete")

    def test_proof_cannot_supply_different_owner_or_token_program(self):
        result = contract.validate_balance_proof(
            self.evidence(token_owner="So11111111111111111111111111111111111111112"),
            self.expected(), now_ms=200)
        self.assertEqual(result["reason"], "balance_proof_position_binding_mismatch")

    def test_boolean_amount_and_unsupported_program_are_rejected(self):
        account = self.account(amount_raw=True)
        result = contract.validate_balance_proof(
            self.evidence(accounts=[account]), self.expected(), now_ms=200)
        self.assertEqual(result["reason"], "balance_proof_account_amount_invalid")
        result = contract.validate_balance_proof(
            self.evidence(token_program_id="11111111111111111111111111111111"),
            self.expected(), now_ms=200)
        self.assertEqual(result["reason"], "balance_proof_position_context_invalid")


if __name__ == "__main__":
    unittest.main()
