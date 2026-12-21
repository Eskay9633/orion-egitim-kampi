"""Geri test (tools/geritest.py): gelecekten sızma yok, dönem bölünür, aday yalnız SIGNALBOT_ ayarı değiştirir."""

import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import geritest  # noqa: E402
from tests.synthetic import make_candles  # noqa: E402


def write_series(folder: Path, symbol: str) -> None:
    end = 1_760_000_000_000
    for interval, ms, count in (("15m", 900_000, 3000), ("4h", 14_400_000, 400), ("1d", 86_400_000, 300)):
        candles = make_candles(count=count, noise=0.005 * (ms / 900_000) ** 0.5, seed=3, interval_ms=ms)
        shift = end - candles[-1]["close_time"]
        with (folder / f"{symbol}-{interval}.csv").open("w", newline="") as handle:
            writer = csv.writer(handle)
            for c in candles:
                writer.writerow([c["open_time"] + shift, c["open"], c["high"], c["low"], c["close"], c["volume"],
                                 c["close_time"] + shift, c["volume"] * c["close"] * 1000, 100,
                                 c.get("taker_buy_base", c["volume"] / 2), 0, 0])


class GeriTestTest(unittest.TestCase):
    def test_closed_upto_never_returns_forming_candle(self):
        candles = [{"open_time": i * 10, "close_time": i * 10 + 9} for i in range(50)]
        now = 255  # 25. mum (250–259) daha oluşuyor
        got = geritest.closed_upto(candles, now, 100)
        self.assertTrue(all(c["close_time"] < now for c in got))
        self.assertEqual(got[-1]["open_time"], 240)

    def test_microsecond_timestamps_are_normalized(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "X-15m.csv"
            path.write_text("1735689600000000,1,2,0.5,1.5,10,1735690499999999,15,3,5,7,0\n")
            row = geritest.load_csv(path)[0]
            self.assertEqual(row["open_time"], 1735689600000)
            self.assertEqual(row["close_time"], 1735690499999)

    def test_run_labels_periods_and_resolves_only_with_later_candles(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_series(Path(tmp), "TESTUSDT")
            result = geritest.run_one(Path(tmp), ["TESTUSDT"], 12.0, 0.6)
        self.assertGreater(result["adim"], 0)
        self.assertGreater(result["ogrenme"]["kayit"], 0)
        self.assertGreater(result["sinav"]["kayit"], 0)

    def test_candidate_may_only_touch_signalbot_settings(self):
        proc = subprocess.run([sys.executable, str(ROOT / "tools" / "geritest.py"), "--data", "/yok",
                               "--candidate", "kotu:PATH=/tmp"], capture_output=True, text=True)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("SIGNALBOT_", proc.stderr)


if __name__ == "__main__":
    unittest.main()
