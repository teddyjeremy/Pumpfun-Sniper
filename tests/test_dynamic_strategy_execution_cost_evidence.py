import unittest

from analysis.dynamic_strategy_execution_cost_evidence import (
    COST_FIELDS, EVIDENCE_FIELDS, validate_execution_cost_evidence,
)


INPUTS = {
    "protocol_fee_bps": 100.0, "creator_fee_bps": 10.0,
    "entry_impact_bps": 12.0, "exit_impact_bps": 15.0,
    "entry_slippage_bps": 5.0, "exit_slippage_bps": 6.0,
    "delay_adverse_bps": 8.0,
    "network_fee_entry_lamports": 5000,
    "network_fee_exit_lamports": 6000,
    "uncertainty_sd_bps": 10.0,
    "stake_lamports": 1_000_000,
}
CONTEXT = {
    "mint": "Mint111", "quote_mint": "So111",
    "stake_lamports": 1_000_000,
    "route_program_ids": ["Router111", "Pool111"],
    "snapshot_ms": 123456,
    "evaluated_at": "2026-12-29T07:00:00+03:00",
}


def fixture():
    sources = {
        field: {
            "source_kind": (
                "protocol_fee_schedule" if field == "protocol_fee_bps" else
                "creator_fee_schedule" if field == "creator_fee_bps" else
                "executable_quote" if "impact" in field or "slippage" in field else
                "latency_model" if field == "delay_adverse_bps" else
                "uncertainty_calibration" if field == "uncertainty_sd_bps" else
                "network_fee_quote"
            ),
            "source_ref": f"source-{field}",
            "value": INPUTS[field],
            "observed_at": "2026-12-29T06:59:58+03:00",
            "expires_at": "2026-12-29T07:00:05+03:00",
        } for field in EVIDENCE_FIELDS
    }
    return {
        "schema_version": "pumpfun-execution-cost-evidence-v1",
        "mint": "Mint111", "quote_mint": "So111",
        "stake_lamports": 1_000_000,
        "route_program_ids": ["Router111", "Pool111"],
        "snapshot_ms": 123456,
        "provider_id": "fixture-provider", "provider_version": "1",
        "validation_id": "fixture-validation",
        "validation_report_sha256": "a" * 64,
        "quote_or_measurement_id": "fixture-quote-1",
        "values": {field: INPUTS[field] for field in EVIDENCE_FIELDS},
        "sources": sources,
    }


class ExecutionCostEvidenceTests(unittest.TestCase):
    def validate(self, evidence=None, inputs=None, context=None):
        return validate_execution_cost_evidence(
            fixture() if evidence is None else evidence,
            INPUTS if inputs is None else inputs,
            CONTEXT if context is None else context,
        )

    def test_complete_context_bound_lineage_passes_structural_validation(self):
        result = self.validate()
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["field_count"], len(EVIDENCE_FIELDS))
        self.assertIn("provider approval", result["interpretation"])

    def test_missing_or_incomplete_context_abstains(self):
        self.assertEqual(validate_execution_cost_evidence(fixture(), INPUTS, None)["status"], "unknown")
        context = dict(CONTEXT)
        del context["route_program_ids"]
        self.assertEqual(self.validate(context=context)["status"], "unknown")

    def test_mint_quote_route_snapshot_and_stake_must_match(self):
        mutations = (
            ("mint", "WrongMint"), ("quote_mint", "WrongQuote"),
            ("route_program_ids", ["Pool111", "Router111"]),
            ("snapshot_ms", 123455), ("stake_lamports", 999999),
        )
        for field, value in mutations:
            with self.subTest(field=field):
                evidence = fixture()
                evidence[field] = value
                self.assertEqual(self.validate(evidence=evidence)["status"], "unknown")

    def test_every_cost_value_must_match_utility_input(self):
        for field in COST_FIELDS:
            with self.subTest(field=field):
                inputs = dict(INPUTS)
                inputs[field] = inputs[field] + (1 if field in {
                    "network_fee_entry_lamports", "network_fee_exit_lamports"} else 0.5)
                self.assertEqual(self.validate(inputs=inputs)["status"], "unknown")

    def test_missing_source_or_source_reference_abstains(self):
        for mutation in ("remove", "blank_ref", "value_mismatch"):
            evidence = fixture()
            if mutation == "remove":
                del evidence["sources"]["entry_impact_bps"]
            elif mutation == "blank_ref":
                evidence["sources"]["entry_impact_bps"]["source_ref"] = ""
            else:
                evidence["sources"]["entry_impact_bps"]["value"] += 1
            with self.subTest(mutation=mutation):
                self.assertEqual(self.validate(evidence=evidence)["status"], "unknown")

    def test_stale_future_and_timezone_naive_source_evidence_abstains(self):
        for key, value in (
            ("expires_at", "2026-12-29T06:59:59+03:00"),
            ("observed_at", "2026-12-29T07:00:01+03:00"),
            ("observed_at", "2026-12-29T06:59:58"),
        ):
            evidence = fixture()
            evidence["sources"]["entry_impact_bps"][key] = value
            with self.subTest(key=key, value=value):
                self.assertEqual(self.validate(evidence=evidence)["status"], "unknown")

    def test_provider_validation_hash_and_complete_field_coverage_required(self):
        for field, value in (
            ("provider_id", ""), ("validation_id", ""),
            ("validation_report_sha256", "not-a-hash"),
            ("quote_or_measurement_id", ""),
        ):
            evidence = fixture()
            evidence[field] = value
            with self.subTest(field=field):
                self.assertEqual(self.validate(evidence=evidence)["status"], "unknown")
        evidence = fixture()
        del evidence["values"]["delay_adverse_bps"]
        self.assertEqual(self.validate(evidence=evidence)["status"], "unknown")


if __name__ == "__main__":
    unittest.main()
