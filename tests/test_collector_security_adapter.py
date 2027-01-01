import unittest

from analysis.build_collector_security_evidence import collector_snapshot_to_decoder_input, build_records


MINT = "Mint111111111111111111111111111111111111"


class CollectorSecurityAdapterTests(unittest.TestCase):
    def snapshot(self, context_slot=105):
        return {
            "schema_version": "pumpfun-raw-account-state-snapshot-v1",
            "mint": MINT,
            "triggering_signature": "launch-signature",
            "triggering_slot": 100,
            "decision_slot": 103,
            "observed_at": "2027-01-01T10:00:03Z",
            "rpc_context_slot": context_slot,
            "status": "captured",
            "accounts": [{
                "address": MINT,
                "role": "mint",
                "status": "present",
                "owner": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
                "lamports": 1000000,
                "executable": False,
                "data_base64": "AQID",
                "data_length": 3,
            }],
        }

    def test_adapter_preserves_context_and_marks_non_historical_capture(self):
        adapted = collector_snapshot_to_decoder_input(self.snapshot())
        self.assertEqual(adapted["context"]["slot"], 105)
        self.assertEqual(adapted["captured_at"], "2027-01-01T10:00:03Z")
        self.assertEqual(adapted["capture_kind"],
                         "collector_rpc_context_snapshot_not_historical_decision_state")
        self.assertEqual(adapted["accounts"][0]["account"]["data"], ["AQID", "base64"])
        self.assertEqual(adapted["accounts"][0]["roles"][0]["mint"], MINT)

    def test_later_context_is_not_relabelled_as_decision_slot(self):
        record = build_records([self.snapshot(context_slot=105)])[0]
        self.assertEqual(record["observed_slot"], 105)
        self.assertEqual(record["observed_at"], "2027-01-01T10:00:03Z")
        self.assertEqual(record["contract_evaluation"]["status"], "abstain")

    def test_missing_accounts_remain_unknown(self):
        row = self.snapshot()
        row["accounts"] = []
        record = build_records([row])[0]
        self.assertEqual(record["observed_slot"], 105)
        self.assertEqual(record["contract_evaluation"]["status"], "abstain")

    def test_predecoded_collector_rows_are_used_without_changing_context(self):
        row = self.snapshot()
        decoded = {
            "mint": MINT,
            "triggering_signature": "launch-signature",
            "rpc_context_slot": 105,
            "observed_at": "2027-01-01T10:00:03Z",
            "items": [{
                "address": MINT,
                "role": "mint",
                "decoded": {"status": "unknown", "reason": "fixture_unknown"},
            }],
        }
        record = build_records([row], [decoded])[0]
        self.assertEqual(record["observed_slot"], 105)
        self.assertEqual(record["observed_at"], "2027-01-01T10:00:03Z")
        self.assertEqual(record["checks"]["mint_authority"]["status"], "unknown")
        self.assertEqual(record["contract_evaluation"]["status"], "abstain")


if __name__ == "__main__":
    unittest.main()
