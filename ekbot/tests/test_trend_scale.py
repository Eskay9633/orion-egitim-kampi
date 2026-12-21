"""Eğilim eşiği mumun boyuna göre ölçeklenir.

Formasyon tek başına sinyal değildir; **nerede oluştuğu**
önemlidir. Düşüş sonrası çekiç, yükseliş ortasındaki çekiçten
daha anlamlıdır ve bu yüzden 0,8 ağırlık alır, 0,4 değil.

O ayrım "önceki eğilim" okumasına dayanır. Eşik sabit %0,6
olduğunda okuma dilime göre bozuluyordu: on beş dakikalık mumda
%0,6 gerçek bir eğilimdir, günlük mumda gürültüdür. Ölçüldü —
günlük seride "yatay" yalnızca %4,8 çıkıyordu, yani neredeyse
her formasyon eğilim içinde sayılıp güçlü ağırlık alıyordu.

Bu, hedeflerin vadeye göre ölçeklenmemesiyle aynı hatadır.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analysis.patterns import prior_trend, trend_threshold
from tests.synthetic import fake_request_json

RUNNER = Path(__file__).resolve().parent / "parity_runner.js"

NODE = shutil.which("node") or shutil.which("nodejs")

# Hiçbir dilimde "yatay" bu kadarın altına düşmemeli. Düşerse
# eşik o dilimin gürültüsünün altında kalmış demektir.
MIN_FLAT_SHARE = 15.0


def series(interval: str) -> list[dict]:
    rows = fake_request_json(
        "/api/v3/klines",
        {"symbol": "SOLUSDT", "interval": interval, "limit": 300},
    )

    return [
        {
            "open": float(row[1]),
            "high": float(row[2]),
            "low": float(row[3]),
            "close": float(row[4]),
        }
        for row in rows
    ]


def flat_share(candles: list[dict]) -> float:
    trends = [prior_trend(candles, index) for index in range(6, len(candles))]

    return trends.count("flat") / len(trends) * 100


class TrendScaleTest(unittest.TestCase):
    def test_flat_survives_on_every_timeframe(self):
        """Günlük mumda da "yatay" diye bir şey olmalı."""

        for interval in ("15m", "1h", "4h", "1d"):
            with self.subTest(interval=interval):
                share = flat_share(series(interval))

                self.assertGreater(
                    share,
                    MIN_FLAT_SHARE,
                    f"{interval}: yatay yalnızca %{share:.1f} — eşik "
                    "bu dilimin gürültüsünün altında kalmış",
                )

    def test_threshold_grows_with_the_candle(self):
        """Eşik, mum uzadıkça büyümeli."""

        thresholds = [
            trend_threshold(series(interval), 200)
            for interval in ("15m", "1h", "4h", "1d")
        ]

        for index in range(1, len(thresholds)):
            self.assertGreater(
                thresholds[index],
                thresholds[index - 1],
                f"eşik büyümüyor: {thresholds}",
            )

    def test_dead_market_does_not_call_every_tick_a_trend(self):
        """Gürültü sıfıra yakınsa eşik tabanda durmalı."""

        flat = [
            {"open": 100.0, "high": 100.0, "low": 100.0, "close": 100.0}
            for _ in range(60)
        ]

        self.assertGreater(trend_threshold(flat, 50), 0)

    def test_a_real_move_is_still_a_trend(self):
        """Ölçek eklendi diye gerçek eğilim kaybolmamalı."""

        candles = [
            {
                "open": 100.0 + index,
                "high": 100.5 + index,
                "low": 99.5 + index,
                "close": 100.0 + index,
            }
            for index in range(60)
        ]

        self.assertEqual(prior_trend(candles, 50), "up")

        falling = [
            {
                "open": 100.0 - index * 0.5,
                "high": 100.5 - index * 0.5,
                "low": 99.5 - index * 0.5,
                "close": 100.0 - index * 0.5,
            }
            for index in range(60)
        ]

        self.assertEqual(prior_trend(falling, 50), "down")

    @unittest.skipUnless(NODE, "node bulunamadı")
    def test_both_engines_read_the_same_trend(self):
        for interval in ("15m", "4h", "1d"):
            with self.subTest(interval=interval):
                candles = series(interval)
                indexes = list(range(40, 300, 17))

                mine = [prior_trend(candles, index) for index in indexes]

                result = subprocess.run(
                    [NODE, str(RUNNER)],
                    input=json.dumps({
                        "mode": "patterns",
                        "candles": candles,
                        "indexes": indexes,
                    }),
                    capture_output=True,
                    text=True,
                    timeout=60,
                )

                if result.returncode != 0:
                    raise AssertionError(result.stderr[:1500])

                theirs = json.loads(result.stdout)

                self.assertEqual(mine, theirs["trends"])

                for index, position in enumerate(indexes):
                    self.assertAlmostEqual(
                        trend_threshold(candles, position),
                        theirs["thresholds"][index],
                        places=9,
                    )


if __name__ == "__main__":
    unittest.main()
