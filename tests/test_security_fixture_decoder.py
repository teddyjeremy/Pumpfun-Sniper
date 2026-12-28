import base64
import json
import unittest

from analysis.security_fixture_decoder import (
    TOKEN_LEGACY, TOKEN_2022, PUMP_PROGRAM, CURVE_DISCRIMINATOR,
    decode_mint_account, decode_bonding_curve_account, decode_snapshot,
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

    def test_curve_prefix_decodes_and_preserves_appended_fields(self):
        raw = bytearray(CURVE_DISCRIMINATOR)
        for n in (100, 200, 300, 400, 500):
            raw.extend(n.to_bytes(8, "little"))
        raw.append(1)
        raw.extend(bytes([0xAB]) * 32)
        account = {"owner": PUMP_PROGRAM, "data": [base64.b64encode(raw).decode(), "base64"]}
        result = decode_bonding_curve_account(account)
        self.assertEqual(result["status"], "decoded")
        self.assertEqual(result["virtual_sol_reserves"], "200")
        self.assertTrue(result["complete"])
        self.assertEqual(result["trailing_bytes_length"], 32)

    def test_wrong_program_owner_is_not_decoded(self):
        account = {"owner": "wrong", "data": [base64.b64encode(bytes(82)).decode(), "base64"]}
        self.assertEqual(decode_mint_account(account)["status"], "unknown")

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
