import unittest

from analysis.sell_simulation_evidence import validate_sell_simulation_evidence


EXPECTED = {
    "mint": "Mint111111111111111111111111111111111",
    "token_account": "TokenAccount11111111111111111111111111",
    "quote_mint": "So11111111111111111111111111111111111111112",
    "input_amount_raw": "250000",
    "route_program_ids": ["Router111", "Pool111"],
    "snapshot_slot": 12345,
    "evaluated_at": "2026-12-29T07:00:00+03:00",
}


def evidence(**overrides):
    value = {
        "status": "simulated", "success": True,
        "mint": EXPECTED["mint"], "token_account": EXPECTED["token_account"],
        "quote_mint": EXPECTED["quote_mint"], "input_amount_raw": "250000",
        "route_program_ids": ["Router111", "Pool111"],
        "simulation_slot": 12345, "commitment": "confirmed",
        "output_amount_raw": "98000", "min_output_amount_raw": "95000",
        "provider_id": "offline-fixture-provider", "provider_version": "1",
        "simulation_id": "sim-fixture-001",
        "observed_at": "2026-12-29T06:59:58+03:00",
        "expires_at": "2026-12-29T07:00:05+03:00",
    }
    value.update(overrides)
    return value


class SellSimulationEvidenceTests(unittest.TestCase):
    def test_exactly_bound_fresh_simulation_passes(self):
        result = validate_sell_simulation_evidence(evidence(), EXPECTED)
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["evidence"]["input_amount_raw"], "250000")
        self.assertIn("not a signed fill", result["evidence"]["interpretation"])

    def test_missing_expected_context_abstains(self):
        self.assertEqual(validate_sell_simulation_evidence(evidence(), None)["status"], "unknown")

    def test_mint_account_and_quote_mismatches_abstain(self):
        for field in ("mint", "token_account", "quote_mint"):
            with self.subTest(field=field):
                self.assertEqual(validate_sell_simulation_evidence(
                    evidence(**{field: "WrongAddress111"}), EXPECTED)["status"], "unknown")

    def test_exact_position_size_is_required(self):
        for amount in (True, False, 1.5, "250000.0", "-250000", " 250000", "0", 0):
            with self.subTest(amount=amount):
                self.assertEqual(validate_sell_simulation_evidence(
                    evidence(input_amount_raw=amount), EXPECTED)["status"], "unknown")
        wrong = dict(EXPECTED, input_amount_raw="250001")
        self.assertEqual(validate_sell_simulation_evidence(evidence(), wrong)["status"], "unknown")

    def test_route_program_sequence_must_match_exactly(self):
        for programs in (None, [], ["Pool111"], ["Pool111", "Router111"], ["Router111", "Pool111", "Extra111"]):
            with self.subTest(programs=programs):
                self.assertEqual(validate_sell_simulation_evidence(
                    evidence(route_program_ids=programs), EXPECTED)["status"], "unknown")

    def test_repeated_program_invocations_are_valid_when_order_matches(self):
        expected = dict(EXPECTED, route_program_ids=["Router111", "Pool111", "Router111"])
        result = validate_sell_simulation_evidence(
            evidence(route_program_ids=["Router111", "Pool111", "Router111"]), expected)
        self.assertEqual(result["status"], "pass")

    def test_snapshot_slot_and_commitment_are_required(self):
        for overrides in ({"simulation_slot": 12344}, {"simulation_slot": True},
                          {"commitment": "processed"}):
            with self.subTest(overrides=overrides):
                self.assertEqual(validate_sell_simulation_evidence(
                    evidence(**overrides), EXPECTED)["status"], "unknown")

    def test_failed_simulation_is_a_verified_failure(self):
        result = validate_sell_simulation_evidence(evidence(success=False), EXPECTED)
        self.assertEqual(result, {"status": "fail", "reason": "sell_instruction_simulation_failed"})

    def test_output_minimum_and_provider_lineage_are_required(self):
        for overrides in ({"output_amount_raw": "0"}, {"min_output_amount_raw": "99000"},
                          {"provider_id": ""}, {"provider_version": None}, {"simulation_id": ""}):
            with self.subTest(overrides=overrides):
                self.assertEqual(validate_sell_simulation_evidence(
                    evidence(**overrides), EXPECTED)["status"], "unknown")

    def test_expired_future_or_timezone_naive_evidence_abstains(self):
        for overrides in (
            {"expires_at": "2026-12-29T06:59:59+03:00"},
            {"observed_at": "2026-12-29T07:00:01+03:00"},
            {"observed_at": "2026-12-29T06:59:58"},
            {"expires_at": "2026-12-29T07:00:05"},
        ):
            with self.subTest(overrides=overrides):
                self.assertEqual(validate_sell_simulation_evidence(
                    evidence(**overrides), EXPECTED)["status"], "unknown")


if __name__ == "__main__":
    unittest.main()
