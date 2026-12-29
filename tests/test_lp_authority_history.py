import unittest

from analysis.capture_lp_authority_history import AUTHORITY, summarize_history


class LpAuthorityHistoryTests(unittest.TestCase):
    def test_signer_is_detected_from_message_header(self):
        tx = {
            "slot": 123,
            "blockTime": 456,
            "transaction": {
                "signatures": ["signature-1"],
                "message": {
                    "header": {"numRequiredSignatures": 1},
                    "accountKeys": [AUTHORITY, "11111111111111111111111111111111"],
                    "instructions": [{"programIdIndex": 1}],
                },
            },
            "meta": {"innerInstructions": [], "loadedAddresses": {"writable": [], "readonly": []}},
        }
        summary = summarize_history([tx])
        self.assertEqual(summary["authority_in_account_keys"], 1)
        self.assertEqual(summary["authority_marked_signer"], 1)
        self.assertEqual(summary["signatures"], ["signature-1"])
        self.assertEqual(summary["authority_signer_transactions"][0]["slot"], 123)
        self.assertEqual(summary["top_program_ids"][0][0], "11111111111111111111111111111111")

    def test_authority_as_non_signer_does_not_prove_key_control(self):
        tx = {
            "slot": 124,
            "transaction": {
                "signatures": ["signature-2"],
                "message": {
                    "header": {"numRequiredSignatures": 1},
                    "accountKeys": ["payer", AUTHORITY],
                    "instructions": [],
                },
            },
            "meta": {"innerInstructions": []},
        }
        summary = summarize_history([tx])
        self.assertEqual(summary["authority_in_account_keys"], 1)
        self.assertEqual(summary["authority_marked_signer"], 0)

    def test_loaded_addresses_are_used_for_program_id_indices(self):
        tx = {
            "slot": 125,
            "transaction": {
                "signatures": ["signature-3"],
                "message": {
                    "header": {"numRequiredSignatures": 1},
                    "accountKeys": ["payer"],
                    "instructions": [{"programIdIndex": 1}],
                },
            },
            "meta": {
                "innerInstructions": [],
                "loadedAddresses": {"writable": ["loaded-writable"], "readonly": ["loaded-readonly"]},
            },
        }
        summary = summarize_history([tx])
        self.assertEqual(summary["top_program_ids"][0][0], "loaded-writable")


if __name__ == "__main__":
    unittest.main()
