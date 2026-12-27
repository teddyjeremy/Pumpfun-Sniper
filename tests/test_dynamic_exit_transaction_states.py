import importlib.util
from pathlib import Path
import unittest

MODULE = Path(__file__).resolve().parents[1] / "analysis" / "dynamic-exit-replay.py"
spec = importlib.util.spec_from_file_location("dynamic_exit_replay", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class FinalTransactionEventTests(unittest.TestCase):
    def test_only_last_same_signature_event_is_executable(self):
        chain = [
            {"signature": "tx-a", "post_state": [1, 10]},
            {"signature": "tx-a", "post_state": [2, 9]},
            {"signature": "tx-b", "post_state": [3, 8]},
            {"signature": "tx-c", "post_state": [4, 7]},
            {"signature": "tx-c", "post_state": [5, 6]},
        ]
        self.assertEqual(mod.final_transaction_event_indices(chain), {1, 2, 4})

    def test_missing_signatures_remain_individual_states(self):
        chain = [
            {"post_state": [1, 10]},
            {"post_state": [2, 9]},
            {"signature": "tx-a"},
            {"signature": "tx-a"},
        ]
        self.assertEqual(mod.final_transaction_event_indices(chain), {0, 1, 3})

    def test_nonconsecutive_repeated_signature_uses_final_chain_position(self):
        chain = [
            {"signature": "tx-a"},
            {"signature": "tx-b"},
            {"signature": "tx-a"},
        ]
        self.assertEqual(mod.final_transaction_event_indices(chain), {1, 2})


if __name__ == "__main__":
    unittest.main()
