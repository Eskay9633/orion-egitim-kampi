"""Tahmin motorunun sentetik veriyle davranış testleri."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import HORIZONS
from signals import forecast
from signals.forecast import (
    build_consensus,
    forecast_all,
    forecast_horizon,
    touch_probability,
)
from tests.synthetic import make_candles, make_order_book

RUNNER = Path(__file__).resolve().parent / "parity_runner.js"

NODE = shutil.which("node") or shutil.which("nodejs")

# Eşiklerin iki yakası. Sabitler yuvarlanırsa bu satırlar kırılır.
BOUNDARY_CASES = [
    (38.10, "YUKARI"),
    (38.09, "YUKARI EĞİLİMLİ"),
    (14.29, "YUKARI EĞİLİMLİ"),
    (14.28, "YATAY / KARARSIZ"),
    (0.0, "YATAY / KARARSIZ"),
    (-14.28, "YATAY / KARARSIZ"),
    (-14.29, "AŞAĞI EĞİLİMLİ"),
    (-38.09, "AŞAĞI EĞİLİMLİ"),
    (-38.10, "AŞAĞI"),
]


class TouchProbabilityTest(unittest.TestCase):
    def test_closer_target_is_more_likely(self) -> None:
        near = touch_probability(1.0, 4.0, 0.0, "up")
        far = touch_probability(6.0, 4.0, 0.0, "up")

        self.assertGreater(near, far)

    def test_bias_helps_matching_direction(self) -> None:
        neutral = touch_probability(3.0, 4.0, 0.0, "up")
        bullish = touch_probability(3.0, 4.0, 60.0, "up")
        bearish = touch_probability(3.0, 4.0, -60.0, "up")

        self.assertGreater(bullish, neutral)
        self.assertLess(bearish, neutral)

    def test_probability_stays_in_range(self) -> None:
        for distance in (0.01, 1.0, 50.0):
            value = touch_probability(distance, 3.0, 20.0, "down")
            self.assertGreaterEqual(value, 3.0)
            self.assertLessEqual(value, 95.0)


class ForecastHorizonTest(unittest.TestCase):
    def run_forecast(self, candles, order_book=None, change_24h=0.0):
        return forecast_horizon(
            symbol="TESTUSDT",
            horizon_config=HORIZONS["short"],
            candles=candles,
            order_book=order_book,
            change_24h=change_24h,
        )

    def test_uptrend_produces_bullish_bias(self) -> None:
        candles = make_candles(drift=0.004, noise=0.004, seed=1)
        result = self.run_forecast(candles)

        self.assertGreater(result["bias"], 10)
        self.assertGreater(result["direction_score"], 0)
        self.assertEqual(result["primary_direction"], "up")

    def test_downtrend_produces_bearish_bias(self) -> None:
        candles = make_candles(
            drift=-0.004,
            noise=0.004,
            taker_share=0.42,
            seed=2,
        )

        result = self.run_forecast(candles)

        self.assertLess(result["bias"], -10)
        self.assertLess(result["direction_score"], 0)
        self.assertEqual(result["primary_direction"], "down")

    def test_the_label_boundaries_did_not_move(self) -> None:
        """Eşikler eski yüzde ölçeğindeki yerlerinde kalmalı.

        Yön etiketleri eskiden `50 + eğilim × 0,42` ile üretilen
        bir yüzde üzerinde eşikleniyordu (%66 / %56 / %44 / %34).
        O yüzde ölçülmediği için kaldırıldı; eşikler ise puana
        **birebir** taşındı. Sabitler bunun için `16/0.42` ve
        `6/0.42` biçiminde yazılı — yuvarlanırlarsa hangi coinin
        "YUKARI", hangisinin "YUKARI EĞİLİMLİ" sayıldığı sessizce
        değişir.
        """

        self.assertAlmostEqual(
            50 + forecast.DIRECTION_STRONG * 0.42, 66.0, places=9
        )
        self.assertAlmostEqual(
            50 + forecast.DIRECTION_LEAN * 0.42, 56.0, places=9
        )

        for score, label in BOUNDARY_CASES:
            with self.subTest(score):
                self.assertEqual(
                    forecast.direction_label(score)["label"],
                    label,
                )

    @unittest.skipUnless(NODE, "node bulunamadı")
    def test_the_label_boundaries_match_javascript(self) -> None:
        result = subprocess.run(
            [NODE, str(RUNNER)],
            input=json.dumps({
                "mode": "direction_label",
                "scores": [score for score, _ in BOUNDARY_CASES],
            }),
            capture_output=True,
            text=True,
            timeout=60,
        )

        if result.returncode != 0:
            raise AssertionError(result.stderr[:1500])

        self.assertEqual(
            json.loads(result.stdout)["labels"],
            [label for _, label in BOUNDARY_CASES],
        )

    def test_targets_are_ordered_and_bounded(self) -> None:
        candles = make_candles(drift=0.003, seed=3)
        result = self.run_forecast(candles)

        price = result["price"]

        self.assertTrue(result["up_targets"])
        self.assertTrue(result["down_targets"])

        distances = [
            target["distance_percent"]
            for target in result["up_targets"]
        ]

        self.assertEqual(distances, sorted(distances))

        for target in result["up_targets"]:
            self.assertGreater(target["price"], price)
            self.assertLess(target["zone_low"], target["price"])
            self.assertGreater(target["zone_high"], target["price"])
            self.assertGreaterEqual(target["probability"], 3.0)

        for target in result["down_targets"]:
            self.assertLess(target["price"], price)

    def test_nearer_target_has_higher_probability(self) -> None:
        candles = make_candles(drift=0.002, seed=4)
        targets = self.run_forecast(candles)["up_targets"]

        probabilities = [target["probability"] for target in targets]

        self.assertEqual(
            probabilities,
            sorted(probabilities, reverse=True),
        )

    def test_expected_range_contains_price(self) -> None:
        candles = make_candles(seed=5)
        result = self.run_forecast(candles)

        self.assertLess(result["expected_range"]["low"], result["price"])
        self.assertGreater(result["expected_range"]["high"], result["price"])

    def test_invalidation_sits_on_correct_side(self) -> None:
        bullish = self.run_forecast(
            make_candles(drift=0.004, seed=6)
        )

        self.assertLess(
            bullish["invalidation"]["price"],
            bullish["price"],
        )

        bearish = self.run_forecast(
            make_candles(drift=-0.004, taker_share=0.4, seed=7)
        )

        self.assertGreater(
            bearish["invalidation"]["price"],
            bearish["price"],
        )

    def test_order_book_imbalance_moves_bias(self) -> None:
        candles = make_candles(seed=8)
        price = candles[-1]["close"]

        buy_side = self.run_forecast(
            candles,
            order_book=make_order_book(price, imbalance=0.45),
        )

        sell_side = self.run_forecast(
            candles,
            order_book=make_order_book(price, imbalance=-0.45),
        )

        self.assertGreater(buy_side["bias"], sell_side["bias"])

    def test_ask_wall_becomes_a_target_level(self) -> None:
        candles = make_candles(drift=0.002, seed=9)
        price = candles[-1]["close"]

        book = make_order_book(price, imbalance=0.1, wall_index=12)
        result = self.run_forecast(candles, order_book=book)

        sources = {
            source
            for level in result["levels"]["above"]
            for source in level["sources"]
        }

        self.assertIn("Satış duvarı", sources)

    def test_overextended_move_is_penalised(self) -> None:
        candles = make_candles(drift=0.004, seed=10)

        calm = self.run_forecast(candles, change_24h=2.0)
        extended = self.run_forecast(candles, change_24h=30.0)

        self.assertLess(extended["bias"], calm["bias"])

    def test_short_history_raises(self) -> None:
        with self.assertRaises(ValueError):
            self.run_forecast(make_candles(count=20))

    def test_confidence_is_bounded(self) -> None:
        result = self.run_forecast(make_candles(drift=0.005, seed=11))

        self.assertGreaterEqual(result["confidence"], 5)
        self.assertLessEqual(result["confidence"], 95)


class ForecastAllTest(unittest.TestCase):
    def build_intervals(self, drift: float, seed: int) -> dict:
        return {
            HORIZONS["short"]["interval"]: make_candles(
                drift=drift,
                seed=seed,
            ),
            HORIZONS["medium"]["interval"]: make_candles(
                drift=drift * 2,
                seed=seed + 100,
            ),
            HORIZONS["long"]["interval"]: make_candles(
                drift=drift * 3,
                seed=seed + 200,
            ),
        }

    def test_all_horizons_present(self) -> None:
        result = forecast_all(
            symbol="TESTUSDT",
            candles_by_interval=self.build_intervals(0.003, 20),
        )

        self.assertEqual(
            set(result["horizons"]),
            {"short", "medium", "long"},
        )

        for horizon in result["horizons"].values():
            self.assertNotIn("error", horizon)
            self.assertIn("summary", horizon)

    def test_consensus_follows_direction(self) -> None:
        bullish = forecast_all(
            symbol="TESTUSDT",
            candles_by_interval=self.build_intervals(0.004, 30),
        )["consensus"]

        self.assertEqual(bullish["direction"], "up")

        bearish = forecast_all(
            symbol="TESTUSDT",
            candles_by_interval=self.build_intervals(-0.004, 40),
        )["consensus"]

        self.assertEqual(bearish["direction"], "down")

    def test_missing_candles_do_not_crash(self) -> None:
        result = forecast_all(
            symbol="TESTUSDT",
            candles_by_interval={},
        )

        for horizon in result["horizons"].values():
            self.assertIn("error", horizon)

        self.assertEqual(result["consensus"]["direction"], "neutral")

    def test_consensus_handles_single_horizon(self) -> None:
        consensus = build_consensus({
            "short": {
                "key": "short",
                "bias": 40.0,
                "primary_direction": "up",
            },
        })

        self.assertEqual(consensus["direction"], "up")


class FactorListTest(unittest.TestCase):
    """Ekrandaki gerekçe listesi hesaplanan etkenlerin tamamıdır."""

    def test_drivers_are_the_head_of_the_full_list(self) -> None:
        from config import HORIZONS
        from signals.forecast import forecast_horizon
        from tests.synthetic import make_candles

        horizon = forecast_horizon(
            symbol="TESTUSDT",
            horizon_config=HORIZONS["medium"],
            candles=make_candles(drift=0.002, seed=31),
        )

        full = horizon["factor_list"]
        self.assertGreater(len(full), len(horizon["drivers"]))
        self.assertEqual(
            [item["name"] for item in horizon["drivers"]],
            [item["name"] for item in full[: len(horizon["drivers"])]],
        )
        impacts = [abs(item["impact"]) for item in full]
        self.assertEqual(impacts, sorted(impacts, reverse=True))

    def test_screen_renders_the_full_list(self) -> None:
        from pathlib import Path

        app = (Path(__file__).resolve().parents[1] / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("function renderFactorList(horizon)", app)
        self.assertIn("horizon.factor_list", app)


if __name__ == "__main__":
    unittest.main()
