import importlib.util
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "analysis" / "full_execution_replay.py"
spec = importlib.util.spec_from_file_location("full_execution_replay", MODULE)
replay = importlib.util.module_from_spec(spec)
spec.loader.exec_module(replay)


def test_buy_quote_is_size_dependent_and_fee_aware():
    small = replay.buy_tokens(1_000_000, 30_000_000_000, 1_000_000_000_000, 125, 0)
    large = replay.buy_tokens(100_000_000, 30_000_000_000, 1_000_000_000_000, 125, 0)
    no_fee = replay.buy_tokens(100_000_000, 30_000_000_000, 1_000_000_000_000, 0, 0)
    assert small > 0
    assert large > small
    assert no_fee > large


def test_slippage_haircut_reduces_buy_and_sell_output():
    args = (100_000_000, 30_000_000_000, 1_000_000_000_000, 125)
    assert replay.buy_tokens(*args, 100) < replay.buy_tokens(*args, 0)
    sell_args = (10_000_000_000, 30_000_000_000, 1_000_000_000_000, 125)
    assert replay.sell_lamports(*sell_args, 100) < replay.sell_lamports(*sell_args, 0)


def test_sell_quote_accounts_for_size_and_fee():
    small = replay.sell_lamports(1_000_000_000, 30_000_000_000, 1_000_000_000_000, 125, 0)
    large = replay.sell_lamports(100_000_000_000, 30_000_000_000, 1_000_000_000_000, 125, 0)
    no_fee = replay.sell_lamports(100_000_000_000, 30_000_000_000, 1_000_000_000_000, 0, 0)
    assert large > small
    assert no_fee > large


def test_net_return_deducts_both_network_fees():
    result = replay.net_return_bps(1_100_000, 1_000_000, 10_000, 20_000)
    assert result == 700.0


def test_capacity_blocks_fourth_overlapping_position():
    trades = [
        {"mint": "a", "status": "resolved", "entry_fill_slot": 10, "exit_fill_slot": 30},
        {"mint": "b", "status": "resolved", "entry_fill_slot": 11, "exit_fill_slot": 31},
        {"mint": "c", "status": "resolved", "entry_fill_slot": 12, "exit_fill_slot": 32},
        {"mint": "d", "status": "resolved", "entry_fill_slot": 13, "exit_fill_slot": 33},
    ]
    accepted, blocked = replay.apply_capacity(trades, 3)
    assert [x["mint"] for x in accepted] == ["a", "b", "c"]
    assert [x["mint"] for x in blocked] == ["d"]


def test_unresolved_position_consumes_capacity():
    trades = [
        {"mint": "a", "status": "unresolved", "entry_fill_slot": 10},
        {"mint": "b", "status": "resolved", "entry_fill_slot": 11, "exit_fill_slot": 30},
        {"mint": "c", "status": "resolved", "entry_fill_slot": 12, "exit_fill_slot": 31},
        {"mint": "d", "status": "resolved", "entry_fill_slot": 13, "exit_fill_slot": 32},
    ]
    accepted, blocked = replay.apply_capacity(trades, 3)
    assert len(accepted) == 3
    assert blocked[0]["mint"] == "d"
