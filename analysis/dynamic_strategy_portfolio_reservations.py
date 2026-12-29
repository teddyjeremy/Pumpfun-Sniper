"""Thread-safe, offline portfolio reservation contract.

This module allocates bounded portfolio capacity for research simulations.
It performs no persistence, networking, signing, or live execution. A process
must use one shared controller instance for atomicity; multiple processes need
a separately validated transactional store and are intentionally unsupported.
"""
from __future__ import annotations

import hashlib
import threading


U64_MAX = (1 << 64) - 1


def _is_exact_int(value, *, minimum=0, maximum=U64_MAX):
    return (isinstance(value, int) and not isinstance(value, bool)
            and minimum <= value <= maximum)


def _result(status, reason, **details):
    return {"status": status, "reason": reason, **details}


class PortfolioReservationController:
    """Atomic in-process capacity ledger with explicit snapshot versioning."""

    def __init__(self, *, portfolio_id, max_open_positions, max_total_stake_lamports,
                 max_position_stake_lamports):
        if not isinstance(portfolio_id, str) or not portfolio_id.strip():
            raise ValueError("portfolio_id_invalid")
        self.portfolio_id = portfolio_id
        for name, value in (
            ("max_open_positions", max_open_positions),
            ("max_total_stake_lamports", max_total_stake_lamports),
            ("max_position_stake_lamports", max_position_stake_lamports),
        ):
            if not _is_exact_int(value, minimum=1):
                raise ValueError(name + "_invalid")
        if max_position_stake_lamports > max_total_stake_lamports:
            raise ValueError("position_limit_exceeds_portfolio_limit")
        self.max_open_positions = max_open_positions
        self.max_total_stake_lamports = max_total_stake_lamports
        self.max_position_stake_lamports = max_position_stake_lamports
        self._lock = threading.RLock()
        self._version = 0
        self._reservations = {}
        self._positions = {}
        self._requests = {}

    @property
    def version(self):
        with self._lock:
            return self._version

    def _expire(self, now_ms):
        changed = False
        for item in self._reservations.values():
            if item["status"] == "reserved" and item["expires_at_ms"] <= now_ms:
                item["status"] = "expired"
                changed = True
        if changed:
            self._version += 1

    def _usage(self):
        active_reservations = [
            r for r in self._reservations.values() if r["status"] == "reserved"
        ]
        active_positions = list(self._positions.values())
        return {
            "open_count": len(active_positions) + len(active_reservations),
            "stake_lamports": (
                sum(p["stake_lamports"] for p in active_positions)
                + sum(r["stake_lamports"] for r in active_reservations)
            ),
            "reserved_count": len(active_reservations),
            "position_count": len(active_positions),
        }

    def snapshot(self, *, now_ms):
        if not _is_exact_int(now_ms):
            return _result("abstain", "now_ms_invalid")
        with self._lock:
            self._expire(now_ms)
            usage = self._usage()
            return _result(
                "pass", "snapshot_current", portfolio_version=self._version,
                max_open_positions=self.max_open_positions,
                max_total_stake_lamports=self.max_total_stake_lamports,
                max_position_stake_lamports=self.max_position_stake_lamports,
                **usage,
            )

    def reserve(self, *, portfolio_id, request_id, mint, stake_lamports,
                expected_version, now_ms, ttl_ms):
        """Reserve capacity once; same request/payload retries are idempotent."""
        for name, value in (("portfolio_id", portfolio_id),
                            ("request_id", request_id), ("mint", mint)):
            if not isinstance(value, str) or not value.strip():
                return _result("abstain", name + "_invalid")
        if not _is_exact_int(stake_lamports, minimum=1):
            return _result("abstain", "stake_lamports_invalid")
        if not _is_exact_int(expected_version):
            return _result("abstain", "expected_version_invalid")
        if not _is_exact_int(now_ms):
            return _result("abstain", "now_ms_invalid")
        if not _is_exact_int(ttl_ms, minimum=1):
            return _result("abstain", "ttl_ms_invalid")
        if stake_lamports > self.max_position_stake_lamports:
            return _result("reject", "per_position_risk_limit_exceeded")

        if portfolio_id != self.portfolio_id:
            return _result("reject", "portfolio_identity_mismatch")
        request_key = (portfolio_id, request_id)
        payload = (mint, stake_lamports)
        with self._lock:
            existing_id = self._requests.get(request_key)
            if existing_id is not None:
                existing = self._reservations[existing_id]
                if (existing["mint"], existing["stake_lamports"]) != payload:
                    return _result("reject", "idempotency_payload_conflict")
                self._expire(now_ms)
                return _result(
                    "pass" if existing["status"] == "reserved" else "abstain",
                    "idempotent_retry_" + existing["status"],
                    reservation=dict(existing), portfolio_version=self._version,
                )

            self._expire(now_ms)
            if expected_version != self._version:
                return _result("abstain", "stale_portfolio_snapshot",
                               portfolio_version=self._version)
            if any(r["mint"] == mint and r["status"] == "reserved"
                   for r in self._reservations.values()) or any(
                       p["mint"] == mint for p in self._positions.values()
                   ):
                return _result("reject", "mint_already_reserved_or_open")
            usage = self._usage()
            if usage["open_count"] >= self.max_open_positions:
                return _result("abstain", "position_capacity_exhausted",
                               portfolio_version=self._version)
            if usage["stake_lamports"] + stake_lamports > self.max_total_stake_lamports:
                return _result("abstain", "portfolio_risk_budget_exceeded",
                               portfolio_version=self._version)
            reservation_id = hashlib.sha256(
                (portfolio_id + "\\0" + request_id + "\\0" + mint + "\\0"
                 + str(stake_lamports)).encode("utf-8")
            ).hexdigest()
            reservation = {
                "reservation_id": reservation_id,
                "portfolio_id": portfolio_id,
                "request_id": request_id,
                "mint": mint,
                "stake_lamports": stake_lamports,
                "created_at_ms": now_ms,
                "expires_at_ms": now_ms + ttl_ms,
                "status": "reserved",
                "created_at_portfolio_version": self._version,
            }
            self._reservations[reservation_id] = reservation
            self._requests[request_key] = reservation_id
            self._version += 1
            return _result("pass", "capacity_reserved",
                           reservation=dict(reservation),
                           portfolio_version=self._version)

    def inspect_reservation(self, *, reservation_id, mint, stake_lamports, now_ms):
        """Return a live reservation only when all candidate bindings match."""
        if not isinstance(reservation_id, str) or not reservation_id:
            return _result("abstain", "reservation_id_invalid")
        if not isinstance(mint, str) or not mint.strip():
            return _result("abstain", "mint_invalid")
        if not _is_exact_int(stake_lamports, minimum=1) or not _is_exact_int(now_ms):
            return _result("abstain", "stake_or_time_invalid")
        with self._lock:
            self._expire(now_ms)
            item = self._reservations.get(reservation_id)
            if item is None:
                return _result("abstain", "reservation_not_found")
            if item["status"] != "reserved":
                return _result("abstain", "reservation_not_active")
            if item["mint"] != mint or item["stake_lamports"] != stake_lamports:
                return _result("reject", "reservation_candidate_binding_mismatch")
            if item["portfolio_id"] != self.portfolio_id:
                return _result("reject", "reservation_portfolio_binding_mismatch")
            return _result("pass", "reservation_verified",
                           reservation=dict(item), portfolio_version=self._version)

    def commit(self, *, reservation_id, expected_version, now_ms):
        """Convert a live reservation into an open-position allocation."""
        if not isinstance(reservation_id, str) or not reservation_id:
            return _result("abstain", "reservation_id_invalid")
        if not _is_exact_int(expected_version) or not _is_exact_int(now_ms):
            return _result("abstain", "version_or_time_invalid")
        with self._lock:
            self._expire(now_ms)
            item = self._reservations.get(reservation_id)
            if item is None:
                return _result("abstain", "reservation_not_found")
            if item["status"] != "reserved":
                return _result("abstain", "reservation_not_active",
                               reservation_status=item["status"])
            if expected_version != self._version:
                return _result("abstain", "stale_portfolio_snapshot",
                               portfolio_version=self._version)
            if item["expires_at_ms"] <= now_ms:
                item["status"] = "expired"
                self._version += 1
                return _result("abstain", "reservation_expired",
                               portfolio_version=self._version)
            self._positions[reservation_id] = {
                "position_id": reservation_id,
                "mint": item["mint"],
                "stake_lamports": item["stake_lamports"],
                "opened_at_ms": now_ms,
            }
            item["status"] = "committed"
            self._version += 1
            return _result("pass", "reservation_committed",
                           position=dict(self._positions[reservation_id]),
                           portfolio_version=self._version)

    def release(self, *, reservation_id, expected_version, now_ms):
        """Release an unused reservation; repeated releases are harmless."""
        if not isinstance(reservation_id, str) or not reservation_id:
            return _result("abstain", "reservation_id_invalid")
        if not _is_exact_int(expected_version) or not _is_exact_int(now_ms):
            return _result("abstain", "version_or_time_invalid")
        with self._lock:
            self._expire(now_ms)
            item = self._reservations.get(reservation_id)
            if item is None:
                return _result("abstain", "reservation_not_found")
            if item["status"] == "released":
                return _result("pass", "reservation_already_released",
                               portfolio_version=self._version)
            if item["status"] != "reserved":
                return _result("abstain", "reservation_not_active",
                               reservation_status=item["status"])
            if expected_version != self._version:
                return _result("abstain", "stale_portfolio_snapshot",
                               portfolio_version=self._version)
            item["status"] = "released"
            self._version += 1
            return _result("pass", "reservation_released",
                           portfolio_version=self._version)

    def close_position(self, *, position_id, expected_version, now_ms):
        """Release committed exposure after a separately verified close event."""
        if not isinstance(position_id, str) or not position_id:
            return _result("abstain", "position_id_invalid")
        if not _is_exact_int(expected_version) or not _is_exact_int(now_ms):
            return _result("abstain", "version_or_time_invalid")
        with self._lock:
            self._expire(now_ms)
            if expected_version != self._version:
                return _result("abstain", "stale_portfolio_snapshot",
                               portfolio_version=self._version)
            position = self._positions.pop(position_id, None)
            if position is None:
                return _result("abstain", "position_not_found")
            self._version += 1
            return _result("pass", "position_capacity_released",
                           position=dict(position), portfolio_version=self._version)
