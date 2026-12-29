import unittest

from analysis.security_evidence_point_in_time import classify_security_evidence
from analysis.security_evidence_contract import REQUIRED_CHECKS


MINT = "Mint111111111111111111111111111111111"


def record(slot=100, mint=MINT):
    checks = {}
    for name in REQUIRED_CHECKS:
        checks[name] = {
            "status": "pass", "observed_at": "2026-12-29T10:00:00Z",
            "observed_slot": slot,
            "source": {"provider": "fixture", "method": "fixture",
                       "account": "Account1111111111111111111111111111111",
                       "program_id": "Program111111111111111111111111111111"},
            "evidence": {"decoded": True},
        }
    return {"schema_version": "pumpfun-security-evidence-v1", "mint": mint,
            "observed_at": "2026-12-29T10:00:00Z", "observed_slot": slot,
            "policy_version": "test-v1", "checks": checks,
            "policy_decision": "eligible_for_strategy_screen",
            "contract_evaluation": {"status": "eligible_for_strategy_screen"},
            "capture_kind": "historical_fixture"}


class SecurityPointInTimeTests(unittest.TestCase):
    def test_future_record_is_rejected(self):
        result = classify_security_evidence(record(101), decision_id="d1",
                                            mint=MINT, decision_slot=100)
        self.assertEqual(result["status"], "rejected_future_evidence")
        self.assertIn("security_observed_after_decision", result["reason_codes"])

    def test_future_individual_check_is_rejected(self):
        item = record(99)
        item["checks"]["sellability"]["observed_slot"] = 101
        result = classify_security_evidence(item, decision_id="d1",
                                            mint=MINT, decision_slot=100)
        self.assertEqual(result["status"], "rejected_future_evidence")
        self.assertIn("security_check_observed_after_decision", result["reason_codes"])

    def test_prior_record_stays_unknown_without_freshness_policy(self):
        result = classify_security_evidence(record(99), decision_id="d1",
                                            mint=MINT, decision_slot=100)
        self.assertEqual(result["status"], "unknown")
        self.assertIn("security_freshness_policy_not_configured", result["reason_codes"])

    def test_mint_mismatch_is_rejected(self):
        result = classify_security_evidence(record(99, "OtherMint11111111111111111111111111111"),
                                            decision_id="d1", mint=MINT, decision_slot=100)
        self.assertEqual(result["reason_codes"], ["security_mint_mismatch"])

    def test_missing_record_stays_unknown(self):
        result = classify_security_evidence(None, decision_id="d1",
                                            mint=MINT, decision_slot=100)
        self.assertEqual(result["reason_codes"], ["security_record_missing"])


if __name__ == "__main__":
    unittest.main()
