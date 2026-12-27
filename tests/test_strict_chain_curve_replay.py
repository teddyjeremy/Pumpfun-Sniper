import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "analysis" / "strict-chain-curve-replay.py"
spec = importlib.util.spec_from_file_location("strict_chain_curve_replay", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def make_trade(mint, sig, wallet, slot, ms, buy, xpre, ypre, sol, tok, creator="Creator"):
    xpost = xpre + sol if buy else xpre - sol
    ypost = ypre - tok if buy else ypre + tok
    return {
        "mint":mint,"signature":sig,"user":wallet,"creator":creator,
        "slot":slot,"elapsed_ms":ms,"status":"successful","mayhem_mode":False,
        "is_buy":buy,"sol_amount":str(sol),"token_amount":str(tok),
        "virtual_sol_reserves":str(xpost),"virtual_token_reserves":str(ypost),
        "fee_basis_points":95,"creator_fee_basis_points":0
    }, {"signature":sig,"slot":slot,"elapsed_ms":ms,"is_buy":buy,
         "user":wallet,"creator":creator,"sol_amount":str(sol),"token_amount":str(tok),
         "pre_state":[xpre,ypre],"post_state":[xpost,ypost],
         "fee_basis_points":95,"creator_fee_basis_points":0}

class StrictChainReplayTests(unittest.TestCase):
    def run_fixture(self, trades, chain_events, screen_mode="frozen", exit_horizon_ms=10_000, fee_mode="fixed", launch_creators=None, max_hold_ms=0):
        with tempfile.TemporaryDirectory() as tmp:
            raw=Path(tmp)/"trade_events.jsonl"
            chains=Path(tmp)/"reserve_chains.jsonl"
            with raw.open("w",encoding="utf-8") as f:
                for r in trades: f.write(json.dumps(r)+"\n")
            # Chain input_line references physical source line numbers.
            for e in chain_events:
                e["input_line"] = next(i for i,r in enumerate(trades,1) if r["signature"]==e["signature"])
            chains.write_text(json.dumps({"component_id":"M:1","status":"linear","events":chain_events})+"\n",encoding="utf-8")
            creators = (launch_creators if launch_creators is not None
                        else {trades[0]["mint"]: trades[0].get("creator")})
            return mod.replay(raw,chains,1.0,58.0,65000,95,100,
                              screen_mode,exit_horizon_ms,fee_mode,creators,max_hold_ms)

    def fixture(self, include_exit=True):
        mint="MintA"; x=30_000_000_000; y=1_000_000_000_000_000
        trades=[]; chain=[]
        specs=[
            ("early-a","WalletA",10,500,True,400_000_000,10_000_000_000),
            ("early-b","WalletB",11,1800,True,300_000_000,9_000_000_000),
            ("entry","WalletC",13,2200,True,100_000_000,3_000_000_000),
        ]
        if include_exit:
            specs.append(("later","WalletD",14,2400,True,4_000_000_000,110_000_000_000_000))
        for sig,wallet,slot,ms,buy,sol,tok in specs:
            r,e=make_trade(mint,sig,wallet,slot,ms,buy,x,y,sol,tok)
            trades.append(r); chain.append(e); x,y=e["post_state"]
        return trades,chain

    def test_event_fee_mode_uses_each_trade_event_fee_schedule(self):
        trades,chain=self.fixture(True)
        for row in trades:
            row["creator_fee_basis_points"]=30
        # Reserve-chain rows omit fee fields; exit fees must join the raw TradeEvent by input_line.
        result=self.run_fixture(trades,chain,"all",10_000,"event")
        self.assertEqual(result["summary"]["fee_mode"],"event")
        self.assertEqual(result["summary"]["resolved_TP_SL"],1)
        self.assertEqual(result["trades"][0]["entry_fee_bps"],125)
        self.assertEqual(result["trades"][0]["exit_fee_bps"],125)

    def test_event_fee_mode_uses_embedded_chain_fee_when_line_join_misses(self):
        trades,chain=self.fixture(True)
        for row in trades:
            row["creator_fee_basis_points"]=30
        for event in chain:
            event["creator_fee_basis_points"]=30
            event["input_line"]=999999
        result=self.run_fixture(trades,chain,"all",10_000,"event")
        self.assertEqual(result["summary"]["resolved_TP_SL"],1)
        self.assertEqual(result["trades"][0]["entry_fee_bps"],125)
        self.assertEqual(result["trades"][0]["exit_fee_bps"],125)

    def test_event_fee_mode_fails_closed_when_entry_fee_is_missing(self):
        trades,chain=self.fixture(True)
        trades[2]["creator_fee_basis_points"]=None
        result=self.run_fixture(trades,chain,"all",10_000,"event")
        self.assertEqual(result["summary"]["entry_attempts"],1)
        self.assertEqual(result["trades"][0]["status"],"unresolved")
        self.assertEqual(result["trades"][0]["reason"],"entry_fee_schedule_missing")

    def test_all_mode_labels_mint_without_early_flow_screen(self):
        trades,chain=self.fixture(True)
        result=self.run_fixture(trades,chain,"all")
        self.assertEqual(result["summary"]["screen_mode"],"all")
        self.assertEqual(result["summary"]["entry_attempts"],1)
        self.assertEqual(result["trades"][0]["exit"],"TP")



    def test_exit_can_resolve_after_entry_window_when_horizon_is_unbounded(self):
        mint="MintLateExit"; x=30_000_000_000; y=1_000_000_000_000_000
        trades=[]; chain=[]
        specs=[
            ("early-a","WalletA",10,500,True,400_000_000,10_000_000_000),
            ("early-b","WalletB",11,1800,True,300_000_000,9_000_000_000),
            ("entry","WalletC",13,2200,True,100_000_000,3_000_000_000),
            ("late-exit","WalletD",20,12000,True,4_000_000_000,110_000_000_000_000),
        ]
        for sig,wallet,slot,ms,buy,sol,tok in specs:
            row,event=make_trade(mint,sig,wallet,slot,ms,buy,x,y,sol,tok)
            trades.append(row); chain.append(event); x,y=event["post_state"]
        bounded=self.run_fixture(trades,chain,"all",10_000)
        unbounded=self.run_fixture(trades,chain,"all",0)
        self.assertEqual(bounded["summary"]["entry_attempts"],1)
        self.assertEqual(bounded["summary"]["resolved_TP_SL"],0)
        self.assertEqual(unbounded["summary"]["entry_attempts"],1)
        self.assertEqual(unbounded["summary"]["resolved_TP_SL"],1)
        self.assertEqual(unbounded["trades"][0]["entry_ms"],2200)
        self.assertEqual(unbounded["trades"][0]["exit_ms"],12000)

    def test_entry_after_10s_is_not_selected_even_with_unbounded_exit_horizon(self):
        mint="MintLateEntry"; x=30_000_000_000; y=1_000_000_000_000_000
        trades=[]; chain=[]
        specs=[
            ("early-a","WalletA",10,500,True,400_000_000,10_000_000_000),
            ("early-b","WalletB",11,1800,True,300_000_000,9_000_000_000),
            ("late-buy","WalletC",20,12000,True,100_000_000,3_000_000_000),
        ]
        for sig,wallet,slot,ms,buy,sol,tok in specs:
            row,event=make_trade(mint,sig,wallet,slot,ms,buy,x,y,sol,tok)
            trades.append(row); chain.append(event); x,y=event["post_state"]
        result=self.run_fixture(trades,chain,"all",0)
        self.assertEqual(result["summary"]["entry_attempts"],1)
        self.assertEqual(result["trades"][0]["reason"],"no_external_buy_after_two_slot_wait")

    def test_all_mode_bypasses_frozen_early_flow_screen(self):
        mint="MintCreatorOnly"
        x=30_000_000_000; y=1_000_000_000_000_000
        trades=[]; chain=[]
        specs=[
            ("creator-early","Creator",10,500,True,400_000_000,10_000_000_000),
            ("external-entry","WalletC",13,2200,True,100_000_000,3_000_000_000),
            ("external-later","WalletD",14,2400,True,4_000_000_000,110_000_000_000_000),
        ]
        for sig,wallet,slot,ms,buy,sol,tok in specs:
            row,event=make_trade(mint,sig,wallet,slot,ms,buy,x,y,sol,tok)
            trades.append(row); chain.append(event); x,y=event["post_state"]
        frozen=self.run_fixture(trades,chain,"frozen")
        all_mode=self.run_fixture(trades,chain,"all")
        self.assertEqual(frozen["summary"]["screen_passes"],0)
        self.assertEqual(all_mode["summary"]["screen_passes"],1)
        self.assertEqual(all_mode["summary"]["entry_attempts"],1)

    def test_launch_creator_loader_prefers_declared_creator_and_never_create_payer(self):
        with tempfile.TemporaryDirectory() as tmp:
            launches = Path(tmp) / "launches.jsonl"
            launches.write_text(
                json.dumps({
                    "mint": "MintA", "mayhem_mode": False,
                    "creator_arg": "DeclaredCreator", "creator": "LegacyCreator",
                    "create_payer": "CreatePayer",
                }) + "\n" +
                json.dumps({
                    "mint": "MintB", "mayhem_mode": False,
                    "creator": "LegacyCreatorB", "create_user": "PayerB",
                }) + "\n",
                encoding="utf-8",
            )
            result = mod.load_launch_creators(launches)
            self.assertEqual(result["MintA"], "DeclaredCreator")
            self.assertEqual(result["MintB"], "LegacyCreatorB")

    def test_declared_launch_creator_is_not_reclassified_as_external_after_creator_field_changes(self):
        mint = "MintCreatorIdentity"
        x = 30_000_000_000
        y = 1_000_000_000_000_000
        trades = []
        chain = []
        specs = [
            ("creator-early", "WalletA", 10, 500, True, 400_000_000, 10_000_000_000, "MutableCreator"),
            ("creator-late", "WalletA", 13, 2200, True, 100_000_000, 3_000_000_000, "MutableCreator"),
        ]
        for sig, wallet, slot, ms, buy, sol, tok, event_creator in specs:
            row, event = make_trade(mint, sig, wallet, slot, ms, buy, x, y, sol, tok,
                                    creator=event_creator)
            trades.append(row)
            chain.append(event)
            x, y = event["post_state"]

        result = self.run_fixture(
            trades, chain, "all", launch_creators={mint: "WalletA"}
        )
        self.assertEqual(result["summary"]["entry_attempts"], 1)
        self.assertEqual(result["trades"][0]["status"], "unresolved")
        self.assertEqual(result["trades"][0]["reason"],
                         "no_external_buy_after_two_slot_wait")
        self.assertEqual(result["summary"]["launch_creator_identity_known_mints"], 1)
        self.assertEqual(result["summary"]["launch_creator_identity_missing_mints"], 0)

    def test_missing_declared_launch_creator_fails_closed(self):
        mint = "MintUnknownCreator"
        x = 30_000_000_000
        y = 1_000_000_000_000_000
        trades = []
        chain = []
        specs = [
            ("early", "WalletA", 10, 500, True, 400_000_000, 10_000_000_000),
            ("entry", "WalletB", 13, 2200, True, 100_000_000, 3_000_000_000),
        ]
        for sig, wallet, slot, ms, buy, sol, tok in specs:
            row, event = make_trade(mint, sig, wallet, slot, ms, buy, x, y, sol, tok)
            trades.append(row)
            chain.append(event)
            x, y = event["post_state"]

        result = self.run_fixture(trades, chain, "all", launch_creators={mint: None})
        self.assertEqual(result["trades"][0]["reason"],
                         "no_external_buy_after_two_slot_wait")
        self.assertEqual(result["summary"]["launch_creator_identity_known_mints"], 0)
        self.assertEqual(result["summary"]["launch_creator_identity_missing_mints"], 1)

    def _time_exit_fixture(self, include_deadline=True):
        mint = "MintTimeExit"
        x = 30_000_000_000
        y = 1_000_000_000_000_000
        trades = []
        chain = []
        specs = [
            ("early-a", "WalletA", 10, 500, True, 400_000_000, 10_000_000_000),
            ("early-b", "WalletB", 11, 1800, True, 300_000_000, 9_000_000_000),
            ("entry", "WalletC", 13, 2200, True, 100_000_000, 3_000_000_000),
            ("pre-deadline", "WalletD", 14, 50000, True, 10_000_000, 300_000_000),
        ]
        if include_deadline:
            # This large buy would cross the TP threshold, but the hard deadline
            # must take priority and record a TIME exit at this first deadline mark.
            specs.append(("deadline", "WalletE", 15, 62200, True,
                          5_000_000_000, 140_000_000_000_000))
            specs.append(("after-deadline", "WalletF", 16, 64000, True,
                          5_000_000_000, 140_000_000_000_000))
        for sig, wallet, slot, ms, buy, sol, tok in specs:
            row, event = make_trade(mint, sig, wallet, slot, ms, buy, x, y, sol, tok)
            trades.append(row)
            chain.append(event)
            x, y = event["post_state"]
        return trades, chain

    def test_hard_time_exit_uses_first_observed_later_slot_at_deadline(self):
        trades, chain = self._time_exit_fixture(True)
        result = self.run_fixture(trades, chain, "all", 0, "fixed",
                                  max_hold_ms=60_000)
        self.assertEqual(result["trades"][0]["entry_ms"], 2200)
        self.assertEqual(result["trades"][0]["exit"], "TIME")
        self.assertEqual(result["trades"][0]["exit_ms"], 62200)
        self.assertEqual(result["summary"]["resolved_total"], 1)
        self.assertEqual(result["summary"]["resolved_TP_SL"], 0)
        self.assertEqual(result["summary"]["resolved_TIME"], 1)

    def test_hard_time_exit_without_deadline_mark_remains_unresolved(self):
        trades, chain = self._time_exit_fixture(False)
        result = self.run_fixture(trades, chain, "all", 0, "fixed",
                                  max_hold_ms=60_000)
        self.assertEqual(result["summary"]["resolved_total"], 0)
        self.assertEqual(result["summary"]["resolved_TIME"], 0)
        self.assertEqual(result["trades"][0]["status"], "unresolved")
        self.assertEqual(result["trades"][0]["reason"],
                         "no_continuous_later_slot_TP_SL_or_time_exit")

    def test_continuous_later_slot_tp_resolves(self):
        trades,chain=self.fixture(True)
        result=self.run_fixture(trades,chain)
        self.assertEqual(result["summary"]["screen_passes"],1)
        self.assertEqual(result["summary"]["resolved_TP_SL"],1, result["trades"])
        self.assertEqual(result["trades"][0]["exit"],"TP")

    def test_no_later_continuous_exit_remains_unresolved(self):
        trades,chain=self.fixture(False)
        result=self.run_fixture(trades,chain)
        self.assertEqual(result["summary"]["screen_passes"],1)
        self.assertEqual(result["summary"]["resolved_TP_SL"],0)
        self.assertEqual(result["trades"][0]["status"],"unresolved")

    def test_entry_not_in_linear_chain_remains_unresolved(self):
        trades,chain=self.fixture(True)
        chain=chain[:2]
        result=self.run_fixture(trades,chain)
        self.assertEqual(result["summary"]["screen_passes"],1)
        self.assertEqual(result["trades"][0]["reason"],"entry_not_in_linear_exact_reserve_chain")

if __name__ == "__main__":
    unittest.main()
