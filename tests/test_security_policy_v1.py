import unittest

from analysis.security_fixture_decoder import TOKEN_2022, TOKEN_LEGACY, PUMP_PROGRAM, PUMPSWAP_PROGRAM, WSOL_MINT, derive_pumpswap_migration_pool_pda
from analysis.security_policy_v1 import (
    METAPLEX_TOKEN_METADATA_PROGRAM, POLICY_VERSION, SYSTEM_PROGRAM,
    evaluate_security_facts, verify_curve_migration_state, verify_pumpswap_migration_pool,
)


MINT_ADDRESS = "Mint111111111111111111111111111111111"


def decoded_mint(owner=TOKEN_LEGACY):
    return {
        "status": "decoded", "owner_program": owner, "initialized": True,
        "mint_authority": {"state": "none", "pubkey": None},
        "freeze_authority": {"state": "none", "pubkey": None},
        "extension_parse_status": "decoded", "extensions": [],
        "metadata_pointer": None,
    }


def decoded_curve():
    return {
        "status": "decoded", "idl_fields_complete": True,
        "quote_mint": SYSTEM_PROGRAM, "virtual_sol_reserves": "100",
        "real_token_reserves": "200",
    }


def facts(**overrides):
    value = {
        "mint_address": MINT_ADDRESS, "mint": decoded_mint(),
        "curve": decoded_curve(), "curve_address_matches": True,
        "migration": {"status": "verified", "state": "not_migrated", "curve_verified": True},
        "sellability": {
            "status": "simulated", "success": True,
            "mint": MINT_ADDRESS, "token_account": "TokenAccount11111111111111111111111111",
            "quote_mint": "So11111111111111111111111111111111111111112",
            "input_amount_raw": "1000", "route_program_ids": ["Router111", "Pool111"],
            "simulation_slot": 123, "commitment": "confirmed",
            "output_amount_raw": "980", "min_output_amount_raw": "950",
            "provider_id": "fixture-provider", "provider_version": "1",
            "simulation_id": "fixture-simulation-1",
            "observed_at": "2026-12-29T06:59:58+03:00",
            "expires_at": "2026-12-29T07:00:05+03:00",
        },
        "sellability_context": {
            "mint": MINT_ADDRESS, "token_account": "TokenAccount11111111111111111111111111",
            "quote_mint": "So11111111111111111111111111111111111111112",
            "input_amount_raw": "1000", "route_program_ids": ["Router111", "Pool111"],
            "snapshot_slot": 123, "evaluated_at": "2026-12-29T07:00:00+03:00",
        },
        "legacy_metadata": {"status": "decoded", "mint": MINT_ADDRESS,
                            "owner_program": METAPLEX_TOKEN_METADATA_PROGRAM, "metadata_pda_matches": True,
                            "is_mutable": False, "update_authority": "UpdateAuthority111"},
    }
    value.update(overrides)
    return value


class SecurityPolicyV1Tests(unittest.TestCase):
    def test_policy_version_and_fully_proven_legacy_fixture(self):
        result = evaluate_security_facts(**facts())
        self.assertEqual(result["policy_version"], POLICY_VERSION)
        self.assertEqual(result["decision"], "eligible_for_strategy_screen")
        self.assertEqual(result["checks"]["liquidity"]["status"], "not_applicable")

    def test_mint_authority_is_hard_reject(self):
        mint = decoded_mint()
        mint["mint_authority"] = {"state": "some", "pubkey": "Authority111"}
        self.assertEqual(evaluate_security_facts(**facts(mint=mint))["decision"], "reject")

    def test_freeze_authority_is_hard_reject(self):
        mint = decoded_mint()
        mint["freeze_authority"] = {"state": "some", "pubkey": "Authority111"}
        self.assertEqual(evaluate_security_facts(**facts(mint=mint))["decision"], "reject")

    def test_missing_legacy_metaplex_evidence_abstains(self):
        result = evaluate_security_facts(**facts(legacy_metadata=None))
        self.assertEqual(result["checks"]["metadata_authority"]["status"], "unknown")
        self.assertEqual(result["decision"], "abstain")

    def test_legacy_metadata_without_verified_pda_abstains(self):
        metadata = facts()["legacy_metadata"]
        metadata["metadata_pda_matches"] = False
        result = evaluate_security_facts(**facts(legacy_metadata=metadata))
        self.assertEqual(result["checks"]["metadata_authority"]["status"], "unknown")
        self.assertEqual(result["decision"], "abstain")

    def test_mutable_legacy_metadata_rejects(self):
        metadata = facts()["legacy_metadata"]
        metadata["is_mutable"] = True
        self.assertEqual(evaluate_security_facts(**facts(legacy_metadata=metadata))["decision"], "reject")

    def test_unknown_token2022_extension_abstains(self):
        mint = decoded_mint(TOKEN_2022)
        mint["extensions"] = [{"type_id": 12, "semantic_decode": "decoded", "decoded": {}}]
        result = evaluate_security_facts(**facts(mint=mint, legacy_metadata=None))
        self.assertEqual(result["checks"]["token_extensions"]["status"], "unknown")
        self.assertEqual(result["decision"], "abstain")

    def test_token2022_metadata_must_be_immutable_and_self_pointing(self):
        mint = decoded_mint(TOKEN_2022)
        mint["metadata_pointer"] = {"authority": None, "metadata_address": MINT_ADDRESS}
        mint["extensions"] = [
            {"type_id": 18, "semantic_decode": "decoded",
             "decoded": {"authority": None, "metadata_address": MINT_ADDRESS}},
            {"type_id": 19, "semantic_decode": "decoded",
             "decoded": {"mint": MINT_ADDRESS, "update_authority": None}},
        ]
        result = evaluate_security_facts(**facts(mint=mint, legacy_metadata=None))
        self.assertEqual(result["checks"]["metadata_authority"]["status"], "pass")
        self.assertEqual(result["decision"], "eligible_for_strategy_screen")

    def test_token2022_requires_both_metadata_extensions(self):
        mint = decoded_mint(TOKEN_2022)
        mint["metadata_pointer"] = {"authority": None, "metadata_address": MINT_ADDRESS}
        mint["extensions"] = [{
            "type_id": 19, "semantic_decode": "decoded",
            "decoded": {"mint": MINT_ADDRESS, "update_authority": None},
        }]
        result = evaluate_security_facts(**facts(mint=mint, legacy_metadata=None))
        self.assertEqual(result["checks"]["metadata_authority"]["status"], "unknown")
        self.assertEqual(result["decision"], "abstain")

    def test_token2022_mutable_pointer_rejects(self):
        mint = decoded_mint(TOKEN_2022)
        mint["metadata_pointer"] = {"authority": "PointerAuthority111", "metadata_address": MINT_ADDRESS}
        mint["extensions"] = [
            {"type_id": 18, "semantic_decode": "decoded",
             "decoded": {"authority": "PointerAuthority111", "metadata_address": MINT_ADDRESS}},
            {"type_id": 19, "semantic_decode": "decoded",
             "decoded": {"mint": MINT_ADDRESS, "update_authority": None}},
        ]
        self.assertEqual(evaluate_security_facts(**facts(mint=mint, legacy_metadata=None))["decision"], "reject")

    def test_partial_curve_or_unverified_pda_abstains(self):
        curve = decoded_curve()
        curve["idl_fields_complete"] = False
        result = evaluate_security_facts(**facts(curve=curve))
        self.assertEqual(result["checks"]["bonding_curve"]["status"], "unknown")
        self.assertEqual(result["decision"], "abstain")
        self.assertEqual(evaluate_security_facts(**facts(curve_address_matches=None))["decision"], "abstain")

    def test_non_sol_curve_abstains_instead_of_mixing_reserve_units(self):
        curve = decoded_curve()
        curve["quote_mint"] = "OtherQuoteMint111"
        self.assertEqual(evaluate_security_facts(**facts(curve=curve))["decision"], "abstain")

    def test_curve_not_complete_with_positive_real_tokens_proves_pre_migration(self):
        curve = decoded_curve()
        curve.update({"owner_program": PUMP_PROGRAM, "complete": False, "real_token_reserves": "200"})
        migration = verify_curve_migration_state(curve, True)
        self.assertEqual(migration["status"], "verified")
        self.assertEqual(migration["state"], "not_migrated")
        self.assertIn("pump-public-docs", migration["evidence"]["protocol_semantics_source"])

    def test_completed_curve_does_not_prove_migration_or_non_migration(self):
        curve = decoded_curve()
        curve.update({"owner_program": PUMP_PROGRAM, "complete": True, "real_token_reserves": "0"})
        migration = verify_curve_migration_state(curve, True)
        self.assertEqual(migration["status"], "unknown")
        self.assertEqual(migration["state"], "completed")
        self.assertIn("pool_link_required", migration["reason"])

    def test_inconsistent_curve_completion_and_reserves_stays_unknown(self):
        curve = decoded_curve()
        curve.update({"owner_program": PUMP_PROGRAM, "complete": False, "real_token_reserves": "0"})
        self.assertEqual(verify_curve_migration_state(curve, True)["status"], "unknown")

    def test_pre_migration_proof_requires_full_curve_and_pda(self):
        curve = decoded_curve()
        curve.update({"owner_program": PUMP_PROGRAM, "complete": False, "real_token_reserves": "200"})
        curve["idl_fields_complete"] = False
        self.assertEqual(verify_curve_migration_state(curve, True)["status"], "unknown")
        self.assertEqual(verify_curve_migration_state(curve, False)["status"], "unknown")

    def test_pre_migration_liquidity_na_requires_verified_curve(self):
        migration = {"status": "verified", "state": "not_migrated", "curve_verified": False}
        result = evaluate_security_facts(**facts(migration=migration))
        self.assertEqual(result["checks"]["liquidity"]["status"], "unknown")
        self.assertEqual(result["decision"], "abstain")

    def test_migrated_canonical_burn_requires_supply_reconciliation(self):
        migration = {"status": "verified", "state": "migrated", "pool_link_verified": True}
        liquidity = {"status": "verified", "disposition": "canonical_lp_burn",
                     "burn_transaction_verified": True, "supply_reconciled": False}
        result = evaluate_security_facts(**facts(migration=migration, liquidity=liquidity))
        self.assertEqual(result["checks"]["liquidity"]["status"], "unknown")
        self.assertEqual(result["decision"], "abstain")

    def test_verified_migrated_canonical_burn_and_reconciliation(self):
        migration = {"status": "verified", "state": "migrated", "pool_link_verified": True}
        liquidity = {"status": "verified", "disposition": "canonical_lp_burn",
                     "burn_transaction_verified": True, "supply_reconciled": True}
        result = evaluate_security_facts(**facts(migration=migration, liquidity=liquidity))
        self.assertEqual(result["decision"], "eligible_for_strategy_screen")

    def test_migrated_state_requires_canonical_pool_and_successful_migrate_transaction(self):
        mint = "7LSsEoJGhLeZzGvDofTdNg7M3JttxQqGWNLo6vWMpump"
        expected = derive_pumpswap_migration_pool_pda(mint)
        curve = decoded_curve()
        curve.update({"owner_program": PUMP_PROGRAM, "complete": True, "real_token_reserves": "0"})
        pool = {
            "status": "decoded", "owner_program": PUMPSWAP_PROGRAM,
            "idl_fields_complete": True, "base_mint": mint,
            "quote_mint": WSOL_MINT, "creator": expected["pool_authority"],
        }
        curve_address = "Curve1111111111111111111111111111111"
        from analysis.security_fixture_decoder import derive_pump_bonding_curve_pda
        curve_address = derive_pump_bonding_curve_pda(mint)["address"]
        tx = {"status": "verified", "success": True, "instruction_program_id": PUMP_PROGRAM,
              "instruction_discriminator_hex": "9beae792ec9ea21e", "mint": mint,
              "curve_address": curve_address, "pool_address": expected["pool_address"],
              "signature": "MigrationSignature111", "slot": 12345}
        result = verify_pumpswap_migration_pool(
            mint_address=mint, curve=curve, curve_address_matches=True,
            curve_address=curve_address, pool=pool, pool_address=expected["pool_address"], migration_transaction=tx,
        )
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["state"], "migrated")
        self.assertTrue(result["pool_link_verified"])

    def test_migrated_state_abstains_without_transaction_or_with_wrong_pool(self):
        mint = "7LSsEoJGhLeZzGvDofTdNg7M3JttxQqGWNLo6vWMpump"
        expected = derive_pumpswap_migration_pool_pda(mint)
        curve = decoded_curve()
        curve.update({"owner_program": PUMP_PROGRAM, "complete": True, "real_token_reserves": "0"})
        pool = {"status": "decoded", "owner_program": PUMPSWAP_PROGRAM,
                "idl_fields_complete": True, "base_mint": mint,
                "quote_mint": WSOL_MINT, "creator": expected["pool_authority"]}
        from analysis.security_fixture_decoder import derive_pump_bonding_curve_pda
        curve_address = derive_pump_bonding_curve_pda(mint)["address"]
        args = {"mint_address": mint, "curve": curve, "curve_address_matches": True,
                "curve_address": curve_address, "pool": pool,
                "pool_address": expected["pool_address"], "migration_transaction": None}
        self.assertEqual(verify_pumpswap_migration_pool(**args)["status"], "unknown")
        args["migration_transaction"] = {
            "status": "verified", "success": True, "instruction_program_id": PUMP_PROGRAM,
            "instruction_discriminator_hex": "9beae792ec9ea21e",
            "mint": mint, "curve_address": curve_address, "pool_address": expected["pool_address"],
            "signature": "MigrationSignature111", "slot": 12345,
        }
        args["pool_address"] = "WrongPoolAddress111"
        self.assertEqual(verify_pumpswap_migration_pool(**args)["status"], "unknown")

    def test_failed_sell_simulation_rejects(self):
        sellability = {"status": "simulated", "success": False}
        result = evaluate_security_facts(**facts(sellability=sellability))
        self.assertEqual(result["checks"]["sellability"]["status"], "fail")
        self.assertEqual(result["decision"], "reject")

    def test_sell_simulation_rejects_invalid_amount_or_slot(self):
        invalid_amounts = ("0", True, False, 1.5, "1.5", "-1", " 100", "")
        for amount in invalid_amounts:
            with self.subTest(amount=amount):
                sellability = dict(facts()["sellability"], input_amount_raw=amount)
                result = evaluate_security_facts(**facts(sellability=sellability))
                self.assertEqual(result["checks"]["sellability"]["status"], "unknown")
                self.assertEqual(result["decision"], "abstain")

        sellability = dict(facts()["sellability"], simulation_slot=True)
        result = evaluate_security_facts(**facts(sellability=sellability))
        self.assertEqual(result["checks"]["sellability"]["status"], "unknown")
        self.assertEqual(result["decision"], "abstain")

    def test_sell_simulation_must_match_exact_mint_account_quote_size_and_route(self):
        for field, wrong in (
            ("mint", "WrongMint111"), ("token_account", "WrongTokenAccount111"),
            ("quote_mint", "WrongQuote111"), ("input_amount_raw", "1001"),
            ("route_program_ids", ["Pool111", "Router111"]),
        ):
            with self.subTest(field=field):
                sellability = dict(facts()["sellability"], **{field: wrong})
                result = evaluate_security_facts(**facts(sellability=sellability))
                self.assertEqual(result["checks"]["sellability"]["status"], "unknown")
                self.assertEqual(result["decision"], "abstain")

    def test_sell_simulation_requires_matching_fresh_confirmed_snapshot(self):
        for overrides in (
            {"simulation_slot": 122}, {"simulation_slot": True},
            {"commitment": "processed"},
            {"expires_at": "2026-12-29T06:59:59+03:00"},
        ):
            with self.subTest(overrides=overrides):
                sellability = dict(facts()["sellability"], **overrides)
                result = evaluate_security_facts(**facts(sellability=sellability))
                self.assertEqual(result["checks"]["sellability"]["status"], "unknown")
                self.assertEqual(result["decision"], "abstain")

    def test_sell_simulation_accepts_exact_context_bound_fixture(self):
        result = evaluate_security_facts(**facts())
        self.assertEqual(result["checks"]["sellability"]["status"], "pass")
        self.assertEqual(result["checks"]["sellability"]["evidence"]["input_amount_raw"], "1000")

    def test_missing_sell_simulation_abstains(self):
        result = evaluate_security_facts(**facts(sellability=None))
        self.assertEqual(result["checks"]["sellability"]["status"], "unknown")
        self.assertEqual(result["decision"], "abstain")


if __name__ == "__main__":
    unittest.main()
