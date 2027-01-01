import unittest
from analysis.normalize_recovered_trade_events import build_recovered_trade_events

PUMP = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"

def tx(signature, slot, tx_index=2, instructions=None):
    return {
        "signature": signature,
        "parserStatus": "OK",
        "recovery_source": "helius_parsed_events_scan",
        "gap_ids": [1],
        "matched_programs": [PUMP],
        "parsed": {
            "slot": slot, "transactionIndex": tx_index, "blockTime": 1005,
            "transactionStatus": "OK", "fee": 5000, "feePayer": "payer",
            "instructions": instructions or [{
                "programId": PUMP, "instructionName": "TradeEvent",
                "instructionIndex": 3, "innerInstructionIndex": 0,
                "decoded": {"args": {
                    "mint": "MintA", "user": "buyer", "creator": "creator",
                    "is_buy": True, "mayhem_mode": False, "sol_amount": "1000000",
                    "token_amount": "100", "virtual_sol_reserves": "1000000000",
                    "virtual_token_reserves": "1000000", "timestamp": 1005,
                }},
            }],
        },
    }

class RecoveredTradeEventTests(unittest.TestCase):
    def setUp(self):
        self.launches = [{"mint": "MintA", "signature": "launch", "slot": 90}]
        self.events = [{
            "type": "launch_block_time_observation", "mint": "MintA",
            "launch_block_time_seconds": 1000,
        }]

    def test_recovered_event_preserves_chain_order_and_provenance(self):
        rows, audit = build_recovered_trade_events([tx("trade", 100)], self.launches, self.events)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["launch_relative_order_status"], "after_launch_slot")
        self.assertEqual(row["elapsed_ms_from_launch_block_time"], 5000)
        self.assertIsNone(row["received_at"])
        self.assertFalse(row["decision_time_usable"])
        self.assertEqual(row["transaction_index"], 2)
        self.assertEqual(audit["decision_time_usable_rows"], 0)

    def test_same_slot_order_without_launch_index_remains_unknown(self):
        rows, _ = build_recovered_trade_events([tx("trade", 90)], self.launches, self.events)
        self.assertEqual(rows[0]["launch_relative_order_status"], "unknown_same_slot_transaction_order")

    def test_missing_launch_does_not_invent_candidate(self):
        rows, audit = build_recovered_trade_events([tx("trade", 100)], [], self.events)
        self.assertEqual(rows[0]["launch_relative_order_status"], "unknown_launch_not_in_live_launch_ledger")
        self.assertEqual(audit["trade_events_without_live_launch_ledger"], 1)

    def test_non_trade_event_ignored(self):
        item = tx("other", 100, instructions=[{
            "programId": PUMP, "instructionName": "buy", "decoded": {"args": {"mint": "MintA"}}
        }])
        rows, _ = build_recovered_trade_events([item], self.launches, self.events)
        self.assertEqual(rows, [])

    def test_missing_launch_block_time_does_not_infer_elapsed(self):
        rows, _ = build_recovered_trade_events([tx("trade", 100)], self.launches, [])
        self.assertIsNone(rows[0]["elapsed_ms_from_launch_block_time"])

if __name__ == "__main__":
    unittest.main()
