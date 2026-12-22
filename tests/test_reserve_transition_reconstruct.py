import importlib.util
import json
import tempfile
import unittest
import sys
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "analysis" / "reserve-transition-reconstruct.py"
spec = importlib.util.spec_from_file_location("reserve_transition_reconstruct", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def row(sig, buy, pre_x, pre_y, sol, tok, slot=1, elapsed=0):
    if buy:
        post_x, post_y = pre_x + sol, pre_y - tok
    else:
        post_x, post_y = pre_x - sol, pre_y + tok
    return {
        "mint":"MintTest", "signature":sig, "slot":slot, "elapsed_ms":elapsed,
        "status":"successful", "mayhem_mode":False, "is_buy":buy,
        "sol_amount":str(sol), "token_amount":str(tok),
        "virtual_sol_reserves":str(post_x), "virtual_token_reserves":str(post_y),
        "instruction_index":1, "inner_instruction_index":1
    }

class ReserveTransitionTests(unittest.TestCase):
    def load(self, rows):
        f=tempfile.NamedTemporaryFile("w",encoding="utf-8",delete=False)
        try:
            for r in rows: f.write(json.dumps(r)+"\n")
            f.close()
            return mod.load_events(f.name)[0]
        finally:
            Path(f.name).unlink(missing_ok=True)

    def test_two_coordinate_exact_transition_links(self):
        a=row("A",True,1000,10000,100,500,elapsed=20)
        b=row("B",False,1100,9500,50,200,elapsed=10)
        events=self.load([a,b])
        _,edges,_,_=mod.reconstruct(events,0)
        self.assertEqual(edges,[(0,1)])

    def test_receipt_time_does_not_reverse_edge(self):
        a=row("A",True,1000,10000,100,500,elapsed=100)
        b=row("B",False,1100,9500,50,200,elapsed=1)
        events=self.load([a,b])
        _,edges,_,_=mod.reconstruct(events,0)
        self.assertEqual(edges,[(0,1)])

    def test_zero_sol_event_is_not_a_price_transition(self):
        a=row("A",True,1000,10000,100,500)
        b=row("B",False,1100,9500,0,200)
        events=self.load([a,b])
        _,edges,_,_=mod.reconstruct(events,0)
        self.assertEqual(edges,[])


    def test_zero_virtual_reserve_state_is_not_linked(self):
        a=row("A",False,1000,10000,1000,500)
        events=self.load([a])
        self.assertEqual(len(events),1)
        self.assertFalse(events[0]["_eligible_price_transition"])

    def test_linear_component_exports_ordered_indices(self):
        a=row("A",True,1000,10000,100,500,elapsed=100)
        b=row("B",False,1100,9500,50,200,elapsed=1)
        events=self.load([a,b])
        _,_,_,components=mod.reconstruct(events,0)
        self.assertEqual(len(components),1)
        self.assertEqual(components[0]["status"],"linear")
        self.assertEqual(components[0]["ordered_indices"],[0,1])

    def test_branch_is_marked_ambiguous(self):
        a=row("A",True,1000,10000,100,500)
        b=row("B",True,1100,9500,10,50)
        c=row("C",True,1100,9500,20,100)
        events=self.load([a,b,c])
        _,_,_,components=mod.reconstruct(events,0)
        self.assertEqual(len(components),1)
        self.assertEqual(components[0]["status"],"ambiguous")
        self.assertTrue(components[0]["branch"])
        self.assertEqual(components[0]["ordered_indices"],[])

    def test_cli_writes_ordered_chain_jsonl(self):
        a=row("A",True,1000,10000,100,500,elapsed=20)
        b=row("B",False,1100,9500,50,200,elapsed=10)
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/"events.jsonl"
            out=Path(tmp)/"out"
            source.write_text(json.dumps(a)+"\n"+json.dumps(b)+"\n",encoding="utf-8")
            argv=["reserve-transition-reconstruct.py",str(source),"--out",str(out),"--tolerances","0"]
            with patch.object(sys,"argv",argv), redirect_stdout(StringIO()):
                mod.main()
            chain_file=out/"reserve_chains.jsonl"
            self.assertTrue(chain_file.exists())
            record=json.loads(chain_file.read_text(encoding="utf-8").splitlines()[0])
            self.assertEqual(record["status"],"linear")
            self.assertEqual([e["signature"] for e in record["events"]],["A","B"])

    def test_one_base_unit_tolerance_is_not_exact_match(self):
        a=row("A",True,1000,10000,100,500)
        b=row("B",False,1100,9501,50,200)
        events=self.load([a,b])
        _,exact,_,_=mod.reconstruct(events,0)
        _,loose,_,_=mod.reconstruct(events,1)
        self.assertEqual(exact,[])
        self.assertEqual(len(loose),1)

if __name__ == "__main__":
    unittest.main()
