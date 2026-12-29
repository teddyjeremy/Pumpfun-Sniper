import base64
import json
import unittest
from pathlib import Path

from analysis.security_fixture_decoder import (
    TOKEN_LEGACY, TOKEN_2022, PUMP_PROGRAM, PUMPSWAP_PROGRAM,
    CURVE_DISCRIMINATOR, PUMPSWAP_POOL_DISCRIMINATOR,
    PUMP_IDL_BLOB_SHA, PUMPSWAP_IDL_BLOB_SHA,
    PUMP_BONDING_CURVE_IDL_LEN, PUMPSWAP_POOL_IDL_LEN,
    decode_mint_account, decode_bonding_curve_account,
    decode_pumpswap_pool_account, decode_token_account, decode_authority_account, decode_snapshot,
    METAPLEX_TOKEN_METADATA_PROGRAM, derive_metaplex_metadata_pda,
    derive_pump_bonding_curve_pda, derive_pumpswap_migration_pool_pda, WSOL_MINT, PUMPSWAP_PROGRAM,
    decode_metaplex_metadata_account, _b58decode,
)


def coption(tag, key_byte=0):
    return tag.to_bytes(4, "little") + bytes([key_byte]) * 32


def mint_base(mint_authority_tag=0, freeze_authority_tag=0):
    return (
        coption(mint_authority_tag, 7)
        + (123456).to_bytes(8, "little")
        + bytes([6, 1])
        + coption(freeze_authority_tag, 9)
    )


class SecurityFixtureDecoderTests(unittest.TestCase):
    def test_decoder_idl_pins_match_checked_in_manifest(self):
        manifest = json.loads(Path("strategy/idl/pump-public-docs.lock.json").read_text())
        self.assertEqual(manifest["programs"]["pump"]["git_blob_sha"], PUMP_IDL_BLOB_SHA)
        self.assertEqual(manifest["programs"]["pump_amm"]["git_blob_sha"], PUMPSWAP_IDL_BLOB_SHA)
        self.assertEqual(manifest["programs"]["pump"]["account_length_bytes_including_discriminator"], PUMP_BONDING_CURVE_IDL_LEN)
        self.assertEqual(manifest["programs"]["pump_amm"]["account_length_bytes_including_discriminator"], PUMPSWAP_POOL_IDL_LEN)

    def test_legacy_spl_mint_decodes_authorities_and_supply(self):
        raw = mint_base(0, 1)
        account = {"owner": TOKEN_LEGACY, "data": [base64.b64encode(raw).decode(), "base64"]}
        result = decode_mint_account(account)
        self.assertEqual(result["status"], "decoded")
        self.assertEqual(result["token_program"], "spl-token")
        self.assertEqual(result["mint_authority"]["state"], "none")
        self.assertEqual(result["freeze_authority"]["state"], "some")
        self.assertEqual(result["supply_raw"], "123456")
        self.assertEqual(result["decimals"], 6)

    def test_token2022_mint_metadata_pointer_is_decoded(self):
        raw = bytearray(166)
        raw[:82] = mint_base()
        raw[165] = 1
        pointer_value = bytes([1]) * 32 + bytes([2]) * 32
        raw.extend((18).to_bytes(2, "little") + (64).to_bytes(2, "little") + pointer_value)
        account = {"owner": TOKEN_2022, "data": [base64.b64encode(raw).decode(), "base64"]}
        result = decode_mint_account(account)
        self.assertEqual(result["status"], "decoded")
        pointer = result["metadata_pointer"]
        self.assertIsNotNone(pointer["authority"])
        self.assertIsNotNone(pointer["metadata_address"])
        self.assertEqual(result["extensions"][0]["semantic_decode"], "decoded")

    def test_token2022_token_metadata_decodes_update_authority_and_strings(self):
        mint = "11111111111111111111111111111111"
        metadata_value = (
            bytes(32) + bytes(32)
            + (4).to_bytes(4, "little") + b"Name"
            + (3).to_bytes(4, "little") + b"SYM"
            + (3).to_bytes(4, "little") + b"uri"
            + (0).to_bytes(4, "little")
        )
        raw = bytearray(166)
        raw[:82] = mint_base()
        raw[165] = 1
        raw.extend((19).to_bytes(2, "little") + len(metadata_value).to_bytes(2, "little") + metadata_value)
        account = {"owner": TOKEN_2022, "data": [base64.b64encode(raw).decode(), "base64"]}
        result = decode_mint_account(account, mint_address=mint)
        self.assertEqual(result["status"], "decoded", result)
        metadata = result["extensions"][0]["decoded"]
        self.assertIsNone(metadata["update_authority"])
        self.assertEqual(metadata["name"], "Name")
        self.assertEqual(metadata["symbol"], "SYM")
        self.assertEqual(metadata["uri"], "uri")
        self.assertTrue(result["metadata_mint_matches_account"])
        self.assertIsNone(result["metadata_update_authority"])

    def test_token_metadata_mint_mismatch_is_unknown(self):
        metadata_value = (
            bytes(32) + bytes([3]) * 32
            + (0).to_bytes(4, "little") * 3
            + (0).to_bytes(4, "little")
        )
        raw = bytearray(166)
        raw[:82] = mint_base()
        raw[165] = 1
        raw.extend((19).to_bytes(2, "little") + len(metadata_value).to_bytes(2, "little") + metadata_value)
        account = {"owner": TOKEN_2022, "data": [base64.b64encode(raw).decode(), "base64"]}
        self.assertEqual(decode_mint_account(account, mint_address="11111111111111111111111111111111")["status"], "unknown")

    def test_unknown_extension_region_stays_unknown(self):
        raw = bytearray(166)
        raw[:82] = mint_base()
        raw[165] = 2
        account = {"owner": TOKEN_2022, "data": [base64.b64encode(raw).decode(), "base64"]}
        self.assertEqual(decode_mint_account(account)["status"], "unknown")

    def test_unknown_extension_type_is_preserved_but_not_marked_decoded(self):
        raw = bytearray(166)
        raw[:82] = mint_base()
        raw[165] = 1
        raw.extend((99).to_bytes(2, "little") + (1).to_bytes(2, "little") + bytes([1]))
        account = {"owner": TOKEN_2022, "data": [base64.b64encode(raw).decode(), "base64"]}
        result = decode_mint_account(account)
        self.assertEqual(result["status"], "unknown")
        self.assertEqual(result["extensions"][0]["type_id"], 99)
        self.assertEqual(result["extensions"][0]["semantic_decode"], "not_implemented")

    def test_invalid_authority_option_tag_stays_unknown(self):
        raw = bytearray(mint_base())
        raw[:4] = (7).to_bytes(4, "little")
        account = {"owner": TOKEN_LEGACY, "data": [base64.b64encode(raw).decode(), "base64"]}
        self.assertEqual(decode_mint_account(account)["status"], "unknown")


    def test_pump_bonding_curve_pda_matches_solders_reference(self):
        try:
            from solders.pubkey import Pubkey
        except ImportError:
            self.skipTest("solders is installed only in the dedicated security contract workflow")
        mint = "So11111111111111111111111111111111111111112"
        derived = derive_pump_bonding_curve_pda(mint)
        reference, bump = Pubkey.find_program_address(
            [b"bonding-curve", bytes(Pubkey.from_string(mint))],
            Pubkey.from_string(PUMP_PROGRAM),
        )
        self.assertEqual(derived["address"], str(reference))
        self.assertEqual(derived["bump"], bump)

    def test_pumpswap_migration_pool_pda_matches_solders_reference(self):
        try:
            from solders.pubkey import Pubkey
        except ImportError:
            self.skipTest("solders is installed only in the dedicated security contract workflow")
        mint = "7LSsEoJGhLeZzGvDofTdNg7M3JttxQqGWNLo6vWMpump"
        program = Pubkey.from_string(PUMPSWAP_PROGRAM)
        mint_key = Pubkey.from_string(mint)
        authority, authority_bump = Pubkey.find_program_address(
            [b"pool-authority", bytes(mint_key)], Pubkey.from_string(PUMP_PROGRAM)
        )
        pool, pool_bump = Pubkey.find_program_address(
            [b"pool", bytes([0, 0]), bytes(authority), bytes(mint_key),
             bytes(Pubkey.from_string(WSOL_MINT))],
            program,
        )
        derived = derive_pumpswap_migration_pool_pda(mint)
        self.assertEqual(derived["pool_address"], "GseMAnNDvntR5uFePZ51yZBXzNSn7GdFPkfHwfr6d77J")
        self.assertEqual(derived["pool_authority"], str(authority))
        self.assertEqual(derived["pool_authority_bump"], authority_bump)
        self.assertEqual(derived["pool_address"], str(pool))
        self.assertEqual(derived["pool_bump"], pool_bump)

    def test_curve_decoder_verifies_supplied_mint_and_curve_pda(self):
        mint = "So11111111111111111111111111111111111111112"
        curve_address = derive_pump_bonding_curve_pda(mint)["address"]
        raw = bytearray(CURVE_DISCRIMINATOR)
        for n in (100, 200, 300, 400, 500):
            raw.extend(n.to_bytes(8, "little"))
        raw.append(0)
        raw.extend(bytes([0xAB]) * 32)
        raw.extend(bytes([0, 0]))
        raw.extend(bytes([0xCD]) * 32)
        raw.extend((10).to_bytes(8, "little"))
        raw.extend(bytes([0, 0]))
        raw.extend((11).to_bytes(8, "little"))
        raw.extend((12).to_bytes(8, "little"))
        raw.append(3)
        raw.extend((14).to_bytes(8, "little"))
        raw.extend((15).to_bytes(8, "little"))
        raw.extend((16).to_bytes(8, "little"))
        raw.extend((17).to_bytes(8, "little"))
        raw.extend(bytes([0xEF]) * 32)
        account = {"owner": PUMP_PROGRAM, "data": [base64.b64encode(raw).decode(), "base64"]}
        result = decode_bonding_curve_account(account, mint, curve_address)
        self.assertEqual(result["status"], "decoded")
        self.assertTrue(result["curve_pda_matches"])
        self.assertEqual(result["expected_curve_address"], curve_address)

    def test_curve_prefix_decodes_and_preserves_appended_fields(self):
        raw = bytearray(CURVE_DISCRIMINATOR)
        for n in (100, 200, 300, 400, 500):
            raw.extend(n.to_bytes(8, "little"))
        raw.append(1)
        raw.extend(bytes([0xAB]) * 32)
        account = {"owner": PUMP_PROGRAM, "data": [base64.b64encode(raw).decode(), "base64"]}
        result = decode_bonding_curve_account(account)
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["virtual_sol_reserves"], "200")
        self.assertTrue(result["complete"])
        self.assertFalse(result["idl_fields_complete"])
        self.assertEqual(result["reason"], "account_shorter_than_pinned_current_idl")

    def test_historical_150_byte_curve_is_partial_not_defaulted(self):
        raw = bytearray(CURVE_DISCRIMINATOR)
        for n in (100, 200, 300, 400, 500):
            raw.extend(n.to_bytes(8, "little"))
        raw.append(1)
        raw.extend(bytes([0xAB]) * 32)
        raw.extend(bytes([0, 0]))
        raw.extend(bytes([0xCD]) * 32)
        raw.extend((10).to_bytes(8, "little"))
        raw.extend(bytes([0, 0]))
        raw.extend((11).to_bytes(8, "little"))
        raw.extend((12).to_bytes(8, "little"))
        raw.append(3)
        raw.extend((14).to_bytes(8, "little"))
        self.assertEqual(len(raw), 150)
        account = {"owner": PUMP_PROGRAM, "data": [base64.b64encode(raw).decode(), "base64"]}
        result = decode_bonding_curve_account(account)
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["initial_virtual_quote_reserves_raw"], "14")
        self.assertIsNone(result["post_complete_base_out_raw"])
        self.assertIsNone(result["created_at_slot"])
        self.assertFalse(result["idl_fields_complete"])

    def test_bonding_curve_decodes_all_fields_from_pinned_idl(self):
        raw = bytearray(CURVE_DISCRIMINATOR)
        for n in (100, 200, 300, 400, 500):
            raw.extend(n.to_bytes(8, "little"))
        raw.append(1)
        raw.extend(bytes([0xAB]) * 32)
        raw.extend(bytes([0, 0]))
        raw.extend(bytes([0xCD]) * 32)
        raw.extend((10).to_bytes(8, "little"))
        raw.extend(bytes([0, 0]))
        raw.extend((11).to_bytes(8, "little"))
        raw.extend((12).to_bytes(8, "little"))
        raw.append(3)
        raw.extend((14).to_bytes(8, "little"))
        raw.extend((15).to_bytes(8, "little"))
        raw.extend((16).to_bytes(8, "little"))
        raw.extend((17).to_bytes(8, "little"))
        raw.extend(bytes([0xEF]) * 32)
        self.assertEqual(len(raw), 206)
        account = {"owner": PUMP_PROGRAM, "data": [base64.b64encode(raw).decode(), "base64"]}
        result = decode_bonding_curve_account(account)
        self.assertEqual(result["status"], "decoded")
        self.assertTrue(result["idl_fields_complete"])
        self.assertEqual(result["creator_fee_raw"], "11")
        self.assertEqual(result["protocol_fees_raw"], "12")
        self.assertEqual(result["depth"], 3)
        self.assertEqual(result["initial_virtual_quote_reserves_raw"], "14")
        self.assertEqual(result["post_complete_base_out_raw"], "15")
        self.assertEqual(result["post_complete_quote_in_raw"], "16")
        self.assertEqual(result["created_at_slot"], "17")
        self.assertEqual(len(result["tax_exempt_creator"]), 44)
        self.assertEqual(result["uninterpreted_trailing_bytes_after_idl_hex"], "")

    def test_pumpswap_pool_decodes_current_documented_layout(self):
        raw = bytearray(300)
        raw[:8] = PUMPSWAP_POOL_DISCRIMINATOR
        raw[8] = 254
        raw[9:11] = (0).to_bytes(2, "little")
        raw[11:43] = bytes([3]) * 32
        raw[43:75] = bytes([4]) * 32
        raw[75:107] = bytes([5]) * 32
        raw[107:139] = bytes([6]) * 32
        raw[139:171] = bytes([7]) * 32
        raw[171:203] = bytes([8]) * 32
        raw[203:211] = (123456).to_bytes(8, "little")
        raw[211:243] = bytes([9]) * 32
        raw[243] = 0
        raw[244] = 0
        raw[245:261] = (0).to_bytes(16, "little", signed=True)
        raw[261:269] = (30).to_bytes(8, "little")
        raw[269] = 0
        raw[270] = 1
        raw[271:279] = (1234).to_bytes(8, "little")
        raw[279:287] = (5678).to_bytes(8, "little")
        raw[287:300] = bytes([0xAA]) * 13
        account = {"owner": PUMPSWAP_PROGRAM, "data": [base64.b64encode(raw).decode(), "base64"]}
        result = decode_pumpswap_pool_account(account)
        self.assertEqual(result["status"], "decoded")
        self.assertEqual(result["index"], 0)
        self.assertEqual(result["lp_supply_recorded_raw"], "123456")
        self.assertEqual(result["creator_fee_bps_raw"], "30")
        self.assertTrue(result["is_holder_reward"])
        self.assertIn("current LP mint supply", result["lp_supply_semantics"])
        self.assertEqual(result["protocol_fees_raw"], "1234")
        self.assertEqual(result["creator_fees_raw"], "5678")
        self.assertEqual(len(result["uninterpreted_trailing_bytes_hex"]) // 2, 13)

    def test_shorter_historical_pumpswap_pool_is_partial(self):
        raw = bytearray(271)
        raw[:8] = PUMPSWAP_POOL_DISCRIMINATOR
        raw[243] = 0
        raw[244] = 0
        account = {"owner": PUMPSWAP_PROGRAM, "data": [base64.b64encode(raw).decode(), "base64"]}
        result = decode_pumpswap_pool_account(account)
        self.assertEqual(result["status"], "partial")
        self.assertIsNone(result["protocol_fees_raw"])
        self.assertIsNone(result["creator_fees_raw"])
        self.assertFalse(result["idl_fields_complete"])

    def test_pumpswap_pool_rejects_wrong_owner(self):
        account = {"owner": PUMP_PROGRAM, "data": [base64.b64encode(bytes(271)).decode(), "base64"]}
        self.assertEqual(decode_pumpswap_pool_account(account)["status"], "unknown")

    def test_spl_token_account_decodes_vault_balance_and_owner(self):
        raw = bytearray(165)
        raw[0:32] = bytes([1]) * 32
        raw[32:64] = bytes([2]) * 32
        raw[64:72] = (987654321).to_bytes(8, "little")
        raw[108] = 1
        account = {"owner": TOKEN_LEGACY, "data": [base64.b64encode(raw).decode(), "base64"]}
        result = decode_token_account(account)
        self.assertEqual(result["status"], "decoded_base_only")
        self.assertEqual(result["amount_raw"], "987654321")
        self.assertEqual(result["state"], "initialized")

    def test_sliced_token2022_account_with_larger_space_is_partial(self):
        raw = bytearray(165)
        raw[108] = 1
        account = {"owner": TOKEN_2022, "space": 210, "data": [base64.b64encode(raw).decode(), "base64"]}
        result = decode_token_account(account)
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["account_space"], 210)
        self.assertEqual(result["reason"], "token2022_token_account_extension_bytes_omitted")

    def test_token2022_immutable_owner_extension_decodes(self):
        raw = bytearray(170)
        raw[108] = 1
        raw[165] = 2
        raw[166:170] = (7).to_bytes(2, "little") + (0).to_bytes(2, "little")
        account = {"owner": TOKEN_2022, "space": 170, "data": [base64.b64encode(raw).decode(), "base64"]}
        result = decode_token_account(account)
        self.assertEqual(result["status"], "decoded")
        self.assertEqual(result["token2022_extensions"][0]["name"], "immutable_owner")

    def test_authority_account_metadata_does_not_claim_wallet_identity(self):
        account = {"owner": "11111111111111111111111111111111", "lamports": 0, "executable": False, "space": 0, "data": ["", "base64"]}
        result = decode_authority_account(account)
        self.assertEqual(result["status"], "account_metadata_only")
        self.assertIn("cannot distinguish an ordinary wallet", result["interpretation"])

    def test_wrong_program_owner_is_not_decoded(self):
        account = {"owner": "wrong", "data": [base64.b64encode(bytes(82)).decode(), "base64"]}
        self.assertEqual(decode_mint_account(account)["status"], "unknown")


    def _metaplex_metadata_bytes(self, mint, is_mutable=False):
        return (
            bytes([4]) + bytes([7]) * 32 + _b58decode(mint)
            + (24).to_bytes(4, "little") + b"Name" + bytes(20)
            + (8).to_bytes(4, "little") + b"SYM" + bytes(5)
            + (8).to_bytes(4, "little") + b"uri" + bytes(5)
            + (250).to_bytes(2, "little")
            + bytes([0]) + bytes([0, int(is_mutable)])
        )

    def test_metaplex_metadata_pda_matches_solders_reference(self):
        try:
            from solders.pubkey import Pubkey
        except ImportError:
            self.skipTest("solders is installed only in the dedicated security contract workflow")
        mint = "So11111111111111111111111111111111111111112"
        derived = derive_metaplex_metadata_pda(mint)
        reference, bump = Pubkey.find_program_address(
            [b"metadata", bytes(Pubkey.from_string(METAPLEX_TOKEN_METADATA_PROGRAM)),
             bytes(Pubkey.from_string(mint))],
            Pubkey.from_string(METAPLEX_TOKEN_METADATA_PROGRAM),
        )
        self.assertEqual(derived["address"], str(reference))
        self.assertEqual(derived["bump"], bump)

    def test_metaplex_metadata_account_decodes_and_verifies_pda(self):
        mint = "So11111111111111111111111111111111111111112"
        pda = derive_metaplex_metadata_pda(mint)["address"]
        raw = self._metaplex_metadata_bytes(mint, is_mutable=False)
        account = {"owner": METAPLEX_TOKEN_METADATA_PROGRAM,
                   "data": [base64.b64encode(raw).decode(), "base64"]}
        result = decode_metaplex_metadata_account(account, mint, pda)
        self.assertEqual(result["status"], "decoded", result)
        self.assertTrue(result["metadata_pda_matches"])
        self.assertEqual(result["mint"], mint)
        self.assertFalse(result["is_mutable"])
        self.assertEqual(result["name"], "Name")

    def test_metaplex_mutable_metadata_is_decoded_as_mutable(self):
        mint = "So11111111111111111111111111111111111111112"
        pda = derive_metaplex_metadata_pda(mint)["address"]
        raw = self._metaplex_metadata_bytes(mint, is_mutable=True)
        account = {"owner": METAPLEX_TOKEN_METADATA_PROGRAM,
                   "data": [base64.b64encode(raw).decode(), "base64"]}
        result = decode_metaplex_metadata_account(account, mint, pda)
        self.assertEqual(result["status"], "decoded")
        self.assertTrue(result["is_mutable"])

    def test_metaplex_metadata_rejects_wrong_account_address(self):
        mint = "So11111111111111111111111111111111111111112"
        account = {"owner": METAPLEX_TOKEN_METADATA_PROGRAM,
                   "data": [base64.b64encode(self._metaplex_metadata_bytes(mint)).decode(), "base64"]}
        result = decode_metaplex_metadata_account(account, mint, "11111111111111111111111111111111")
        self.assertEqual(result["status"], "unknown")
        self.assertFalse(result["metadata_pda_matches"])

    def test_metaplex_metadata_rejects_wrong_owner(self):
        mint = "So11111111111111111111111111111111111111112"
        pda = derive_metaplex_metadata_pda(mint)["address"]
        account = {"owner": TOKEN_LEGACY,
                   "data": [base64.b64encode(self._metaplex_metadata_bytes(mint)).decode(), "base64"]}
        result = decode_metaplex_metadata_account(account, mint, pda)
        self.assertEqual(result["status"], "unknown")
        self.assertEqual(result["reason"], "unexpected_metaplex_metadata_program_owner")

    def test_metaplex_metadata_mint_mismatch_is_unknown(self):
        mint = "So11111111111111111111111111111111111111112"
        other_mint = "11111111111111111111111111111111"
        pda = derive_metaplex_metadata_pda(mint)["address"]
        raw = self._metaplex_metadata_bytes(other_mint)
        account = {"owner": METAPLEX_TOKEN_METADATA_PROGRAM,
                   "data": [base64.b64encode(raw).decode(), "base64"]}
        result = decode_metaplex_metadata_account(account, mint, pda)
        self.assertEqual(result["status"], "unknown")
        self.assertEqual(result["reason"], "metaplex_metadata_mint_mismatch")

    def test_snapshot_decodes_explicit_metaplex_metadata_role(self):
        mint = "So11111111111111111111111111111111111111112"
        pda = derive_metaplex_metadata_pda(mint)["address"]
        raw = self._metaplex_metadata_bytes(mint)
        snapshot = {
            "capture_kind": "fixture", "provider": "fixture", "method": "fixture",
            "context": {"slot": 10},
            "accounts": [{
                "address": pda, "mint": mint,
                "account": {"owner": METAPLEX_TOKEN_METADATA_PROGRAM,
                            "data": [base64.b64encode(raw).decode(), "base64"]},
                "roles": [{"role": "metaplex_metadata", "mint": mint}],
            }],
        }
        decoded = decode_snapshot(snapshot)
        self.assertEqual(decoded["items"][0]["decoded"]["status"], "decoded")
        self.assertTrue(decoded["items"][0]["decoded"]["metadata_pda_matches"])

    def test_snapshot_output_never_claims_security_pass(self):
        snapshot = {
            "capture_kind": "current_state_not_historical_state",
            "provider": "fixture",
            "method": "fixture",
            "context": {"slot": 10},
            "accounts": [],
        }
        decoded = decode_snapshot(snapshot)
        self.assertIn("not policy decisions", decoded["interpretation"])


if __name__ == "__main__":
    unittest.main()
