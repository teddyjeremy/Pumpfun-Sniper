import importlib.util
from pathlib import Path
import struct
import unittest

MODULE = Path(__file__).resolve().parents[1] / "analysis" / "analyze-targeted-wallet-history.py"
spec = importlib.util.spec_from_file_location("targeted_wallet_history", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"

def b58encode(data):
    n = int.from_bytes(data, "big")
    out = ""
    while n:
        n, rem = divmod(n, 58)
        out = ALPHABET[rem] + out
    pad = len(data) - len(data.lstrip(b"\x00"))
    return "1" * pad + (out or ("" if pad else "1"))

class TargetedWalletHistoryTests(unittest.TestCase):
    def test_same_slot_order_uses_transaction_index_when_available(self):
        first = {"first_trade_slot": 10, "first_transaction_index": 8}
        self.assertEqual(mod.classify_order(10, 7, first),
                         "pre_first_trade_same_slot_by_transaction_index")
        self.assertEqual(mod.classify_order(10, 9, first),
                         "after_first_trade_same_slot_by_transaction_index")
        self.assertEqual(mod.classify_order(10, 8, first),
                         "same_slot_order_ambiguous")

    def test_decodes_system_program_native_transfer(self):
        data = b58encode(struct.pack("<IQ", 2, 12345))
        record = {
            "signature": "sig",
            "slot": 100,
            "transaction_index": 4,
            "transaction_record": {
                "transaction": {"message": {
                    "accountKeys": ["Sender", "Recipient", mod.SYSTEM_PROGRAM],
                    "instructions": [{"programIdIndex": 2, "accounts": [0, 1], "data": data}],
                }},
                "meta": {},
            },
        }
        transfers, unresolved = mod.decode_transaction_transfers(record)
        self.assertEqual(unresolved, 0)
        self.assertEqual(len(transfers), 1)
        self.assertEqual(transfers[0]["kind"], "native")
        self.assertEqual(transfers[0]["sender"], "Sender")
        self.assertEqual(transfers[0]["recipient"], "Recipient")
        self.assertEqual(transfers[0]["amount_lamports"], 12345)

    def test_decodes_spl_transfer_checked_owner_relationship(self):
        sender_token, mint, recipient_token, sender, token_program = (
            "SenderToken", "MintA", "RecipientToken", "Sender", 
            "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
        )
        data = b58encode(bytes([12]) + struct.pack("<Q", 987654) + bytes([6]))
        record = {
            "signature": "sig2",
            "slot": 101,
            "transaction_index": 5,
            "transaction_record": {
                "transaction": {"message": {
                    "accountKeys": [sender_token, mint, recipient_token, sender, token_program],
                    "instructions": [{"programIdIndex": 4, "accounts": [0, 1, 2, 3], "data": data}],
                }},
                "meta": {
                    "preTokenBalances": [{
                        "accountIndex": 0, "mint": mint, "owner": sender,
                        "uiTokenAmount": {"decimals": 6},
                    }],
                    "postTokenBalances": [{
                        "accountIndex": 2, "mint": mint, "owner": "Recipient",
                        "uiTokenAmount": {"decimals": 6},
                    }],
                },
            },
        }
        transfers, unresolved = mod.decode_transaction_transfers(record)
        self.assertEqual(unresolved, 0)
        self.assertEqual(len(transfers), 1)
        self.assertEqual(transfers[0]["kind"], "token")
        self.assertEqual(transfers[0]["sender"], sender)
        self.assertEqual(transfers[0]["recipient"], "Recipient")
        self.assertEqual(transfers[0]["mint"], mint)
        self.assertEqual(transfers[0]["raw_token_amount"], 987654)
        self.assertEqual(transfers[0]["decimals"], 6)

if __name__ == "__main__":
    unittest.main()
