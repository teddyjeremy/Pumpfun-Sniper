import unittest

from analysis.build_route_evidence import derive_route_record


MINT = "Mint111111111111111111111111111111111111"


class RouteEvidenceTests(unittest.TestCase):
    def security(self, curve="pass", migration="pass", state="not_migrated"):
        return {
            "mint": MINT,
            "observed_at": "2027-01-01T10:00:01Z",
            "observed_slot": 100,
            "policy_version": "pumpfun-security-policy-v1",
            "checks": {
                "bonding_curve": {"status": curve},
                "migration": {"status": migration,
                              "evidence": {"state": state} if state else {}},
            },
        }

    def launch(self):
        return {"mint": MINT, "bonding_curve": "curve-address",
                "associated_bonding_curve": "curve-token-account"}

    def test_verified_pre_migration_curve_passes(self):
        row = derive_route_record(self.security(), self.launch())
        self.assertEqual(row["status"], "pass")
        self.assertEqual(row["route_type"], "normal_pumpfun_bonding_curve")
        self.assertEqual(row["observed_slot"], 100)

    def test_migrated_route_is_not_normal_curve_route(self):
        row = derive_route_record(self.security(state="migrated"), self.launch())
        self.assertEqual(row["status"], "fail")
        self.assertIsNone(row["route_type"])

    def test_unknown_curve_or_migration_stays_unknown(self):
        row = derive_route_record(self.security(curve="unknown"), self.launch())
        self.assertEqual(row["status"], "unknown")

    def test_missing_launch_curve_addresses_stays_unknown(self):
        row = derive_route_record(self.security(), {"mint": MINT})
        self.assertEqual(row["status"], "unknown")
        self.assertEqual(row["reason"], "launch_curve_addresses_missing")

    def test_failed_curve_security_fails_route(self):
        row = derive_route_record(self.security(curve="fail"), self.launch())
        self.assertEqual(row["status"], "fail")


if __name__ == "__main__":
    unittest.main()
