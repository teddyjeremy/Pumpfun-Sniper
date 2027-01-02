import unittest
from analysis.holder_transaction_balance_reconciliation import reconcile_transactions
M="MintA"; S="SigA"; A="AtaA"; B="AtaB"
def raw(pre,post):
    keys=[A,B]
    def rows(values):
        return [{"accountIndex":i,"mint":M,"uiTokenAmount":{"amount":str(v),"decimals":0}}
                for i,v in enumerate(values) if v is not None]
    return {"transaction":{"message":{"accountKeys":keys}},
            "meta":{"preTokenBalances":rows(pre),"postTokenBalances":rows(post)}}
def fixture():
    tx=[{"mint":M,"signature":S,"slot":101,"rawTransaction":raw([100,0],[60,40])}]
    audit=[{"mint":M,"history_scan_complete":True}]
    transfer=[{"mint":M,"signature":S,"instruction_name":"transfer_checked",
        "source_token_account":A,"destination_token_account":B,"amount_raw":"40"}]
    return tx,audit,transfer
class ReconcileTests(unittest.TestCase):
 def test_exact_instruction_deltas_match_meta(self):
    tx,audit,transfer=fixture()
    result=reconcile_transactions(tx,audit,[],transfer,[],[])
    self.assertEqual(result[0]["status"],"match")
    self.assertEqual(result[0]["accounts_compared"],2)
 def test_unmodelled_fee_delta_is_detected(self):
    tx,audit,transfer=fixture(); tx[0]["rawTransaction"]=raw([100,0],[61,39])
    result=reconcile_transactions(tx,audit,[],transfer,[],[])
    self.assertEqual(result[0]["status"],"mismatch")
    self.assertEqual(result[0]["mismatch_count"],2)
 def test_missing_raw_transaction_is_unavailable(self):
    tx,audit,transfer=fixture(); tx[0]["rawTransaction"]=None
    self.assertEqual(reconcile_transactions(tx,audit,[],transfer,[],[])[0]["status"],"unavailable")
 def test_unsupported_event_blocks(self):
    tx,audit,transfer=fixture(); transfer[0]["instruction_name"]="transfer_checked_with_fee"
    self.assertEqual(reconcile_transactions(tx,audit,[],transfer,[],[])[0]["status"],"blocked")
 def test_incomplete_mint_is_excluded(self):
    tx,audit,transfer=fixture(); audit[0]["history_scan_complete"]=False
    self.assertEqual(reconcile_transactions(tx,audit,[],transfer,[],[]),[])
 def test_mint_burn_and_initialization_deltas(self):
    tx,audit,_=fixture(); tx[0]["rawTransaction"]=raw([100,0],[80,15])
    init=[{"mint":M,"signature":S,"instruction_name":"initialize_account3","token_account":B}]
    supply=[{"mint":M,"signature":S,"instruction_name":"burn_checked","token_account":A,"direction":"debit","amount_raw":"20"},
      {"mint":M,"signature":S,"instruction_name":"mint_to_checked","token_account":B,"direction":"credit","amount_raw":"15"}]
    result=reconcile_transactions(tx,audit,init,[],supply,[])
    self.assertEqual(result[0]["status"],"match")
if __name__=="__main__": unittest.main()
