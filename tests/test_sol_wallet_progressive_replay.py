import sys
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
SPEC = importlib.util.spec_from_file_location("sol_wallet_progressive_replay",
    ROOT / "analysis" / "sol_wallet_progressive_replay.py")
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)


def test_initial_wallet_starts_at_one_position_and_initial_size():
    assert mod.dynamic_trade_size(100_000_000, 15_000_000, 100_000_000, 1500, 1_000_000) == 15_000_000
    assert mod.concurrency_limit(100_000_000, 200_000_000, 300_000_000) == 1


def test_trade_size_scales_but_never_exceeds_point_one_sol():
    assert mod.dynamic_trade_size(200_000_000, 15_000_000, 100_000_000, 1500, 1_000_000) == 30_000_000
    assert mod.dynamic_trade_size(2_000_000_000, 15_000_000, 100_000_000, 1500, 1_000_000) == 100_000_000


def test_concurrency_only_scales_with_wallet_equity():
    assert mod.concurrency_limit(199_999_999, 200_000_000, 300_000_000) == 1
    assert mod.concurrency_limit(200_000_000, 200_000_000, 300_000_000) == 2
    assert mod.concurrency_limit(300_000_000, 200_000_000, 300_000_000) == 3


def test_invalid_sizing_rejected():
    try:
        mod.dynamic_trade_size(100_000_000, 15_000_000, 100_000_000, 15000, 1_000_000)
    except ValueError:
        pass
    else:
        raise AssertionError("invalid fraction should fail")
