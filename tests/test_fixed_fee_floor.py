import importlib.util
import unittest
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "analysis" / "dynamic-exit-replay.py"
spec = importlib.util.spec_from_file_location("dynamic_exit_replay", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
fixed_fee_floor_lamports = mod.fixed_fee_floor_lamports


class FixedFeeFloorTests(unittest.TestCase):
    def test_round_trip_fee_floor_scales_with_allowed_share(self):
        self.assertEqual(fixed_fee_floor_lamports(65_000, 5.0), 2_600_000)
        self.assertEqual(fixed_fee_floor_lamports(65_000, 10.0), 1_300_000)
        self.assertEqual(fixed_fee_floor_lamports(65_000, 2.5), 5_200_000)

    def test_disabled_floor_preserves_existing_behavior(self):
        self.assertEqual(fixed_fee_floor_lamports(65_000, None), 0)

    def test_invalid_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            fixed_fee_floor_lamports(65_000, 0)
        with self.assertRaises(ValueError):
            fixed_fee_floor_lamports(-1, 5)


if __name__ == "__main__":
    unittest.main()
