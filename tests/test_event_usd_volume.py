import unittest
from analysis.build_event_usd_volume import reconstruct

def event(ts,lamports=1_000_000_000,sig="s",mint="M",slot=10,tx=1,ix=0,inner=0):
    return {"mint":mint,"signature":sig,"slot":slot,"transaction_index":tx,
      "instruction_index":ix,"inner_instruction_index":inner,"chain_timestamp_seconds":ts,
      "sol_amount":str(lamports),"quote_mint":"So11111111111111111111111111111111111111112",
      "is_buy":True,"status":"successful","source_tape":"live"}

def oracle(ts,price=100):
    return {"status":"pass","provider":"pyth_hermes","observed_at":f"1970-01-01T00:00:{ts:02d}Z",
      "price_usd":price,"feed_id":"a"*64,"received_at":f"1970-01-01T00:00:{ts:02d}Z"}

class EventUsdVolumeTests(unittest.TestCase):
    def test_converts_lamports_using_latest_prior_oracle(self):
        rows,windows,audit=reconstruct([event(10,2_000_000_000)],[oracle(9,100)])
        self.assertEqual(rows[0]["usd_volume"],200)
        self.assertEqual(rows[0]["sol_usd_age_seconds"],1)
        self.assertEqual(windows[0]["volume_30s_usd_observed"],200)
        self.assertEqual(windows[0]["sample_coverage"],"unknown")
        self.assertEqual(audit["production_market_evidence_rows"],0)
    def test_future_oracle_never_used(self):
        rows,_,_=reconstruct([event(10)],[oracle(11,200)])
        self.assertIsNone(rows[0]["usd_volume"])
        self.assertEqual(rows[0]["oracle_status"],"no_prior_oracle_observation")
    def test_stale_oracle_rejected(self):
        rows,_,_=reconstruct([event(10)],[oracle(7)])
        self.assertIsNone(rows[0]["usd_volume"])
        self.assertEqual(rows[0]["oracle_status"],"oracle_stale_for_event")
    def test_non_sol_quote_rejected(self):
        row=event(10);row["quote_mint"]="USDC"
        rows,_,audit=reconstruct([row],[oracle(10)])
        self.assertEqual(rows,[])
        self.assertEqual(audit["event_rejections"]["non_sol_quote_event"],1)
    def test_missing_oracle_makes_window_unknown(self):
        _,windows,_=reconstruct([event(10),event(20,sig="s2",ix=1)],[oracle(10)])
        self.assertEqual(windows[-1]["sample_coverage"],"unknown")
        self.assertEqual(windows[-1]["oracle_missing_event_count"],1)
    def test_same_slot_missing_transaction_index_fails_window(self):
        rows,windows,_=reconstruct([event(10,sig="a",tx=None),event(10,sig="b",tx=None,ix=1)],[oracle(10)])
        self.assertTrue(all(r["usd_volume"] is None for r in rows))
        self.assertEqual(windows[-1]["sample_coverage"],"fail")
    def test_independent_coverage_proof_required(self):
        proof={"mint":"M","window_start":"1969-12-31T23:59:40Z",
          "window_end":"1970-01-01T00:00:10Z","status":"pass",
          "proof_type":"provider_bounded_scan_and_live_watermark","source_record_id":"proof-1"}
        _,windows,_=reconstruct([event(10)],[oracle(10)],[proof])
        self.assertEqual(windows[0]["sample_coverage"],"complete")
    def test_sell_and_buy_both_count_gross_volume(self):
        sell=event(10,1_000_000_000,sig="sell");sell["is_buy"]=False
        rows,windows,_=reconstruct([event(9,2_000_000_000),sell],[oracle(9),oracle(10)])
        self.assertAlmostEqual(windows[-1]["volume_30s_usd_observed"],300)
        self.assertEqual({r["trade_side"] for r in rows},{"buy","sell"})


    def test_missing_quote_mint_is_not_assumed_to_be_sol(self):
        row=event(10);row["quote_mint"]=None
        rows,_,audit=reconstruct([row],[oracle(10)])
        self.assertEqual(rows,[])
        self.assertEqual(audit["event_rejections"]["non_sol_quote_event"],1)
    def test_conflicting_oracle_prices_at_same_publish_time_are_rejected(self):
        rows,_,audit=reconstruct([event(10)],[oracle(9,100),oracle(9,101)])
        self.assertIsNone(rows[0]["usd_volume"])
        self.assertEqual(audit["oracle_rejections"]["conflicting_oracle_publication_timestamp"],2)
    def test_chain_timestamp_regression_fails_window_instead_of_resorting_by_time(self):
        first=event(10,sig="first",slot=10,tx=1)
        second=event(9,sig="second",slot=11,tx=1,ix=0)
        rows,windows,_=reconstruct([first,second],[oracle(8),oracle(9),oracle(10)])
        self.assertTrue(all(r["usd_volume"] is None for r in rows))
        self.assertTrue(all(w["sample_coverage"]=="fail" for w in windows))
\nif __name__=="__main__":unittest.main()
