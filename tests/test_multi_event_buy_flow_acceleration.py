from pathlib import Path
import importlib.util

ROOT = Path(__file__).resolve().parents[1]
REPLAY_PATH = ROOT / "analysis" / "multi_event_buy_flow_acceleration_replay.py"
spec = importlib.util.spec_from_file_location("multi_event_replay", REPLAY_PATH)
multi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(multi)


def test_two_event_acceleration_uses_only_position_zero_and_one():
    component = "mint-a:1"
    decisions = {component: {
        0: {"mint": "mint-a", "as_of_slot": 100, "features": {
            "external_buy_sol": 0.01, "external_sell_sol": 0.001,
            "external_net_sol": 0.009}},
        1: {"mint": "mint-a", "as_of_slot": 101,
            "as_of_chain_component_id": component,
            "features": {
                "external_buy_sol": 0.04, "external_sell_sol": 0.002,
                "external_net_sol": 0.038},
            "entry_state_post_reserves": [1_000_000_000, 10_000_000_000]},
        # Future position deliberately contains huge buy flow; it must not affect signal.
        2: {"mint": "mint-a", "features": {
            "external_buy_sol": 100.0, "external_sell_sol": 0.0,
            "external_net_sol": 100.0}},
    }}
    states = {component: {2: {"chain_component_id": component, "chain_position": 2}}}
    candidates, diagnostics = multi.build_candidates(
        decisions, states, pressure_threshold=0.02,
        acceleration_min=2.0, second_event_sell_fraction_max=0.5)
    assert len(candidates) == 1
    assert diagnostics[0]["first_event_buy_sol"] == 0.01
    assert diagnostics[0]["second_event_buy_sol"] == 0.03
    assert diagnostics[0]["buy_acceleration_ratio"] == 3.0


def test_non_accelerating_flow_is_rejected():
    component = "mint-b:1"
    decisions = {component: {
        0: {"mint": "mint-b", "as_of_slot": 100, "features": {
            "external_buy_sol": 0.03, "external_sell_sol": 0.0,
            "external_net_sol": 0.03}},
        1: {"mint": "mint-b", "as_of_slot": 101,
            "as_of_chain_component_id": component,
            "features": {
                "external_buy_sol": 0.04, "external_sell_sol": 0.0,
                "external_net_sol": 0.04},
            "entry_state_post_reserves": [1_000_000_000, 10_000_000_000]},
    }}
    states = {component: {2: {"chain_component_id": component, "chain_position": 2}}}
    candidates, _ = multi.build_candidates(
        decisions, states, pressure_threshold=0.02,
        acceleration_min=1.25, second_event_sell_fraction_max=1.0)
    assert candidates == []

def test_zero_first_event_buy_is_not_artificial_acceleration():
    component = "mint-zero:1"
    decisions = {component: {
        0: {"mint": "mint-zero", "as_of_slot": 100, "features": {
            "external_buy_sol": 0.0, "external_sell_sol": 0.0,
            "external_net_sol": 0.0}},
        1: {"mint": "mint-zero", "as_of_slot": 101,
            "as_of_chain_component_id": component,
            "features": {
                "external_buy_sol": 0.04, "external_sell_sol": 0.0,
                "external_net_sol": 0.04},
            "entry_state_post_reserves": [1_000_000_000, 10_000_000_000]},
    }}
    states = {component: {2: {"chain_component_id": component, "chain_position": 2}}}
    candidates, diagnostics = multi.build_candidates(
        decisions, states, pressure_threshold=0.02,
        acceleration_min=1.25, second_event_sell_fraction_max=1.0)
    assert candidates == []
    assert diagnostics[0]["buy_acceleration_ratio"] is None
    assert diagnostics[0]["valid_positive_buy_in_both_events"] is False
