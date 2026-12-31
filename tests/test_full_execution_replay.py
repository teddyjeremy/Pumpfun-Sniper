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



def test_failed_attempts_delay_fills_and_charge_extra_network_fees():
    component = "mint-a:1"
    states = {component: {
        pos: {
            "chain_component_id": component,
            "chain_position": pos,
            "slot": 100 + pos,
            "post_virtual_sol_reserves": 30_000_000_000,
            "post_virtual_token_reserves": 1_000_000_000_000,
            "fee_bps": 125,
        }
        for pos in range(0, 9)
    }}
    decisions = {component: {
        1: {"features": {}},
        6: {"features": {
            "recent_5_event_external_count": 5,
            "recent_5_event_external_net_sol": -0.01,
            "recent_5_event_external_sell_count": 2,
        }},
    }}
    entry = {
        "mint": "mint-a",
        "as_of_chain_component_id": component,
        "as_of_slot": 101,
    }
    trade = replay.replay_one(
        entry, decisions, states,
        entry_delay_events=0, exit_delay_events=0,
        entry_failed_attempts=1, exit_failed_attempts=1,
        slippage_bps=0, stake_lamports=17_241_379,
        network_fee_entry_lamports=65_000,
        network_fee_exit_lamports=65_000,
        max_hold_events=0,
    )
    assert trade["status"] == "resolved"
    assert trade["entry_fill_position"] == 2
    assert trade["exit_fill_position"] == 7
    assert trade["network_fee_entry_total_lamports"] == 130_000
    assert trade["network_fee_exit_total_lamports"] == 130_000

def test_replay_can_signal_at_position_zero_and_fill_at_position_one():
    component = "mint-early:1"
    states = {component: {
        pos: {
            "chain_component_id": component,
            "chain_position": pos,
            "slot": 200 + pos,
            "post_virtual_sol_reserves": 30_000_000_000,
            "post_virtual_token_reserves": 1_000_000_000_000,
            "fee_bps": 125,
        }
        for pos in range(0, 8)
    }}
    decisions = {component: {
        1: {"features": {}},
        5: {"features": {
            "recent_5_event_external_count": 5,
            "recent_5_event_external_net_sol": -0.01,
            "recent_5_event_external_sell_count": 2,
        }},
    }}
    entry = {"mint": "mint-early", "as_of_chain_component_id": component, "as_of_slot": 200}
    trade = replay.replay_one(
        entry, decisions, states,
        entry_delay_events=1, exit_delay_events=0,
        entry_failed_attempts=0, exit_failed_attempts=0,
        slippage_bps=0, stake_lamports=17_241_379,
        network_fee_entry_lamports=65_000,
        network_fee_exit_lamports=65_000,
        max_hold_events=0, signal_position=0,
    )
    assert trade["signal_position"] == 0
    assert trade["entry_fill_position"] == 1
    assert trade["status"] == "resolved"


def test_unresolved_after_entry_retains_entry_network_fee_accounting():
    component = "mint-no-exit:1"
    states = {component: {
        pos: {
            "chain_component_id": component,
            "chain_position": pos,
            "slot": 300 + pos,
            "post_virtual_sol_reserves": 30_000_000_000,
            "post_virtual_token_reserves": 1_000_000_000_000,
            "fee_bps": 125,
        }
        for pos in range(0, 5)
    }}
    decisions = {component: {
        1: {"features": {}},
        2: {"features": {"recent_5_event_external_count": 2,
                         "recent_5_event_external_net_sol": 0.01,
                         "recent_5_event_external_sell_count": 0}},
    }}
    entry = {"mint": "mint-no-exit", "as_of_chain_component_id": component,
             "as_of_slot": 301}
    trade = replay.replay_one(
        entry, decisions, states,
        entry_delay_events=0, exit_delay_events=0,
        entry_failed_attempts=1, exit_failed_attempts=0,
        slippage_bps=100, stake_lamports=15_000_000,
        network_fee_entry_lamports=65_000,
        network_fee_exit_lamports=65_000,
        max_hold_events=0,
    )
    assert trade["status"] == "unresolved"
    assert trade["reason"] == "exit_signal_not_observed_before_capture_or_horizon"
    assert trade["network_fee_entry_lamports_per_attempt"] == 65_000
    assert trade["network_fee_entry_total_lamports"] == 130_000
