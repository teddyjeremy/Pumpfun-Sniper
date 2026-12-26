import unittest
from analysis.post_entry_chain_gap_audit import audit_gap


def event(mint, slot, x, y, sol, token, is_buy=True, line=None):
    return {
        "mint":mint,"slot":slot,"virtual_sol_reserves":x,
        "virtual_token_reserves":y,"sol_amount":sol,"token_amount":token,
        "is_buy":is_buy,"status":"successful","mayhem_mode":False,
        "_source_line":line,"signature":f"sig-{line}"
    }


class PostEntryChainGapAuditTests(unittest.TestCase):
    def test_later_raw_events_do_not_count_as_continuous_successors(self):
        mint="mint-A"
        entry=event(mint,10,110,90,10,10,True,1)
        later=event(mint,15,140,60,20,20,True,2)
        replay={"policies":{"adaptive_trailing_stop_v2":{"trades":[{
            "mint":mint,"entry_slot":10,"entry_source_line":1,
            "post_entry_chain_states":0
        }]}}}
        result=audit_gap([entry,later],replay)
        self.assertEqual(result["zero_continuous_post_entry_chain"],1)
        self.assertEqual(result["zero_chain_with_later_raw_events_but_no_direct_reserve_successor"],1)
        self.assertEqual(result["later_raw_event_count_median"],1)

    def test_exact_direct_successor_is_reported(self):
        mint="mint-B"
        entry=event(mint,10,110,90,10,10,True,1)
        # Buy's reconstructed pre-state is (110, 90), exactly entry post-state.
        later=event(mint,11,120,80,10,10,True,2)
        replay={"policies":{"adaptive_trailing_stop_v2":{"trades":[{
            "mint":mint,"entry_slot":10,"entry_source_line":1,
            "post_entry_chain_states":0
        }]}}}
        result=audit_gap([entry,later],replay)
        self.assertEqual(result["zero_chain_with_direct_successor_candidate"],1)

    def test_same_slot_exact_reserve_successor_is_accepted(self):
        mint="mint-D"
        entry=event(mint,10,110,90,10,10,True,1)
        successor=event(mint,10,120,80,10,10,True,2)
        replay={"policies":{"adaptive_trailing_stop_v2":{"trades":[{
            "mint":mint,"entry_slot":10,"entry_source_line":1,
            "post_entry_chain_states":0
        }]}}}
        result=audit_gap([entry,successor],replay)
        self.assertEqual(result["zero_chain_with_direct_successor_candidate"],1)
        self.assertEqual(result["rows"][0]["same_slot_direct_successor_candidates"],1)

    def test_same_slot_event_is_not_ordered_as_successor(self):
        mint="mint-C"
        entry=event(mint,10,110,90,10,10,True,1)
        same_slot=event(mint,10,120,80,10,10,True,2)
        replay={"policies":{"adaptive_trailing_stop_v2":{"trades":[{
            "mint":mint,"entry_slot":10,"entry_source_line":1,
            "post_entry_chain_states":0
        }]}}}
        result=audit_gap([entry,same_slot],replay)
        self.assertEqual(result["zero_chain_with_no_later_raw_trade_events"],1)


if __name__ == "__main__":
    unittest.main()
