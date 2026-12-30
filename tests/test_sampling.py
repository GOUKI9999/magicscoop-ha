import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components/magicscoop"))
from diagnostic_sampling import Sampling, reading


class SamplingTests(unittest.TestCase):
    def test_raw(self):
        for v in (0, 1):
            self.assertEqual(reading({"x": v}, "x", 12), v)
        for v in (None, False, 2, "0"):
            self.assertIsNone(reading({"x": v}, "x", 12))
        self.assertIsNone(reading({"x": 0}, "x", 241))

    @patch("diagnostic_sampling.monotonic")
    def test_limits(self, clock):
        s = Sampling()
        clock.return_value = 100
        s.update(1, {"DeviceStatus": 3})
        self.assertIsNone(s.due())
        s.update(1, {"DeviceStatus": 7})
        self.assertEqual(s.due(), 1)
        s.update(2, {"DeviceStatus": 4, "DeviceSubStatus": 5})
        self.assertEqual(s.due(), 2)
        clock.return_value = 105
        self.assertEqual(s.due(), 2)
        self.assertIsNone(s.due())
        clock.return_value = 110
        self.assertEqual(s.due(), 1)
        s.blocked_until = 150
        self.assertIsNone(s.due())
        clock.return_value = 170
        self.assertIsNone(s.due())
        clock.return_value = 701
        s.update(1, {"DeviceStatus": 7})
        self.assertIsNone(s.due())
