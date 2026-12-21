"""Hedef olasılığı: dokunma değil, **yarış**.

Bot "hedefe dokunma olasılığı" hesaplıyordu. Ama defter bunu
ölçmüyor: `journal.resolve` hedef ile geçersizleme arasında bir
yarış görür — sınır önce kırılırsa kayıt tutmadı sayılır, fiyat
sonradan hedefe gitse bile. Tek bariyerli olasılık her zaman bu
yarıştan büyüktür; bot ölçüldüğünden **başka** bir sayı
söylüyordu.

Ölçülen kalibrasyon da bunu gösterdi: "%65-80" kovasında 49
kayıt, gerçekleşen ~%48. Yirmi puanın üzerinde bir iddia farkı.

Yeni sayı iki **gerçek üst sınırın** küçüğüdür:

* hedefe vade içinde hiç dokunulmuyorsa önce de dokunulamaz,
* sınırsız sürede bile hedefe önce varma payı bu kadardır.

İkisi de matematiksel olarak kesin sınırdır. Burası bunu Monte
Carlo ile — yani formülden bağımsız, yürüyüşü fiilen simüle
ederek — doğrular.
"""

from __future__ import annotations

import json
import math
import random
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from signals.forecast import (
    HORIZONS,
    HORIZON_ORDER,
    barrier_touch,
    build_targets,
    forecast_all,
    race_share,
    touch_probability,
)
from tests.synthetic import make_candles

RUNNER = Path(__file__).resolve().parent / "parity_runner.js"

NODE = shutil.which("node") or shutil.which("nodejs")

# Vade dilimlerinin mum uzunlukları (sentetik seri için).
INTERVAL_MS = {
    "15m": 900_000,
    "1h": 3_600_000,
    "4h": 14_400_000,
    "1d": 86_400_000,
    "5m": 300_000,
    "30m": 1_800_000,
    "2h": 7_200_000,
}

# Simülasyon ile formül arasında kabul edilen en büyük sapma.
# Ölçüldü: en kötü durum 3,0 puan.
TOLERANCE = 4.0


def simulate(
    target: float,
    stop: float,
    sigma: float,
    bias: float,
    direction: str,
    paths: int = 4000,
    steps: int = 200,
    seed: int = 7,
) -> float:
    """Yürüyüşü fiilen koştur: hedefe mi sınıra mı önce değiyor?

    Sürüklenme **fiyat** çerçevesindedir: pozitif eğilim yukarı
    iter, aşağı senaryoda bu hedefin aleyhinedir.
    """

    generator = random.Random(seed)

    drift = sigma * (bias / 100) * 0.5
    sign = 1 if direction == "up" else -1

    step_sigma = sigma / math.sqrt(steps)
    step_drift = drift / steps

    hits = 0

    for _ in range(paths):
        value = 0.0

        for _ in range(steps):
            value += step_drift + generator.gauss(0, step_sigma)

            if sign * value >= target:
                hits += 1
                break

            if sign * value <= -stop:
                break

    return hits / paths * 100


# hedef%, sınır%, oynaklık%, eğilim, yön
CASES = [
    (0.72, 0.57, 1.2, 30, "up"),
    (1.00, 0.60, 1.5, 40, "up"),
    (1.50, 0.90, 2.2, 50, "up"),
    (2.50, 1.20, 3.5, 55, "up"),
    (0.90, 0.90, 1.0, 0, "up"),
    (1.00, 0.60, 1.5, -40, "up"),
    (0.80, 1.60, 1.2, 20, "up"),
    (1.00, 0.60, 1.5, 40, "down"),
    (2.00, 0.50, 1.0, 60, "up"),
    (0.50, 2.00, 1.0, -60, "up"),
    (1.20, 1.20, 1.0, -30, "down"),
    (0.60, 0.90, 0.8, 15, "down"),
]


class TouchProbabilityTest(unittest.TestCase):
    def test_it_matches_a_simulated_race(self):
        """Formül, yürüyüşün fiilen ürettiği oranı vermeli."""

        for target, stop, sigma, bias, direction in CASES:
            with self.subTest(f"{target}/{stop}/{sigma}/{bias}/{direction}"):
                stated = touch_probability(
                    target, sigma, bias, direction, stop
                )

                actual = simulate(target, stop, sigma, bias, direction)

                self.assertAlmostEqual(
                    stated,
                    actual,
                    delta=TOLERANCE,
                    msg=(
                        f"bot %{stated:.0f} diyor, "
                        f"simülasyon %{actual:.0f} veriyor"
                    ),
                )

    def test_the_old_one_barrier_number_was_always_too_high(self):
        """Asıl hata: sınır hesaba katılmıyordu.

        Tek bariyerli olasılık yarıştan **her zaman** büyüktür;
        botun söylediği sayı bu yüzden şişikti.
        """

        for target, stop, sigma, bias, direction in CASES:
            with self.subTest(f"{target}/{stop}"):
                one_barrier = touch_probability(
                    target, sigma, bias, direction
                )

                race = touch_probability(
                    target, sigma, bias, direction, stop
                )

                self.assertLessEqual(race, one_barrier)

    def test_a_closer_stop_lowers_the_odds(self):
        near = touch_probability(1.0, 1.5, 30, "up", 0.4)
        far = touch_probability(1.0, 1.5, 30, "up", 1.6)

        self.assertLess(near, far)

    def test_a_farther_target_lowers_the_odds(self):
        near = touch_probability(0.6, 1.5, 30, "up", 0.8)
        far = touch_probability(2.4, 1.5, 30, "up", 0.8)

        self.assertLess(far, near)

    def test_the_bias_pushes_the_right_way(self):
        up = touch_probability(1.0, 1.5, 55, "up", 0.8)
        flat = touch_probability(1.0, 1.5, 0, "up", 0.8)
        down = touch_probability(1.0, 1.5, -55, "up", 0.8)

        self.assertLess(down, flat)
        self.assertLess(flat, up)

    def test_a_down_scenario_mirrors_an_up_one(self):
        """Aynı geometri, ters yön: eğilim de terse dönmeli."""

        self.assertEqual(
            touch_probability(1.0, 1.5, 40, "down", 0.6),
            touch_probability(1.0, 1.5, -40, "up", 0.6),
        )

    def test_no_stop_keeps_the_single_barrier_reading(self):
        """Sınır bilinmiyorsa eski davranış sürer."""

        self.assertEqual(
            touch_probability(1.0, 1.5, 30, "up", 0.0),
            round(barrier_touch(1.0, 1.5, 1.5 * 0.3 * 0.5) * 100, 1),
        )

    def test_a_driftless_barrier_is_the_reflection_principle(self):
        """Sürüklenme sıfırken tam formül 2·(1-Φ(d/σ))'ya iner."""

        from signals.forecast import normal_cdf

        self.assertAlmostEqual(
            barrier_touch(1.0, 1.5, 0.0),
            2 * (1 - normal_cdf(1.0 / 1.5)),
            places=9,
        )

    def test_a_driftless_race_is_gamblers_ruin(self):
        self.assertAlmostEqual(race_share(1.0, 3.0, 0.0), 0.75, places=9)

    def test_the_reading_stays_inside_its_bounds(self):
        for target, stop, sigma, bias, direction in CASES:
            with self.subTest(f"{target}/{stop}"):
                value = touch_probability(
                    target, sigma, bias, direction, stop
                )

                self.assertGreaterEqual(value, 3.0)
                self.assertLessEqual(value, 95.0)

    def test_targets_are_scored_against_their_own_stop(self):
        """Uçtan uca: hedef listesi sınırı görmezden gelemez.

        `build_targets` sınırı almazsa eski şişik sayı geri gelir.
        """

        levels = [
            {"price": 101.0, "strength": 0.8, "sources": ["yapı"]},
            {"price": 102.5, "strength": 0.7, "sources": ["yapı"]},
        ]

        common = {
            "price": 100.0,
            "levels": levels,
            "direction": "up",
            "move_percent": 2.0,
            "bias": 35.0,
            "atr_value": 0.5,
            "precision_reference": 100.0,
        }

        without = build_targets(**common)
        with_stop = build_targets(**common, stop_percent=0.8)

        self.assertTrue(without, "fikstür hedef üretmedi")

        # En yakın hedefte sınır bağlar: asıl düşüş oradadır.
        self.assertLess(
            with_stop[0]["probability"],
            without[0]["probability"] - 10,
        )

        # Uzak hedeflerde "vade içinde hiç dokunulur mu" sınırı
        # zaten daha dar; orada sayı değişmeyebilir. Ama hiçbir
        # hedefte **yükselmemelidir**.
        for loose, tight in zip(without, with_stop):
            self.assertLessEqual(
                tight["probability"],
                loose["probability"],
            )

    def test_the_forecast_hands_each_target_its_own_stop(self):
        """Uçtan uca: motor sınırı hedeflere gerçekten geçiriyor.

        `build_targets` doğru hesaplasa bile `forecast_horizon`
        sınırı vermezse eski şişik sayı geri gelir; bu test o
        kabloyu bağlar.
        """

        candles = {
            HORIZONS[key]["interval"]: make_candles(
                seed=11,
                count=300,
                drift=0.0006,
                interval_ms=INTERVAL_MS[HORIZONS[key]["interval"]],
            )
            for key in HORIZON_ORDER
        }

        result = forecast_all(
            symbol="TESTUSDT",
            candles_by_interval=candles,
            change_24h=3.0,
        )

        checked = 0

        for key in HORIZON_ORDER:
            horizon = result["horizons"].get(key)

            if not horizon or not horizon.get("primary_targets"):
                continue

            stop = abs(horizon["invalidation"]["distance_percent"])
            move = horizon["expected_range"]["move_percent"]

            for target in horizon["primary_targets"]:
                self.assertEqual(
                    target["probability"],
                    touch_probability(
                        target["distance_percent"],
                        move,
                        horizon["bias"],
                        horizon["primary_direction"],
                        stop,
                    ),
                    f"{key} / {target['label']} sınırı görmüyor",
                )

                checked += 1

        self.assertGreater(checked, 0, "fikstür hiç hedef üretmedi")

    @unittest.skipUnless(NODE, "node bulunamadı")
    def test_parity_with_javascript(self):
        cases = [
            {
                "distance": target,
                "move": sigma,
                "bias": bias,
                "direction": direction,
                "stop": stop,
            }
            for target, stop, sigma, bias, direction in CASES
        ] + [
            # Sınırsız okuma da aynı olmalı.
            {
                "distance": 1.0,
                "move": 1.5,
                "bias": 30,
                "direction": "up",
                "stop": 0,
            },
        ]

        result = subprocess.run(
            [NODE, str(RUNNER)],
            input=json.dumps({
                "mode": "touch_probability",
                "cases": cases,
            }),
            capture_output=True,
            text=True,
            timeout=60,
        )

        if result.returncode != 0:
            raise AssertionError(result.stderr[:1500])

        self.assertEqual(
            json.loads(result.stdout)["values"],
            [
                touch_probability(
                    item["distance"],
                    item["move"],
                    item["bias"],
                    item["direction"],
                    item["stop"],
                )
                for item in cases
            ],
        )


if __name__ == "__main__":
    unittest.main()
