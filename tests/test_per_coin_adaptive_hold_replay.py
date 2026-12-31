import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "analysis" / "per_coin_adaptive_hold_replay.py"
spec = importlib.util.spec_from_file_location("per_coin_adaptive_hold_replay", MODULE)
adaptive = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adaptive)


def make_state(position, price):
    return {
        "post_virtual_sol_reserves": 30_000_000_000,
        "post_virtual_token_reserves": int(30_000_000_000 / price),
    }


class PerCoinAdaptiveHoldTests(unittest.TestCase):
    def test_strong_coin_receives_longer_allowance_than_weak_coin(self):
        states = {p: make_state(p, 1.0 + p * 0.01) for p in range(1, 8)}
        decisions = {
            7: {"features": {
                "recent_5_event_external_net_sol": 0.5,
                "recent_5_event_external_buy_count": 4,
                "recent_5_event_external_sell_count": 1,
                "recent_5_event_external_count": 5,
            }}
        }
        strong = adaptive.adaptive_class(7, 10, decisions, states)
        self.assertEqual(strong["tier"], "strong")
        self.assertEqual(strong["allowance"], 24)

        decisions[7]["features"]["recent_5_event_external_net_sol"] = -0.5
        weak = adaptive.adaptive_class(7, -2, decisions, states)
        self.assertEqual(weak["tier"], "weak")
        self.assertEqual(weak["allowance"], 6)

    def test_moderate_coin_receives_middle_allowance(self):
        states = {p: make_state(p, 1.0 + p * 0.001) for p in range(1, 8)}
        decisions = {
            7: {"features": {
                "recent_5_event_external_net_sol": 0.2,
                "recent_5_event_external_buy_count": 3,
                "recent_5_event_external_sell_count": 2,
                "recent_5_event_external_count": 5,
            }}
        }
        result = adaptive.adaptive_class(7, 1, decisions, states)
        self.assertEqual(result["tier"], "moderate")
        self.assertEqual(result["allowance"], 12)

    def test_unresolved_position_with_entry_slot_consumes_capacity(self):
        trades = [
            {"mint": "open", "status": "unresolved", "entry_fill_slot": 100},
            {"mint": "next", "status": "resolved", "entry_fill_slot": 101,
             "exit_fill_slot": 110, "net_return_pct": 2},
        ]
        accepted, blocked = adaptive.capacity_filter(trades, 1)
        self.assertEqual([trade["mint"] for trade in accepted], ["open"])
        self.assertEqual([trade["mint"] for trade in blocked], ["next"])
        self.assertEqual(blocked[0]["capacity_reason"], "max_concurrent_positions")
