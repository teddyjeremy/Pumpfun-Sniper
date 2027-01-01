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


    def test_applies_latest_pre_decision_account_update(self):
        initial = snapshot()
        first = initial["accounts"][0]
        raw = token_account(OWNER_B, 50)
        update = {
            "mint": MINT, "account": first["address"], "role": "holder_token_account",
            "received_at": "2027-01-01T00:00:01.500Z", "context_slot": 101,
            "status": "present",
            "value": {"owner": TOKEN_LEGACY, "lamports": 2039280,
                      "data_base64": base64.b64encode(raw).decode(), "data_encoding": "base64"}
        }
        rows, _ = build_holder_inventory_audit([initial], [decision()], [], [update])
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["account_updates_applied"], 1)
        self.assertEqual(row["observed_total_token_balance_raw"], "450")
        self.assertEqual(row["owner_balance_summary"][0]["token_owner"], OWNER_B)
        self.assertEqual(row["owner_balance_summary"][0]["aggregate_balance_raw"], "350")
        self.assertEqual(row["inventory_completeness"], "unknown")

    def test_excludes_account_update_received_after_decision(self):
        initial = snapshot()
        raw = token_account(OWNER_B, 50)
        update = {
            "mint": MINT, "account": initial["accounts"][0]["address"],
            "role": "holder_token_account", "received_at": "2027-01-01T00:00:03Z",
            "context_slot": 101, "status": "present",
            "value": {"owner": TOKEN_LEGACY, "data_base64": base64.b64encode(raw).decode()}
        }
        rows, _ = build_holder_inventory_audit([initial], [decision()], [], [update])
        self.assertEqual(rows[0]["account_updates_applied"], 0)
        self.assertEqual(rows[0]["observed_total_token_balance_raw"], "1000")

    def test_rejects_conflicting_same_slot_account_updates(self):
        initial = snapshot()
        raw_a, raw_b = token_account(OWNER_A, 50), token_account(OWNER_B, 75)
        base = {
            "mint": MINT, "account": initial["accounts"][0]["address"],
            "role": "holder_token_account", "received_at": "2027-01-01T00:00:01.500Z",
            "context_slot": 101, "status": "present", "value": {"owner": TOKEN_LEGACY}
        }
        updates = [
            {**base, "value": {**base["value"], "data_base64": base64.b64encode(raw_a).decode()}},
            {**base, "value": {**base["value"], "data_base64": base64.b64encode(raw_b).decode()}}
        ]
        rows, _ = build_holder_inventory_audit([initial], [decision()], [], updates)
        self.assertEqual(rows[0]["account_updates_ambiguous"], 1)
        self.assertEqual(rows[0]["observed_total_token_balance_raw"], "1000")

    def test_discovers_post_snapshot_transfer_accounts_without_inventing_balances(self):
        initial = snapshot()
        transfer_events = [{
            "mint": MINT, "signature": "TransferSig", "slot": 101,
            "transaction_index": 4, "received_at": "2027-01-01T00:00:01.700Z",
            "transaction_status": "successful",
            "from_token_account": initial["accounts"][0]["address"], "to_token_account": "NewBuyerAta",
            "from_user_account": "CurveAuthority", "to_user_account": OWNER_B,
            "raw_token_amount": {"tokenAmount": "900", "decimals": 0},
        }]
        rows, _ = build_holder_inventory_audit(
            [initial], [decision()], [], [], transfer_events
        )
        row = rows[0]
        self.assertEqual(row["transfer_discovered_token_account_count"], 1)
        discovered = row["transfer_discovered_token_accounts"][0]
        self.assertEqual(discovered["token_account"], "NewBuyerAta")
        self.assertEqual(discovered["observed_token_account_authority"], OWNER_B)
        self.assertEqual(discovered["first_seen_slot"], 101)
        # The transfer is evidence of an address/authority, not a complete
        # account ledger. It must not be added to baseline balances.
        self.assertEqual(row["observed_total_token_balance_raw"], "1000")
        self.assertEqual(row["inventory_completeness"], "unknown")
        self.assertEqual(row["circulating_supply_status"], "unknown")

    def test_discovers_complete_historical_scan_transfer_without_counting_balance(self):
        historical = [{
            "mint": MINT, "signature": "HistoricalTransfer", "slot": 101,
            "block_time": 1798761601,
            "from_token_account": snapshot()["accounts"][0]["address"],
            "to_token_account": "HistoricalBuyerAta",
            "from_user_account": "CurveAuthority", "to_user_account": OWNER_B,
            "source": "helius_parsed_events_scan_mint_token_accounts_all",
            "history_scan_complete": True,
        }]
        rows, _ = build_holder_inventory_audit(
            [snapshot()], [decision(at="2027-01-01T00:00:02Z", slot=102)],
            [], [], [], historical
        )
        discovered = rows[0]["transfer_discovered_token_accounts"]
        self.assertEqual(len(discovered), 1)
        self.assertEqual(discovered[0]["token_account"], "HistoricalBuyerAta")
        self.assertEqual(discovered[0]["historical_scan_rows"], 1)
        self.assertEqual(rows[0]["observed_total_token_balance_raw"], "1000")
        self.assertEqual(rows[0]["inventory_completeness"], "unknown")

    def test_historical_transfer_scan_excludes_same_decision_slot_and_incomplete_scan(self):
        base = {
            "mint": MINT, "signature": "Historical", "block_time": 1798761601,
            "from_token_account": "SourceAta", "to_token_account": "NewAta",
            "to_user_account": OWNER_B,
            "source": "helius_parsed_events_scan_mint_token_accounts_all",
        }
        rows, _ = build_holder_inventory_audit(
            [snapshot()], [decision(at="2027-01-01T00:00:02Z", slot=102)],
            [], [], [], [
                {**base, "slot": 102, "history_scan_complete": True},
                {**base, "signature": "Incomplete", "slot": 101, "history_scan_complete": False},
            ]
        )
        self.assertEqual(rows[0]["transfer_discovered_token_account_count"], 0)

    def test_transfer_discovery_excludes_future_and_baseline_slot_events(self):
        transfer_events = [
            {"mint": MINT, "signature": "Future", "slot": 102,
             "received_at": "2027-01-01T00:00:01.500Z",
             "transaction_status": "successful",
             "to_token_account": "FutureAta", "to_user_account": OWNER_B},
            {"mint": MINT, "signature": "Baseline", "slot": 100,
             "received_at": "2027-01-01T00:00:01.500Z",
             "transaction_status": "successful",
             "to_token_account": "BaselineAta", "to_user_account": OWNER_B},
        ]
        rows, _ = build_holder_inventory_audit(
            [snapshot()], [decision()], [], [], transfer_events
        )
        self.assertEqual(rows[0]["transfer_discovered_token_account_count"], 0)

    def test_missing_decision_is_excluded(self):
        rows, audit = build_holder_inventory_audit([snapshot()], [])
        self.assertEqual(rows, [])
        self.assertEqual(audit["rejection_reasons"]["decision_missing"], 1)

if __name__ == "__main__":
    unittest.main()
