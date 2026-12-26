import importlib.util
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "creator_sell_threshold_audit",
    Path(__file__).parents[1] / "analysis" / "creator_sell_threshold_audit.py",
)
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)


def test_fee_rounds_up():
    assert mod.fee(10001, 95) == 96


def test_buy_and_sell_quotes_are_positive():
    tokens = mod.buy_tokens(1_000_000_000, 30_000_000_000, 1_000_000_000_000_000, 125)
    assert tokens and tokens > 0
    proceeds = mod.sell_lamports(tokens, 31_000_000_000, 970_000_000_000_000, 125)
    assert proceeds and proceeds > 0


def test_thresholds_keep_small_samples_visible():
    rows = [{
        "creator_sell_sol_reserve_fraction": .006,
        "creator_sell_token_reserve_fraction": .006,
        "creator_share_same_slot_sell_sol": 1.0,
        "baseline_v3_pct": -10.0,
        "creator_exit_net_pct": -8.0,
    }]
    out = mod.summarize(rows)
    assert out[0]["triggered_positions"] == 1
    assert out[1]["triggered_positions"] == 1
    assert out[3]["triggered_positions"] == 0
    assert out[0]["better"] == 1
