import unittest

from kitdev.core.duration import format_duration


class DurationTests(unittest.TestCase):
    def test_omit_zero_units(self):
        cases = {
            0: "0s",
            0.9: "0s",
            -1: "0s",
            11: "11s",
            60: "1m",
            71: "1m 11s",
            3600: "1h",
            3605: "1h 5s",
            3660: "1h 1m",
            86400: "1d",
            86460: "1d 1m",
            90061: "1d 1h 1m 1s",
        }
        for seconds, expected in cases.items():
            with self.subTest(seconds=seconds):
                self.assertEqual(format_duration(seconds), expected)


if __name__ == "__main__":
    unittest.main()
