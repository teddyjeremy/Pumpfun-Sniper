import concurrent.futures
import unittest
from unittest.mock import patch

from analysis import dynamic_strategy_position_event_evidence as event_evidence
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
            stake_lamports=stake, quote_mint="So111", route_program_ids=["Router111", "Pool111"],
            expected_version=version, now_ms=now, ttl_ms=50,
        )

    def lifecycle_evidence(self, *, event_type, reservation_id, mint="mint-a",
                           stake=40, event_id="event-1", now=102):
        return {
            "schema_version": "pumpfun-position-event-evidence-v1",
            "event_type": event_type, "status": "confirmed",
            "provider_id": "fixture-position-provider", "provider_version": "1",
            "validation_id": "position-validation", "validation_report_sha256": "d" * 64,
            "event_id": event_id, "signature": "Signature111",
            "reservation_id": reservation_id, "mint": mint, "stake_lamports": stake,
            "quote_mint": "So111", "route_program_ids": ["Router111", "Pool111"],
            "slot": 123, "observed_at_ms": now - 1, "expires_at_ms": now + 100,
            "token_amount_raw": 900 if event_type == "fill_confirmed" else None,
            "output_amount_raw": 800 if event_type == "position_closed" else None,
        }

    def approved_position_provider(self):
        return patch.dict(event_evidence.APPROVED_POSITION_EVENT_PROVIDERS, {
            ("fixture-position-provider", "1"): {
                "validation_id": "position-validation",
                "validation_report_sha256": "d" * 64,
            }
        })

    def test_reservation_consumes_capacity_and_commit_moves_it_to_position(self):
        controller = self.make_controller()
        result = self.reserve(controller, "r1", "mint-a")
        self.assertEqual(result["status"], "pass")
        reservation_id = result["reservation"]["reservation_id"]
        snap = controller.snapshot(now_ms=101)
        self.assertEqual(snap["reserved_count"], 1)
        fill = self.lifecycle_evidence(event_type="fill_confirmed",
                                        reservation_id=reservation_id)
        with self.approved_position_provider():
            committed = controller.commit(
                reservation_id=reservation_id, fill_evidence=fill,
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
            stake_lamports=10, quote_mint="So111", route_program_ids=["Router111"],
            expected_version=0, now_ms=100, ttl_ms=50,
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
                mint=f"mint-{i}", stake_lamports=40, quote_mint="So111",
                route_program_ids=["Router111", "Pool111"],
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

    def test_cleanup_release_is_atomic_without_a_capacity_snapshot(self):
        controller = self.make_controller(max_open_positions=2)
        first = self.reserve(controller, "r1", "mint-a")
        rid = first["reservation"]["reservation_id"]
        # Simulate another candidate mutating the portfolio between the
        # caller's previous snapshot and cleanup.
        snap = controller.snapshot(now_ms=101)
        second = self.reserve(controller, "r2", "mint-b",
                               version=snap["portfolio_version"], now=101)
        self.assertEqual(second["status"], "pass")
        released = controller.release(
            reservation_id=rid, expected_version=None, now_ms=102,
        )
        self.assertEqual(released["status"], "pass")
        self.assertEqual(released["reason"], "reservation_released")
        current = controller.snapshot(now_ms=103)
        self.assertEqual(current["reserved_count"], 1)
        self.assertEqual(current["open_count"], 1)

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
        fill = self.lifecycle_evidence(event_type="fill_confirmed",
                                        reservation_id=rid, now=102)
        with self.approved_position_provider():
            controller.commit(reservation_id=rid, fill_evidence=fill,
                              expected_version=snap["portfolio_version"], now_ms=102)
        snap = controller.snapshot(now_ms=103)
        close = self.lifecycle_evidence(event_type="position_closed",
                                        reservation_id=rid, event_id="close-1", now=104)
        with self.approved_position_provider():
            closed = controller.close_position(
                position_id=rid, close_evidence=close,
                expected_version=snap["portfolio_version"], now_ms=104,
            )
        self.assertEqual(closed["status"], "pass")
        self.assertEqual(controller.snapshot(now_ms=105)["open_count"], 0)

    def test_fill_retry_requires_identical_complete_event_payload(self):
        controller = self.make_controller()
        reserved = self.reserve(controller, "r1", "mint-a")
        rid = reserved["reservation"]["reservation_id"]
        snap = controller.snapshot(now_ms=101)
        fill = self.lifecycle_evidence(event_type="fill_confirmed",
                                       reservation_id=rid, event_id="fill-exact")
        with self.approved_position_provider():
            committed = controller.commit(
                reservation_id=rid, fill_evidence=fill,
                expected_version=snap["portfolio_version"], now_ms=102,
            )
            self.assertEqual(committed["status"], "pass")
            exact_retry = controller.commit(
                reservation_id=rid, fill_evidence=dict(fill),
                expected_version=controller.version, now_ms=103,
            )
            self.assertEqual(exact_retry["reason"], "fill_commit_already_applied")
            altered = dict(fill, signature="DifferentSignature111")
            conflict = controller.commit(
                reservation_id=rid, fill_evidence=altered,
                expected_version=controller.version, now_ms=103,
            )
        self.assertEqual(conflict["status"], "abstain")
        self.assertEqual(conflict["reason"], "fill_retry_payload_conflict")
        self.assertEqual(controller.snapshot(now_ms=104)["position_count"], 1)

    def test_close_retry_requires_identical_complete_event_payload(self):
        controller = self.make_controller()
        reserved = self.reserve(controller, "r1", "mint-a")
        rid = reserved["reservation"]["reservation_id"]
        snap = controller.snapshot(now_ms=101)
        fill = self.lifecycle_evidence(event_type="fill_confirmed",
                                       reservation_id=rid, event_id="fill-close-test")
        with self.approved_position_provider():
            controller.commit(reservation_id=rid, fill_evidence=fill,
                              expected_version=snap["portfolio_version"], now_ms=102)
        snap = controller.snapshot(now_ms=103)
        close = self.lifecycle_evidence(event_type="position_closed",
                                        reservation_id=rid, event_id="close-exact", now=104)
        with self.approved_position_provider():
            closed = controller.close_position(
                position_id=rid, close_evidence=close,
                expected_version=snap["portfolio_version"], now_ms=104,
            )
            self.assertEqual(closed["status"], "pass")
            exact_retry = controller.close_position(
                position_id=rid, close_evidence=dict(close),
                expected_version=controller.version, now_ms=105,
            )
            self.assertEqual(exact_retry["reason"], "position_close_already_applied")
            altered = dict(close, output_amount_raw=801)
            conflict = controller.close_position(
                position_id=rid, close_evidence=altered,
                expected_version=controller.version, now_ms=105,
            )
        self.assertEqual(conflict["status"], "abstain")
        self.assertEqual(conflict["reason"], "close_retry_payload_conflict")
        self.assertEqual(controller.snapshot(now_ms=106)["position_count"], 0)

    def test_same_provider_event_cannot_be_allocated_to_two_positions(self):
        controller = self.make_controller(max_open_positions=2)
        first = self.reserve(controller, "r1", "mint-a")
        second = self.reserve(controller, "r2", "mint-b",
                              version=controller.version, now=101)
        rid1 = first["reservation"]["reservation_id"]
        rid2 = second["reservation"]["reservation_id"]
        fill1 = self.lifecycle_evidence(
            event_type="fill_confirmed", reservation_id=rid1,
            event_id="provider-event-global",
        )
        fill2 = self.lifecycle_evidence(
            event_type="fill_confirmed", reservation_id=rid2, mint="mint-b",
            event_id="provider-event-global",
        )
        with self.approved_position_provider():
            committed = controller.commit(
                reservation_id=rid1, fill_evidence=fill1,
                expected_version=controller.version, now_ms=102,
            )
            self.assertEqual(committed["status"], "pass")
            duplicate = controller.commit(
                reservation_id=rid2, fill_evidence=fill2,
                expected_version=controller.version, now_ms=103,
            )
        self.assertEqual(duplicate["status"], "abstain")
        self.assertEqual(duplicate["reason"], "position_event_already_claimed")
        snapshot = controller.snapshot(now_ms=104)
        self.assertEqual(snapshot["position_count"], 1)
        self.assertEqual(snapshot["reserved_count"], 1)
        self.assertEqual(snapshot["open_count"], 2)

    def test_close_arriving_before_fill_does_not_release_reserved_capacity(self):
        controller = self.make_controller(max_open_positions=1)
        reserved = self.reserve(controller, "r1", "mint-a")
        rid = reserved["reservation"]["reservation_id"]
        premature_close = self.lifecycle_evidence(
            event_type="position_closed", reservation_id=rid,
            event_id="close-before-fill", now=102,
        )
        with self.approved_position_provider():
            out_of_order = controller.close_position(
                position_id=rid, close_evidence=premature_close,
                expected_version=controller.version, now_ms=102,
            )
        self.assertEqual(out_of_order["status"], "abstain")
        self.assertEqual(out_of_order["reason"], "position_not_found")
        snapshot = controller.snapshot(now_ms=103)
        self.assertEqual(snapshot["reserved_count"], 1)
        self.assertEqual(snapshot["position_count"], 0)
        fill = self.lifecycle_evidence(
            event_type="fill_confirmed", reservation_id=rid, now=104,
        )
        with self.approved_position_provider():
            committed = controller.commit(
                reservation_id=rid, fill_evidence=fill,
                expected_version=controller.version, now_ms=104,
            )
        self.assertEqual(committed["status"], "pass")
        self.assertEqual(controller.snapshot(now_ms=105)["position_count"], 1)

    def test_commit_abstains_without_approved_fill_evidence(self):
        controller = self.make_controller()
        reserved = self.reserve(controller, "r1", "mint-a")
        rid = reserved["reservation"]["reservation_id"]
        snap = controller.snapshot(now_ms=101)
        fill = self.lifecycle_evidence(event_type="fill_confirmed",
                                        reservation_id=rid, now=102)
        result = controller.commit(reservation_id=rid, fill_evidence=fill,
                                   expected_version=snap["portfolio_version"], now_ms=102)
        self.assertEqual(result["reason"], "position_event_provider_not_approved")
        self.assertEqual(controller.snapshot(now_ms=102)["reserved_count"], 1)
        self.assertEqual(controller.snapshot(now_ms=102)["position_count"], 0)

    def test_close_abstains_without_approved_close_evidence(self):
        controller = self.make_controller()
        reserved = self.reserve(controller, "r1", "mint-a")
        rid = reserved["reservation"]["reservation_id"]
        snap = controller.snapshot(now_ms=101)
        fill = self.lifecycle_evidence(event_type="fill_confirmed",
                                        reservation_id=rid, now=102)
        with self.approved_position_provider():
            controller.commit(reservation_id=rid, fill_evidence=fill,
                              expected_version=snap["portfolio_version"], now_ms=102)
        snap = controller.snapshot(now_ms=103)
        close = self.lifecycle_evidence(event_type="position_closed",
                                        reservation_id=rid, now=104)
        result = controller.close_position(
            position_id=rid, close_evidence=close,
            expected_version=snap["portfolio_version"], now_ms=104,
        )
        self.assertEqual(result["reason"], "position_event_provider_not_approved")
        self.assertEqual(controller.snapshot(now_ms=104)["position_count"], 1)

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
