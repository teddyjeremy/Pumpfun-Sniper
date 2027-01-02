import base64, hashlib, struct, unittest
from analysis.holder_known_account_balance_replay import replay_known_legacy_accounts
from analysis.security_fixture_decoder import TOKEN_LEGACY, _b58encode

MINT = _b58encode(bytes(range(1,33)))
OWNER_A = _b58encode(bytes(range(33,65)))
OWNER_B = _b58encode(bytes(range(65,97)))
def token_account(mint, owner, amount):
    raw=bytearray(165)
    from analysis.security_fixture_decoder import _b58decode
    raw[:32]=_b58decode(mint); raw[32:64]=_b58decode(owner)
    struct.pack_into("<Q",raw,64,amount); raw[108]=1
    return {"address":_b58encode(bytes([amount%250+1])*32),"token_program":"spl_token",
      "account_program_owner":TOKEN_LEGACY,"data_base64":base64.b64encode(raw).decode(),
      "data_length":165,"data_sha256":hashlib.sha256(raw).hexdigest()}
def reconciliation(status="match"):
    return [{"mint":MINT,"signature":"S","slot":101,"status":status}]
def final_snapshot(accounts, slot=104):
    return {"mint":MINT,"snapshot_kind":"post_decision_reconciliation",
      "decision_slot":103,"observed_at":"2027-01-01T00:00:03Z",
      "rpc_context_slot":slot,"context_slots_match":True,"status":"captured_diagnostic",
      "programs":{"spl_token":{"context_slot":slot,"returned_account_count":len(accounts),"rpc_method":"getProgramAccounts"},
        "token_2022":{"context_slot":slot,"returned_account_count":0,"rpc_method":"getProgramAccounts"}},
      "accounts":accounts}
def fixture():
    a=token_account(MINT,OWNER_A,100); a["address"]="AtaA"
    b=token_account(MINT,OWNER_B,0); b["address"]="AtaB"
    snap={"mint":MINT,"observed_at":"2027-01-01T00:00:01Z","rpc_context_slot":100,"context_slots_match":True,
      "status":"captured_diagnostic","accounts":[a,b]}
    decision={"mint":MINT,"decision_at":"2027-01-01T00:00:02Z","decision_slot":103}
    launch={"mint":MINT}
    audit={"mint":MINT,"history_scan_complete":True,"matched_transactions":1,
      "reconciliation_context_slot":104,"reconciliation_snapshot_kind":"post_decision_reconciliation"}
    def inv(name,idx):
      return {"mint":MINT,"signature":"S","slot":101,"transaction_index":0,
       "instruction_index":idx,"inner_instruction_index":None,"ordering_usable":True,
       "token_program":TOKEN_LEGACY,"instruction_name":name}
    return snap,decision,launch,audit,inv
class ReplayTests(unittest.TestCase):
 def test_replays_exact_transfer_and_owner_balances(self):
    snap,dec,launch,audit,inv=fixture()
    instruction=[inv("transfer_checked",0)]
    transfer=[{"mint":MINT,"signature":"S","slot":101,"transaction_index":0,
      "instruction_index":0,"inner_instruction_index":None,"ordering_usable":True,
      "instruction_name":"transfer_checked","source_token_account":"AtaA",
      "destination_token_account":"AtaB","amount_raw":"40","token_program":TOKEN_LEGACY,
      "mint_binding":"explicit_instruction_mint"}]
    final=final_snapshot([token_account(MINT,OWNER_A,60),token_account(MINT,OWNER_B,40)])
    final["accounts"][0]["address"]="AtaA"; final["accounts"][1]["address"]="AtaB"
    row=replay_known_legacy_accounts(snap,audit,[dec],[launch],instruction,[],transfer,[],[],reconciliation(),[],final)
    self.assertEqual(row["replay_status"],"replayed_known_accounts")
    self.assertEqual(row["known_account_balance_total_raw"],"100")
    self.assertEqual(row["known_account_owner_balances"],[
      {"token_owner":OWNER_A,"balance_raw":"60"},{"token_owner":OWNER_B,"balance_raw":"40"}])
    self.assertEqual(row["account_universe_completeness"],"unknown")
    self.assertEqual(row["production_distribution_gate"],"blocked")
 def test_initializes_then_receives_transfer(self):
    snap,dec,launch,audit,inv=fixture()
    snap["accounts"]=snap["accounts"][:1]
    init={"mint":MINT,"signature":"S","slot":101,"transaction_index":0,
      "instruction_index":0,"inner_instruction_index":None,"balance_replay_usable":True,
      "token_program":TOKEN_LEGACY,"token_account":"AtaB","token_owner":OWNER_B}
    tr={"mint":MINT,"signature":"S","slot":101,"transaction_index":0,
      "instruction_index":1,"inner_instruction_index":None,"ordering_usable":True,
      "instruction_name":"transfer","source_token_account":"AtaA","destination_token_account":"AtaB",
      "amount_raw":"25","token_program":TOKEN_LEGACY}
    rows=[inv("initialize_account",0),inv("transfer",1)]
    final=final_snapshot([token_account(MINT,OWNER_A,75),token_account(MINT,OWNER_B,25)])
    final["accounts"][0]["address"]="AtaA"; final["accounts"][1]["address"]="AtaB"
    out=replay_known_legacy_accounts(snap,audit,[dec],[launch],rows,[init],[tr],[],[],reconciliation(),[],final)
    self.assertEqual(out["replay_status"],"replayed_known_accounts")
    self.assertEqual(out["known_account_balance_total_raw"],"100")
 def test_underflow_blocks_and_withholds_balances(self):
    snap,dec,launch,audit,inv=fixture()
    tr={"mint":MINT,"signature":"S","slot":101,"transaction_index":0,
      "instruction_index":0,"inner_instruction_index":None,"ordering_usable":True,
      "instruction_name":"transfer","source_token_account":"AtaA","destination_token_account":"AtaB",
      "amount_raw":"101","token_program":TOKEN_LEGACY}
    out=replay_known_legacy_accounts(snap,audit,[dec],[launch],[inv("transfer",0)],[],[tr],[],[])
    self.assertEqual(out["replay_status"],"unknown_blocked")
    self.assertIsNone(out["known_account_balance_total_raw"])
 def test_unknown_instruction_blocks(self):
    snap,dec,launch,audit,inv=fixture()
    out=replay_known_legacy_accounts(snap,audit,[dec],[launch],[inv("set_authority",0)],[],[],[],[])
    self.assertEqual(out["replay_status"],"unknown_blocked")
 def test_token_2022_blocks(self):
    snap,dec,launch,audit,inv=fixture()
    row=inv("transfer",0); row["token_program"]="TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
    out=replay_known_legacy_accounts(snap,audit,[dec],[launch],[row],[],[],[],[])
    self.assertEqual(out["replay_status"],"unknown_blocked")
 def test_duplicate_conflict_blocks(self):
    snap,dec,launch,audit,inv=fixture()
    a=inv("transfer",0); b={**a,"instruction_name":"burn"}
    out=replay_known_legacy_accounts(snap,audit,[dec],[launch],[a,b],[],[],[],[])
    self.assertEqual(out["replay_status"],"unknown_blocked")
 def test_nonzero_close_blocks(self):
    snap,dec,launch,audit,inv=fixture()
    row={"mint":MINT,"signature":"S","slot":101,"transaction_index":0,
      "instruction_index":0,"inner_instruction_index":None,"ordering_usable":True,
      "token_account":"AtaA","token_program":TOKEN_LEGACY}
    out=replay_known_legacy_accounts(snap,audit,[dec],[launch],[inv("close_account",0)],[],[],[],[row])
    self.assertEqual(out["replay_status"],"unknown_blocked")
 def test_incomplete_scan_blocks(self):
    snap,dec,launch,audit,inv=fixture(); audit["history_scan_complete"]=False
    out=replay_known_legacy_accounts(snap,audit,[dec],[launch],[],[],[],[],[])
    self.assertEqual(out["replay_status"],"unknown_blocked")
 def test_future_baseline_snapshot_blocks(self):
    snap,dec,launch,audit,inv=fixture(); snap["observed_at"]="2027-01-01T00:00:03Z"
    dec["decision_at"]="2027-01-01T00:00:02Z"
    out=replay_known_legacy_accounts(snap,audit,[dec],[launch],[],[],[],[],[])
    self.assertIn("baseline_snapshot_not_point_in_time",out["replay_reasons"])
 def test_decoded_event_metadata_mismatch_blocks(self):
    snap,dec,launch,audit,inv=fixture(); i=inv("transfer",0)
    tr={"mint":MINT,"signature":"S","slot":102,"transaction_index":0,"instruction_index":0,
      "inner_instruction_index":None,"ordering_usable":True,"instruction_name":"transfer",
      "source_token_account":"AtaA","destination_token_account":"AtaB","amount_raw":"1",
      "token_program":TOKEN_LEGACY}
    out=replay_known_legacy_accounts(snap,audit,[dec],[launch],[i],[],[tr],[],[])
    self.assertIn("decoded_event_metadata_conflicts_with_instruction_inventory",out["replay_reasons"])
 def test_orphan_decoded_event_blocks(self):
    snap,dec,launch,audit,inv=fixture()
    tr={"mint":MINT,"signature":"S","slot":101,"transaction_index":0,"instruction_index":4,
      "inner_instruction_index":None,"ordering_usable":True,"instruction_name":"transfer",
      "source_token_account":"AtaA","destination_token_account":"AtaB","amount_raw":"1",
      "token_program":TOKEN_LEGACY}
    out=replay_known_legacy_accounts(snap,audit,[dec],[launch],[],[],[tr],[],[])
    self.assertIn("orphan_decoded_transfer_event",out["replay_reasons"])
 def test_missing_transaction_reconciliation_blocks(self):
    snap,dec,launch,audit,inv=fixture()
    row=replay_known_legacy_accounts(snap,audit,[dec],[launch],[],[],[],[],[],[])
    self.assertIn("transaction_reconciliation_count_incomplete",row["replay_reasons"])
 def test_mismatched_transaction_reconciliation_blocks(self):
    snap,dec,launch,audit,inv=fixture()
    row=replay_known_legacy_accounts(snap,audit,[dec],[launch],[],[],[],[],[],reconciliation("mismatch"))
    self.assertIn("transaction_pre_post_balance_reconciliation_not_all_match",row["replay_reasons"])
 def test_account_owner_authority_change_updates_owner_at_exact_instruction(self):
    snap,dec,launch,audit,inv=fixture()
    change={"mint":MINT,"signature":"S","slot":101,"transaction_index":0,
      "instruction_index":0,"inner_instruction_index":None,"ordering_usable":True,
      "instruction_name":"set_authority","authority_type":"account_owner",
      "token_account":"AtaA","current_authority":OWNER_A,"new_authority":OWNER_B,
      "token_program":TOKEN_LEGACY}
    final=final_snapshot([token_account(MINT,OWNER_B,100),token_account(MINT,OWNER_B,0)])
    final["accounts"][0]["address"]="AtaA"; final["accounts"][1]["address"]="AtaB"
    row=replay_known_legacy_accounts(snap,audit,[dec],[launch],[inv("set_authority",0)],
      [],[],[],[],reconciliation(),[change],final)
    self.assertEqual(row["replay_status"],"replayed_known_accounts")
    self.assertEqual(row["known_account_owner_balances"],[
      {"token_owner":OWNER_B,"balance_raw":"100"}])
 def test_account_owner_authority_change_wrong_current_owner_blocks(self):
    snap,dec,launch,audit,inv=fixture()
    change={"mint":MINT,"signature":"S","slot":101,"transaction_index":0,
      "instruction_index":0,"inner_instruction_index":None,"ordering_usable":True,
      "instruction_name":"set_authority","authority_type":"account_owner",
      "token_account":"AtaA","current_authority":OWNER_B,"new_authority":OWNER_A,
      "token_program":TOKEN_LEGACY}
    row=replay_known_legacy_accounts(snap,audit,[dec],[launch],[inv("set_authority",0)],
      [],[],[],[],reconciliation(),[change])
    self.assertIn("authority_change_current_owner_mismatch",row["replay_reasons"])

 def test_independent_snapshot_balance_mismatch_blocks(self):
    snap,dec,launch,audit,inv=fixture()
    final=final_snapshot([token_account(MINT,OWNER_A,99),token_account(MINT,OWNER_B,1)])
    final["accounts"][0]["address"]="AtaA"; final["accounts"][1]["address"]="AtaB"
    row=replay_known_legacy_accounts(snap,audit,[dec],[launch],[inv("transfer_checked",0)],[],[
      {"mint":MINT,"signature":"S","slot":101,"transaction_index":0,"instruction_index":0,
       "inner_instruction_index":None,"ordering_usable":True,"instruction_name":"transfer_checked",
       "source_token_account":"AtaA","destination_token_account":"AtaB","amount_raw":"40",
       "token_program":TOKEN_LEGACY,"mint_binding":"explicit_instruction_mint"}],[],[],
      reconciliation(),[],final)
    self.assertIn("independent_reconciliation_snapshot_balance_or_owner_mismatch",row["replay_reasons"])
    self.assertIsNone(row["known_account_balance_total_raw"])
 def test_independent_snapshot_account_set_mismatch_blocks(self):
    snap,dec,launch,audit,inv=fixture()
    final=final_snapshot([token_account(MINT,OWNER_A,60)])
    final["accounts"][0]["address"]="AtaA"
    row=replay_known_legacy_accounts(snap,audit,[dec],[launch],[inv("transfer_checked",0)],[],[
      {"mint":MINT,"signature":"S","slot":101,"transaction_index":0,"instruction_index":0,
       "inner_instruction_index":None,"ordering_usable":True,"instruction_name":"transfer_checked",
       "source_token_account":"AtaA","destination_token_account":"AtaB","amount_raw":"40",
       "token_program":TOKEN_LEGACY,"mint_binding":"explicit_instruction_mint"}],[],[],
      reconciliation(),[],final)
    self.assertIn("independent_reconciliation_snapshot_account_set_mismatch",row["replay_reasons"])

 def test_missing_final_accounts_field_blocks(self):
    snap,dec,launch,audit,inv=fixture(); final=final_snapshot([])
    del final['accounts']
    row=replay_known_legacy_accounts(snap,audit,[dec],[launch],[],[],[],[],[],reconciliation(),[],final)
    self.assertIn('independent_reconciliation_snapshot_accounts_missing_or_invalid',row['replay_reasons'])
 def test_nonlegacy_final_account_is_not_silently_ignored(self):
    snap,dec,launch,audit,inv=fixture()
    account=token_account(MINT,OWNER_A,100)
    account['token_program']='token_2022'
    account['account_program_owner']='TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb'
    final=final_snapshot([account])
    final['programs']['spl_token']['returned_account_count']=0
    final['programs']['token_2022']['returned_account_count']=1
    row=replay_known_legacy_accounts(snap,audit,[dec],[launch],[],[],[],[],[],reconciliation(),[],final)
    self.assertIn('independent_reconciliation_snapshot_nonlegacy_account_present',row['replay_reasons'])
 def test_final_program_count_mismatch_blocks(self):
    snap,dec,launch,audit,inv=fixture(); final=final_snapshot([])
    final['programs']['spl_token']['returned_account_count']=1
    row=replay_known_legacy_accounts(snap,audit,[dec],[launch],[],[],[],[],[],reconciliation(),[],final)
    self.assertIn('independent_reconciliation_snapshot_program_count_mismatch:spl_token',row['replay_reasons'])


 def test_final_snapshot_data_hash_mismatch_blocks(self):
    snap,dec,launch,audit,inv=fixture()
    final=final_snapshot([token_account(MINT,OWNER_A,100)])
    final["accounts"][0]["address"]="AtaA"
    final["accounts"][0]["data_sha256"]="0"*64
    row=replay_known_legacy_accounts(snap,audit,[dec],[launch],[],[],[],[],[],reconciliation(),[],final)
    self.assertIn("independent_reconciliation_snapshot_account_data_invalid_or_hash_mismatch",row["replay_reasons"])

if __name__=="__main__": unittest.main()
