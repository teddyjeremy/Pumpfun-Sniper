import unittest
from analysis.merge_recovered_trade_tape import build_ordered_tape

def live(sig,slot=10,tx=1,ix=0,inner=0,mint="M",ts=100):
    return {"mint":mint,"signature":sig,"slot":slot,"transaction_index":tx,"instruction_index":ix,
      "inner_instruction_index":inner,"timestamp":ts,"timestamp_basis":"local_confirmed_notification_receipt",
      "received_at":"2027-01-01T00:00:01Z","status":"successful","is_buy":True,"sol_amount":"100"}

def recovered(sig,slot=10,tx=1,ix=0,inner=0,mint="M",ts=100):
    return {"mint":mint,"signature":sig,"slot":slot,"transaction_index":tx,"instruction_index":ix,
      "inner_instruction_index":inner,"event_timestamp":ts,"timestamp_basis":"helius_parsed_events_chain_block_time",
      "status":"successful","decision_time_usable":False,"is_buy":False,"sol_amount":"200"}

class OrderedTapeTests(unittest.TestCase):
    def test_orders_by_chain_position_not_timestamp(self):
        rows,audit=build_ordered_tape([live("later",tx=2,ts=90),live("earlier",tx=1,ts=110)],[])
        self.assertEqual([r["signature"] for r in rows],["earlier","later"])
        self.assertEqual(audit["ordered_rows_written"],2)
    def test_live_duplicate_wins_over_recovered(self):
        rows,audit=build_ordered_tape([live("same")],[recovered("same")])
        self.assertEqual(len(rows),1); self.assertEqual(rows[0]["source_tape"],"live")
        self.assertEqual(rows[0]["received_at"],"2027-01-01T00:00:01Z")
        self.assertEqual(audit["deduplicated_rows"],1)
    def test_ambiguous_same_slot_missing_transaction_index_excluded(self):
        rows,audit=build_ordered_tape([live("a",tx=None),live("b",tx=None)],[])
        self.assertEqual(rows,[]); self.assertEqual(audit["ambiguous_rows_excluded"],2)
    def test_single_transaction_top_level_instructions_order_without_inner_index(self):
        rows,_=build_ordered_tape([live("a",ix=2,inner=None),live("a",ix=1,inner=None)],[])
        self.assertEqual([r["instruction_index"] for r in rows],[1,2])
    def test_inner_instruction_order_required_when_outer_index_repeats(self):
        rows,audit=build_ordered_tape([live("a",ix=1,inner=None),live("a",ix=1,inner=2)],[])
        self.assertEqual(rows,[]); self.assertEqual(audit["ambiguous_rows_excluded"],2)
    def test_recovered_rows_have_no_live_receipt_time(self):
        rows,_=build_ordered_tape([],[recovered("a")])
        self.assertEqual(len(rows),1); self.assertIsNone(rows[0]["received_at"])
    def test_non_historical_recovered_rows_rejected(self):
        bad=recovered("a"); bad["decision_time_usable"]=True
        rows,audit=build_ordered_tape([],[bad])
        self.assertEqual(rows,[])
        self.assertEqual(audit["rejected_rows_by_reason"]["recovered:recovered_trade_not_historical_success"],1)
if __name__=="__main__": unittest.main()
