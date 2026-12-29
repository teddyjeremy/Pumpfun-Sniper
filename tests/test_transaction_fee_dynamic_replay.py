import importlib.util
from pathlib import Path
import unittest

MODULE = Path(__file__).resolve().parents[1] / "analysis" / "dynamic-exit-replay.py"
spec = importlib.util.spec_from_file_location("dynamic_exit_replay", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class TransactionFeeDynamicReplayIntegrationTests(unittest.TestCase):
    def test_legacy_transaction_mode_is_explicitly_normalized_to_event_fee_proxy(self):
        self.assertEqual(mod.normalize_network_fee_mode("transaction"), "event_fee_proxy")
        self.assertEqual(mod.normalize_network_fee_mode("event_fee_proxy"), "event_fee_proxy")
    def test_transaction_fees_and_final_transaction_states_are_used_together(self):
        original_sell = mod.BASE.sell_lamports
        proceeds = iter([1_000_000, 900_000, 850_000])
        calls = []

        def fake_sell(*args):
            calls.append(args)
            return next(proceeds)

        mod.BASE.sell_lamports = fake_sell
        try:
            entry = {
                "signature": "entry-tx",
                "slot": 1,
                "elapsed_ms": 1_000,
                "_slot": 1,
                "_ms": 1_000,
                "_post": (30_000_000_000, 1_000_000_000_000_000),
            }
            def event(signature, slot, reserve_state):
                return {
                    "signature": signature,
                    "slot": slot,
                    "elapsed_ms": slot * 1_000,
                    "post_state": reserve_state,
                    "fee_basis_points": 95,
                    "creator_fee_basis_points": 0,
                    "is_buy": True,
                    "user": "external-wallet",
                    "creator": "creator-wallet",
                    "sol_amount": 1,
                }

            chain = [
                entry,
                # This intermediate state is not independently executable:
                # both rows belong to the same Solana transaction.
                event("trigger-tx", 2, [31_000_000_000, 990_000_000_000_000]),
                event("trigger-tx", 2, [32_000_000_000, 980_000_000_000_000]),
                event("fill-tx", 3, [33_000_000_000, 970_000_000_000_000]),
            ]
            position = {
                "chain": chain,
                "entry": entry,
                "entry_pos": 0,
                "tokens": 10,
                "stake": 1_000_000,
                "entry_fee_bps": 95,
                "exit_horizon_ms": 0,
                "network_fee_mode": "transaction",
                "entry_transaction_fee_lamports": 10_000,
                "expected_exit_transaction_fee_lamports": 20_000,
                "fee_records": {
                    "entry-tx": {"slot": 1, "fee_lamports": 10_000},
                    "trigger-tx": {"slot": 2, "fee_lamports": 30_000},
                    "fill-tx": {"slot": 3, "fee_lamports": 40_000},
                },
            }

            result = mod.execute_policy(
                position, "hard_cap_8", 65_000, 95, 0, "event",
                8.0, 0, "transaction",
            )

            self.assertEqual(result["status"], "resolved")
            self.assertEqual(result["trigger"]["trigger_index"], 2)
            self.assertEqual(result["trigger"]["trigger_slot"], 2)
            self.assertEqual(result["exit_slot"], 3)
            self.assertEqual(result["entry_transaction_fee_lamports"], 10_000)
            self.assertEqual(result["exit_transaction_fee_lamports"], 40_000)
            self.assertEqual(result["network_fee_mode"], "event_fee_proxy")
            self.assertAlmostEqual(result["exit_net_pct"], -20.0)
            # One entry quote, one final state for trigger-tx, one fill state.
            self.assertEqual(len(calls), 3)
        finally:
            mod.BASE.sell_lamports = original_sell


if __name__ == "__main__":
    unittest.main()
