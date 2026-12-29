import concurrent.futures
import unittest

from analysis.dynamic_strategy_portfolio_reservations import (
    PortfolioReservationController,
)


class PortfolioReservationTests(unittest.TestCase):
    def make_controller(self, **overrides):
        values = {
            "portfolio_id": "paper-portfolio",
            "max_open_positions": 2,
            "max_total_stake_lamports": 100,
            "max_position_stake_lamports": 80,
        }
        values.update(overrides)
        return PortfolioReservationController(**values)

    def reserve(self, controller, request_id, mint, stake=40, version=None, now=100):
        if version is None:
            version = controller.snapshot(now_ms=now)["portfolio_version"]
        return controller.reserve(
            portfolio_id="paper-portfolio", request_id=request_id, mint=mint,
            stake_lamports=stake, expected_version=version, now_ms=now, ttl_ms=50,
        )

    def test_reservation_consumes_capacity_and_commit_moves_it_to_position(self):
        controller = self.make_controller()
        result = self.reserve(controller, "r1", "mint-a")
        self.assertEqual(result["status"], "pass")
        reservation_id = result["reservation"]["reservation_id"]
        snap = controller.snapshot(now_ms=101)
        self.assertEqual(snap["reserved_count"], 1)
        committed = controller.commit(
            reservation_id=reservation_id,
            expected_version=snap["portfolio_version"], now_ms=102,
        )
        self.assertEqual(committed["status"], "pass")
        snap = controller.snapshot(now_ms=103)
        self.assertEqual(snap["reserved_count"], 0)
        self.assertEqual(snap["position_count"], 1)
        self.assertEqual(snap["stake_lamports"], 40)

    def test_same_request_and_payload_is_idempotent(self):
        controller = self.make_controller()
        first = self.reserve(controller, "r1", "mint-a")
        second = self.reserve(controller, "r1", "mint-a", version=0)
        self.assertEqual(first["reservation"]["reservation_id"],
                         second["reservation"]["reservation_id"])
        self.assertEqual(second["reason"], "idempotent_retry_reserved")
        self.assertEqual(controller.snapshot(now_ms=101)["reserved_count"], 1)

    def test_controller_rejects_another_portfolio_identity(self):
        controller = self.make_controller()
        result = controller.reserve(
            portfolio_id="different-portfolio", request_id="r1", mint="mint-a",
            stake_lamports=10, expected_version=0, now_ms=100, ttl_ms=50,
        )
        self.assertEqual(result["reason"], "portfolio_identity_mismatch")

    def test_same_request_with_different_payload_is_rejected(self):
        controller = self.make_controller()
        self.reserve(controller, "r1", "mint-a")
        result = self.reserve(controller, "r1", "mint-b", version=0)
        self.assertEqual(result["status"], "reject")
        self.assertEqual(result["reason"], "idempotency_payload_conflict")

    def test_stale_snapshot_cannot_overbook_capacity(self):
        controller = self.make_controller(max_open_positions=1)
        first = self.reserve(controller, "r1", "mint-a", version=0)
        self.assertEqual(first["status"], "pass")
        second = self.reserve(controller, "r2", "mint-b", version=0)
        self.assertEqual(second["status"], "abstain")
        self.assertEqual(second["reason"], "stale_portfolio_snapshot")
        current = controller.snapshot(now_ms=101)
        third = self.reserve(controller, "r3", "mint-b",
                             version=current["portfolio_version"])
        self.assertEqual(third["reason"], "position_capacity_exhausted")

    def test_concurrent_reservations_only_one_wins_last_slot(self):
        controller = self.make_controller(max_open_positions=1)
        version = controller.snapshot(now_ms=100)["portfolio_version"]

        def attempt(i):
            return controller.reserve(
                portfolio_id="paper-portfolio", request_id=f"r{i}",
                mint=f"mint-{i}", stake_lamports=40,
                expected_version=version, now_ms=100, ttl_ms=50,
            )

        with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(attempt, range(12)))
        self.assertEqual(sum(r["status"] == "pass" for r in results), 1)
        self.assertEqual(controller.snapshot(now_ms=101)["open_count"], 1)

    def test_expired_reservation_releases_capacity(self):
        controller = self.make_controller(max_open_positions=1)
        first = self.reserve(controller, "r1", "mint-a", now=100)
        self.assertEqual(first["status"], "pass")
        retry = self.reserve(controller, "r1", "mint-a", version=0, now=151)
        self.assertEqual(retry["reason"], "idempotent_retry_expired")
        snap = controller.snapshot(now_ms=151)
        second = self.reserve(controller, "r2", "mint-b",
                               version=snap["portfolio_version"], now=151)
        self.assertEqual(second["status"], "pass")

    def test_release_is_idempotent_and_frees_budget(self):
        controller = self.make_controller(max_open_positions=1)
        first = self.reserve(controller, "r1", "mint-a")
        rid = first["reservation"]["reservation_id"]
        snap = controller.snapshot(now_ms=101)
        released = controller.release(
            reservation_id=rid, expected_version=snap["portfolio_version"], now_ms=102,
        )
        self.assertEqual(released["status"], "pass")
        again = controller.release(
            reservation_id=rid, expected_version=0, now_ms=103,
        )
        self.assertEqual(again["reason"], "reservation_already_released")
        snap = controller.snapshot(now_ms=104)
        second = self.reserve(controller, "r2", "mint-b",
                              version=snap["portfolio_version"], now=104)
        self.assertEqual(second["status"], "pass")

    def test_duplicate_mint_cannot_be_reserved_twice(self):
        controller = self.make_controller()
        self.reserve(controller, "r1", "mint-a")
        snap = controller.snapshot(now_ms=101)
        result = self.reserve(controller, "r2", "mint-a",
                              version=snap["portfolio_version"], now=101)
        self.assertEqual(result["reason"], "mint_already_reserved_or_open")

    def test_portfolio_and_per_position_limits_are_enforced(self):
        controller = self.make_controller(max_total_stake_lamports=60,
                                          max_position_stake_lamports=50)
        first = self.reserve(controller, "r1", "mint-a", stake=40)
        self.assertEqual(first["status"], "pass")
        snap = controller.snapshot(now_ms=101)
        second = self.reserve(controller, "r2", "mint-b", stake=30,
                              version=snap["portfolio_version"], now=101)
        self.assertEqual(second["reason"], "portfolio_risk_budget_exceeded")
        oversized = self.reserve(controller, "r3", "mint-c", stake=51,
                                 version=snap["portfolio_version"], now=101)
        self.assertEqual(oversized["reason"], "per_position_risk_limit_exceeded")

    def test_close_position_releases_open_exposure(self):
        controller = self.make_controller(max_open_positions=1)
        first = self.reserve(controller, "r1", "mint-a")
        rid = first["reservation"]["reservation_id"]
        snap = controller.snapshot(now_ms=101)
        controller.commit(reservation_id=rid,
                          expected_version=snap["portfolio_version"], now_ms=102)
        snap = controller.snapshot(now_ms=103)
        closed = controller.close_position(
            position_id=rid, expected_version=snap["portfolio_version"], now_ms=104,
        )
        self.assertEqual(closed["status"], "pass")
        self.assertEqual(controller.snapshot(now_ms=105)["open_count"], 0)

    def test_invalid_numeric_inputs_reject_bool_float_and_negative(self):
        for bad in (True, 1.0, -1, "1"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.make_controller(max_open_positions=bad)
        controller = self.make_controller()
        result = self.reserve(controller, "r1", "mint-a", stake=True)
        self.assertEqual(result["reason"], "stake_lamports_invalid")


if __name__ == "__main__":
    unittest.main()
