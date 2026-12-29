import unittest

from analysis.security_evidence_contract import (
    REQUIRED_CHECKS, evaluate_record, validate_record,
)


def valid_record():
    checks = {}
    for name in REQUIRED_CHECKS:
        checks[name] = {
            "status": "pass",
            "observed_at": "2026-12-28T10:00:00Z",
            "observed_slot": 123,
            "source": {
                "provider": "test-fixture",
                "method": "fixture",
                "account": "Account1111111111111111111111111111111",
                "program_id": "Program111111111111111111111111111111",
            },
            "evidence": {"decoded": True},
        }
    return {
        "schema_version": "pumpfun-security-evidence-v1",
        "mint": "Mint111111111111111111111111111111111",
        "observed_at": "2026-12-28T10:00:00Z",
        "observed_slot": 123,
        "policy_version": "security-policy-v1",
        "checks": checks,
    }


class SecurityEvidenceContractTests(unittest.TestCase):
    def test_all_verified_checks_allow_strategy_screen(self):
        result = evaluate_record(valid_record())
        self.assertEqual(result["status"], "eligible_for_strategy_screen")

    def test_unknown_security_state_abstains(self):
        record = valid_record()
        record["checks"]["freeze_authority"]["status"] = "unknown"
        record["checks"]["freeze_authority"]["reason"] = "account state unavailable"
        result = evaluate_record(record)
        self.assertEqual(result["status"], "abstain")

    def test_stale_security_state_abstains(self):
        record = valid_record()
        record["checks"]["liquidity"]["status"] = "stale"
        record["checks"]["liquidity"]["reason"] = "snapshot exceeded freshness policy"
        self.assertEqual(evaluate_record(record)["status"], "abstain")

    def test_verified_failure_rejects(self):
        record = valid_record()
        record["checks"]["token_extensions"]["status"] = "fail"
        record["checks"]["token_extensions"]["reason"] = "extension violates policy"
        self.assertEqual(evaluate_record(record)["status"], "reject")

    def test_not_applicable_requires_reason(self):
        record = valid_record()
        record["checks"]["liquidity"]["status"] = "not_applicable"
        self.assertTrue(any("not_applicable_reason" in x for x in validate_record(record)))
        record["checks"]["liquidity"]["not_applicable_reason"] = "pre-migration bonding curve"
        record["checks"]["migration"]["evidence"] = {"state": "not_migrated"}
        self.assertEqual(evaluate_record(record)["status"], "eligible_for_strategy_screen")

    def test_authority_checks_cannot_be_marked_not_applicable(self):
        record = valid_record()
        record["checks"]["mint_authority"]["status"] = "not_applicable"
        record["checks"]["mint_authority"]["not_applicable_reason"] = "unknown"
        self.assertTrue(any("cannot be marked not_applicable" in x
                            for x in validate_record(record)))

    def test_future_slot_evidence_is_rejected_as_noncausal(self):
        record = valid_record()
        record["checks"]["bonding_curve"]["observed_slot"] = 124
        self.assertTrue(any("later than the decision snapshot" in x
                            for x in validate_record(record)))

    def test_passing_check_requires_evidence_payload(self):
        record = valid_record()
        del record["checks"]["mint_authority"]["evidence"]
        self.assertTrue(any("evidence is required" in x
                            for x in validate_record(record)))

    def test_schema_is_valid_json(self):
        import json
        from pathlib import Path
        json.loads(Path("strategy/security-evidence-v1.schema.json").read_text())

    def test_missing_required_check_abstains(self):
        record = valid_record()
        del record["checks"]["mint_authority"]
        self.assertEqual(evaluate_record(record)["status"], "abstain")

    def test_timezone_is_required(self):
        record = valid_record()
        record["observed_at"] = "2026-12-28T10:00:00"
        self.assertTrue(any("timezone" in x for x in validate_record(record)))

    def test_boolean_is_not_accepted_as_a_slot(self):
        record = valid_record()
        record["observed_slot"] = True
        self.assertTrue(any("observed_slot must be a non-negative integer" in x
                            for x in validate_record(record)))

    def test_future_timestamp_is_rejected_as_noncausal(self):
        record = valid_record()
        record["checks"]["sellability"]["observed_at"] = "2026-12-28T10:00:01Z"
        self.assertTrue(any("later than the decision snapshot" in x
                            for x in validate_record(record)))

    def test_json_schema_rejects_not_applicable_on_non_liquidity_check(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("jsonschema is installed by the dedicated schema-validation workflow")
        import json
        from pathlib import Path
        schema = json.loads(Path("strategy/security-evidence-v1.schema.json").read_text())
        record = valid_record()
        record["checks"]["mint_authority"]["status"] = "not_applicable"
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.Draft202012Validator(schema).validate(record)

    def test_json_schema_allows_only_explicit_pre_migration_liquidity_na(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("jsonschema is installed by the dedicated schema-validation workflow")
        import json
        from pathlib import Path
        schema = json.loads(Path("strategy/security-evidence-v1.schema.json").read_text())
        record = valid_record()
        record["checks"]["liquidity"]["status"] = "not_applicable"
        record["checks"]["liquidity"]["not_applicable_reason"] = "pre-migration curve"
        record["checks"]["migration"]["evidence"] = {"state": "not_migrated"}
        jsonschema.Draft202012Validator(schema).validate(record)
        record["checks"]["migration"]["evidence"] = {"state": "migrated"}
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.Draft202012Validator(schema).validate(record)


if __name__ == "__main__":
    unittest.main()
