import base64, struct, unittest
from analysis.build_token_supply_diagnostics import build_supply_diagnostics
from analysis.security_fixture_decoder import (
    TOKEN_LEGACY, PUMP_PROGRAM, _b58encode, derive_pump_bonding_curve_pda,
    CURVE_DISCRIMINATOR
)

MINT=_b58encode(bytes(range(1,33)))
CURVE=derive_pump_bonding_curve_pda(MINT)["address"]
ATA=_b58encode(bytes(range(33,65)))

def enc(data): return base64.b64encode(data).decode()
def mint_bytes(supply=1_000_000_000_000,decimals=6):
    b=bytearray(82);struct.pack_into("<I",b,0,0);struct.pack_into("<Q",b,36,supply)
    b[44]=decimals;b[45]=1;struct.pack_into("<I",b,46,0);return bytes(b)
def curve_bytes(supply=1_000_000_000_000,real=700_000_000_000):
    b=bytearray(206);b[:8]=CURVE_DISCRIMINATOR
    struct.pack_into("<Q",b,8,900_000_000_000);struct.pack_into("<Q",b,16,30_000_000_000)
    struct.pack_into("<Q",b,24,real);struct.pack_into("<Q",b,32,20_000_000_000)
    struct.pack_into("<Q",b,40,supply);b[48]=0;b[81]=0
    return bytes(b)
def ata_bytes(amount=700_000_000_000):
    b=bytearray(165);b[:32]=bytes(range(1,33));b[32:64]=__import__("analysis.security_fixture_decoder",fromlist=["_b58decode"])._b58decode(CURVE)
    struct.pack_into("<Q",b,64,amount);b[108]=1;return bytes(b)
def snapshot(observed="2027-01-01T00:00:01Z",context=100,supply=1_000_000_000_000,curve_total=None,curve_real=700_000_000_000,ata_amount=700_000_000_000):
    curve_total=supply if curve_total is None else curve_total
    return {"mint":MINT,"capture_id":"snap-1","snapshot_kind":"pre_decision_launch",
      "observed_at":observed,"rpc_context_slot":context,"status":"captured",
      "accounts":[
       {"role":"mint","address":MINT,"status":"present","owner":TOKEN_LEGACY,"data_base64":enc(mint_bytes(supply)),"data_length":82},
       {"role":"bonding_curve","address":CURVE,"status":"present","owner":PUMP_PROGRAM,"data_base64":enc(curve_bytes(curve_total,curve_real)),"data_length":206},
       {"role":"associated_bonding_curve","address":ATA,"status":"present","owner":TOKEN_LEGACY,"data_base64":enc(ata_bytes(ata_amount)),"data_length":165}
      ]}
def decision(at="2027-01-01T00:00:02Z",slot=101):
    return {"type":"launch_filter_decision","mint":MINT,"decision_at":at,"decision_slot":slot}

class SupplyDiagnosticTests(unittest.TestCase):
    def test_consistent_snapshot_emits_supply_diagnostic_not_circulating_supply(self):
        rows,audit=build_supply_diagnostics([snapshot()],[decision()])
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["supply_consistency"],"pass")
        self.assertEqual(rows[0]["mint_supply_ui"],1_000_000)
        self.assertEqual(rows[0]["associated_curve_token_balance_ui"],700_000)
        self.assertEqual(rows[0]["non_curve_mint_supply_residual_ui"],300_000)
        self.assertEqual(rows[0]["circulating_supply_status"],"unknown")
        self.assertIsNone(rows[0]["market_cap_usd"])
        self.assertEqual(audit["production_market_cap_rows"],0)
    def test_future_snapshot_is_excluded(self):
        rows,audit=build_supply_diagnostics([snapshot(observed="2027-01-01T00:00:03Z")],[decision()])
        self.assertEqual(rows,[])
        self.assertEqual(audit["rejection_reasons"]["snapshot_not_observed_by_decision_time"],1)
    def test_future_context_slot_is_excluded(self):
        rows,audit=build_supply_diagnostics([snapshot(context=102)],[decision()])
        self.assertEqual(rows,[])
        self.assertEqual(audit["rejection_reasons"]["snapshot_context_slot_after_or_uncomparable_to_decision"],1)
    def test_mint_and_curve_supply_mismatch_rejected(self):
        rows,audit=build_supply_diagnostics([snapshot(curve_total=999)],[decision()])
        self.assertEqual(rows,[])
        self.assertEqual(audit["rejection_reasons"]["mint_supply_and_curve_total_supply_mismatch"],1)
    def test_curve_reserve_and_ata_mismatch_rejected(self):
        rows,audit=build_supply_diagnostics([snapshot(ata_amount=699)],[decision()])
        self.assertEqual(rows,[])
        self.assertEqual(audit["rejection_reasons"]["curve_real_token_reserves_and_curve_token_account_mismatch"],1)
    def test_decision_boundary_required(self):
        rows,audit=build_supply_diagnostics([snapshot()],[])
        self.assertEqual(rows,[])
        self.assertEqual(audit["rejection_reasons"]["launch_decision_missing_or_mint_invalid"],1)

    def test_equivalent_timezone_offsets_are_compared_as_instants(self):
        rows,_=build_supply_diagnostics(
            [snapshot(observed="2027-01-01T02:00:01+02:00")],[decision()])
        self.assertEqual(len(rows),1)
\nif __name__=="__main__":unittest.main()
