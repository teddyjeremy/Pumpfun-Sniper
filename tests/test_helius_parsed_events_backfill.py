import unittest
from analysis.helius_parsed_events_backfill import event_key, extract_trade_events, select_targets


class HeliusParsedEventsBackfillTests(unittest.TestCase):
    def test_extracts_trade_event_with_chain_and_order_metadata(self):
        transaction = {
            "signature":"sig-1","transactionIndex":12,
            "parsed":{
                "slot":100,"blockTime":1700000000,"transactionStatus":"OK",
                "instructions":[
                    {"programId":"6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P",
                     "instructionName":"buy_v2"},
                    {"programId":"6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P",
                     "instructionName":"TradeEvent","instructionIndex":2,
                     "innerInstructionIndex":4,
                     "decoded":{"args":{"mint":"mint-1","user":"wallet-1","is_buy":True,
                         "sol_amount":"10","token_amount":"20","virtual_sol_reserves":"110",
                         "virtual_token_reserves":"90","creator":"creator-1"}}}
                ]
            }
        }
        rows=extract_trade_events(transaction,"mint-1")
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["transaction_index"],12)
        self.assertEqual(rows[0]["instruction_index"],2)
        self.assertEqual(rows[0]["inner_instruction_index"],4)
        self.assertEqual(rows[0]["timestamp_basis"],"helius_parsed_events_block_time")

    def test_wrong_mint_event_is_not_appended(self):
        transaction={"signature":"sig","parsed":{"slot":1,"transactionStatus":"OK",
            "instructions":[{"programId":"6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P",
                "instructionName":"TradeEvent","decoded":{"args":{"mint":"other","is_buy":True}}}]}}
        self.assertEqual(extract_trade_events(transaction,"mint-1"),[])

    def test_event_key_deduplicates_identical_trade_payload(self):
        row={"mint":"mint","signature":"sig","is_buy":True,"sol_amount":"10",
             "token_amount":"20","virtual_sol_reserves":"110","virtual_token_reserves":"90"}
        self.assertEqual(event_key(row),event_key(dict(row)))

    def test_selects_disconnected_mints_with_most_later_raw_events(self):
        raw=[
            {"mint":"mint-a","slot":10,"status":"successful","virtual_sol_reserves":"110",
             "virtual_token_reserves":"90","sol_amount":"10","token_amount":"10","is_buy":True},
            {"mint":"mint-a","slot":15,"status":"successful","virtual_sol_reserves":"140",
             "virtual_token_reserves":"60","sol_amount":"20","token_amount":"20","is_buy":True},
        ]
        replay={"policies":{"adaptive_trailing_stop_v2":{"trades":[
            {"mint":"mint-a","entry_slot":10,"entry_source_line":1,"post_entry_chain_states":0}
        ]}}}
        selected=select_targets(raw,replay,1)
        self.assertEqual(len(selected),1)
        self.assertEqual(selected[0]["mint"],"mint-a")
        self.assertEqual(selected[0]["entry_slot"],10)


if __name__ == "__main__":
    unittest.main()
