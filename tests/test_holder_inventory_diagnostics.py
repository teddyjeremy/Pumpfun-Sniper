import base64, struct, unittest
from analysis.build_holder_inventory_diagnostics import build_holder_inventory_audit
from analysis.security_fixture_decoder import TOKEN_LEGACY, _b58encode

MINT = _b58encode(bytes(range(1, 33)))
OWNER_A = _b58encode(bytes(range(33, 65)))
OWNER_B = _b58encode(bytes(range(65, 97)))

def token_account(owner, amount):
    raw = bytearray(165)
    raw[:32] = bytes(range(1, 33))
    raw[32:64] = __import__("analysis.security_fixture_decoder", fromlist=["_b58decode"])._b58decode(owner)
    struct.pack_into("<Q", raw, 64, amount)
    raw[108] = 1
    return raw

def snapshot(observed="2027-01-01T00:00:01Z", context=100, slots_match=True):
    accounts = []
    for i, (owner, amount) in enumerate(((OWNER_A, 600), (OWNER_A, 100), (OWNER_B, 300))):
        raw = token_account(owner, amount)
        accounts.append({
            "address": _b58encode(bytes([100+i])*32),
            "token_program": "spl_token",
            "account_program_owner": TOKEN_LEGACY,
            "data_base64": base64.b64encode(raw).decode(),
            "data_length": len(raw),
        })
    return {
        "mint": MINT, "capture_id": "holder-snap-1",
        "observed_at": observed, "rpc_context_slot": context,
        "context_slots_match": slots_match, "status": "captured_diagnostic",
        "accounts": accounts,
    }

def decision(at="2027-01-01T00:00:02Z", slot=101):
    return {"type": "launch_filter_decision", "mint": MINT, "decision_at": at, "decision_slot": slot}

class HolderInventoryTests(unittest.TestCase):
    def test_decodes_accounts_and_aggregates_authorities_but_never_claims_supply(self):
        rows, audit = build_holder_inventory_audit(
            [snapshot()], [decision()],
            [{"mint": MINT, "creator_arg": OWNER_A}]
        )
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["token_accounts_decoded"], 3)
        self.assertEqual(row["unique_token_account_owners"], 2)
        self.assertEqual(row["owner_balance_summary"][0]["token_owner"], OWNER_A)
        self.assertEqual(row["owner_balance_summary"][0]["aggregate_balance_raw"], "700")
        self.assertEqual(row["immutable_launch_creator"], OWNER_A)
        self.assertEqual(row["observed_creator_authority_balance_raw"], "700")
        self.assertAlmostEqual(row["observed_creator_share_of_non_curve_balance"], 0.7)
        self.assertEqual(row["inventory_completeness"], "unknown")
        self.assertEqual(row["beneficial_ownership_status"], "unknown")
        self.assertEqual(row["circulating_supply_status"], "unknown")
        self.assertIsNone(row["market_cap_usd"])
        self.assertEqual(audit["distribution_pass_rows"], 0)

    def test_future_snapshot_is_excluded(self):
        rows, audit = build_holder_inventory_audit(
            [snapshot(observed="2027-01-01T00:00:03Z")], [decision()])
        self.assertEqual(rows, [])
        self.assertEqual(audit["rejection_reasons"]["inventory_not_observed_by_decision_time"], 1)

    def test_future_or_uncomparable_slot_is_excluded(self):
        rows, audit = build_holder_inventory_audit([snapshot(context=102)], [decision()])
        self.assertEqual(rows, [])
        self.assertEqual(audit["rejection_reasons"]["inventory_context_after_or_uncomparable_to_decision"], 1)

    def test_different_program_contexts_are_excluded(self):
        rows, audit = build_holder_inventory_audit([snapshot(slots_match=False)], [decision()])
        self.assertEqual(rows, [])
        self.assertEqual(audit["rejection_reasons"]["program_snapshots_not_comparable"], 1)

    def test_missing_decision_is_excluded(self):
        rows, audit = build_holder_inventory_audit([snapshot()], [])
        self.assertEqual(rows, [])
        self.assertEqual(audit["rejection_reasons"]["decision_missing"], 1)

if __name__ == "__main__":
    unittest.main()
