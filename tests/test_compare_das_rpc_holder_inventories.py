import base64
import unittest
from analysis.compare_das_rpc_holder_inventories import compare_inventory


def rpc_snapshot(slot=500, amount=123):
    raw = bytearray(165)
    raw[64:72] = amount.to_bytes(8, "little")
    return {
        "rpc_context_slot": slot, "context_slots_match": True,
        "programs": {
            "spl_token": {"rpc_method": "getProgramAccounts", "context_slot": slot, "returned_account_count": 1},
            "token_2022": {"rpc_method": "getProgramAccounts", "context_slot": slot, "returned_account_count": 0},
        },
        "accounts": [{"address": "AccountA", "token_program": "spl_token",
                      "data_base64": base64.b64encode(raw).decode(), "data_length": 165}],
    }


def das(slot=500, amount="123"):
    return ({"mint": "MintA", "last_indexed_slot": slot,
             "indexed_view_status": "all_reported_pages_reconciled_through_last_indexed_slot",
             "total_reported": 1, "returned_account_count": 1},
            [{"mint": "MintA", "address": "AccountA", "owner": "1" * 32, "amount_raw": amount}])


class DasRpcComparisonTests(unittest.TestCase):
    def test_slot_aligned_exact_match(self):
        audit, rows = das()
        result = compare_inventory(audit, rows, rpc_snapshot())
        self.assertEqual(result["comparison_status"], "match")
        self.assertTrue(result["balance_comparison_performed"])
        self.assertEqual(result["provider_enumeration_completeness"], "unknown")

    def test_slot_mismatch_is_diagnostic_only(self):
        audit, rows = das(slot=501)
        result = compare_inventory(audit, rows, rpc_snapshot(slot=500, amount=999))
        self.assertEqual(result["comparison_status"], "not_slot_aligned_diagnostic_only")
        self.assertFalse(result["balance_comparison_performed"])

    def test_aligned_balance_mismatch(self):
        audit, rows = das(amount="124")
        result = compare_inventory(audit, rows, rpc_snapshot())
        self.assertEqual(result["comparison_status"], "mismatch")
        self.assertEqual(result["balance_mismatch_count"], 1)

    def test_aligned_owner_mismatch(self):
        audit, rows = das()
        rows[0]["owner"] = "OwnerDifferent"
        result = compare_inventory(audit, rows, rpc_snapshot())
        self.assertEqual(result["comparison_status"], "mismatch")
        self.assertEqual(result["balance_mismatch_count"], 1)

    def test_incomplete_das_blocks(self):
        audit, rows = das()
        audit["indexed_view_status"] = "unknown"
        result = compare_inventory(audit, rows, rpc_snapshot())
        self.assertEqual(result["comparison_status"], "unknown_das_inventory_incomplete")

    def test_invalid_rpc_program_counts_block(self):
        audit, rows = das()
        snap = rpc_snapshot()
        snap["programs"]["token_2022"]["returned_account_count"] = 1
        result = compare_inventory(audit, rows, snap)
        self.assertEqual(result["comparison_status"], "unknown_rpc_snapshot_invalid")


if __name__ == "__main__":
    unittest.main()
