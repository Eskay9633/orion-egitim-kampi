"""Veri kalitesi: aykırı baskı, dayanıklı oynaklık ve veri güveni.

Bu testler botun en kritik varsayımını korur: **kötü veri güveni
artıramaz.** Tek bir hatalı tik ölçüleri savurmamalı, ama gerçek
bir oynaklık patlaması da bastırılmamalıdır. İkisi arasındaki
ayrımı yapan şey büyüklük değil sürekliliktir.

Her ölçü iki motorda da aynı sonucu vermelidir.
"""

from __future__ import annotations

import copy
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analysis import indicators, quality
from market.binance import candle_quality
from signals.quotes import build as build_quotes
from signals.forecast import forecast_all
from tests.synthetic import make_candles

RUNNER = Path(__file__).resolve().parent / "parity_runner.js"

NODE = shutil.which("node") or shutil.which("nodejs")


def run(payload: dict) -> dict:
    result = subprocess.run(
        [NODE, str(RUNNER)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=60,
    )

    if result.returncode != 0:
        raise AssertionError(result.stderr[:1500])

    return json.loads(result.stdout)


def calm() -> list[dict]:
    return make_candles(count=300, drift=0.0006, noise=0.004)


def with_bad_print(candles: list[dict], index: int = -5) -> list[dict]:
    """Tek bir hatalı tik: bir mumun fitili aniden %25 fırlıyor."""

    bozuk = copy.deepcopy(candles)
    bozuk[index]["high"] *= 1.25

    return bozuk


def with_real_burst(candles: list[dict], count: int = 30) -> list[dict]:
    """Gerçek oynaklık patlaması: son mumların tamamı genişliyor."""

    gercek = copy.deepcopy(candles)

    for candle in gercek[-count:]:
        middle = (candle["high"] + candle["low"]) / 2

        candle["high"] = middle + (candle["high"] - middle) * 6
        candle["low"] = middle - (middle - candle["low"]) * 6

    return gercek


class RobustMeasureTest(unittest.TestCase):
    """Dayanıklı ölçü neyi bastırıp neyi bastırmamalı."""

    def test_clean_series_is_untouched(self) -> None:
        """Normal piyasada dayanıklı ATR klasik ATR'den sapmaz."""

        candles = calm()

        classic = indicators.atr(candles)
        robust = quality.robust_atr(candles)

        self.assertLess(abs(robust / classic - 1), 0.10)

    def test_single_bad_print_is_contained(self) -> None:
        """Tek hatalı tik ATR'yi katlamamalı.

        Klasik ATR bu seride üç katına çıkıyor; ölçü buna teslim
        olursa beklenen aralık ve olasılık şişer.
        """

        candles = calm()
        bozuk = with_bad_print(candles)

        classic = indicators.atr(bozuk)
        robust = quality.robust_atr(bozuk)
        baseline = quality.robust_atr(candles)

        # Klasik ölçü gerçekten savruluyor mu? (testin dayanağı)
        self.assertGreater(classic / indicators.atr(candles), 2.5)

        # Dayanıklı ölçü savrulmuyor.
        self.assertLess(robust / baseline, 1.5)

    def test_real_burst_is_not_suppressed(self) -> None:
        """Gerçek oynaklık patlaması bastırılmamalı.

        Bu testin kırılması botun gerçek hareketi görmediği
        anlamına gelir; hatalı tiki bastırmaktan daha kötüdür.
        """

        candles = calm()
        gercek = with_real_burst(candles)

        classic = indicators.atr(gercek)
        robust = quality.robust_atr(gercek)

        self.assertGreater(robust / quality.robust_atr(candles), 4.0)
        self.assertGreater(robust / classic, 0.85)

    def test_outlier_detection_separates_the_two(self) -> None:
        candles = calm()

        yalniz = quality.true_range_outliers(
            with_bad_print(candles),
            4.0,
        )

        surekli = quality.true_range_outliers(
            with_real_burst(candles),
            4.0,
        )

        # Yalnız kalan uçuk çok yüksek bir orana ulaşır;
        # süreklilik gösteren hareket eşiği kendisiyle yükseltir.
        self.assertGreater(yalniz["max_ratio"], 5.0)
        self.assertLess(surekli["max_ratio"], yalniz["max_ratio"] / 2)


class RepairTest(unittest.TestCase):
    """Onarım yalnızca fitili sınırlamalı."""

    def test_open_and_close_are_never_touched(self) -> None:
        candles = with_bad_print(calm())

        repaired, report = quality.repair_candles(candles)

        self.assertGreater(report["count"], 0)

        for before, after in zip(candles, repaired):
            self.assertEqual(before["open"], after["open"])
            self.assertEqual(before["close"], after["close"])
            self.assertEqual(before["open_time"], after["open_time"])
            self.assertEqual(before["volume"], after["volume"])

    def test_repaired_candle_stays_valid(self) -> None:
        candles = with_bad_print(calm())
        repaired, _ = quality.repair_candles(candles)

        for candle in repaired:
            self.assertGreaterEqual(candle["high"], candle["low"])
            self.assertGreaterEqual(
                candle["high"],
                max(candle["open"], candle["close"]),
            )
            self.assertLessEqual(
                candle["low"],
                min(candle["open"], candle["close"]),
            )

    def test_wick_only_is_clamped_not_the_body(self) -> None:
        """Gövdesi geniş bir mum gerçek harekettir, dokunulmaz."""

        candles = calm()

        # Gövdesi uçuk olan tek mum: fitil değil, yaşanmış hareket.
        candles[-5]["close"] = candles[-5]["open"] * 1.25
        candles[-5]["high"] = candles[-5]["close"]

        repaired, _ = quality.repair_candles(candles)

        self.assertEqual(repaired[-5]["high"], candles[-5]["high"])

    def test_clean_series_is_barely_changed(self) -> None:
        candles = calm()
        repaired, report = quality.repair_candles(candles)

        self.assertLess(report["count"], len(candles) * 0.02)


class DataConfidenceTest(unittest.TestCase):
    """Veri güveni puanı ve tavanları."""

    def report(self, **overrides) -> dict:
        base = {
            "interval": "15m",
            "stale": False,
            "gaps": 0,
            "closed_count": 300,
            "outliers": {"count": 0, "max_ratio": 0.0, "share": 0.0},
        }

        base.update(overrides)

        return base

    def test_clean_data_is_fully_trusted(self) -> None:
        trust = quality.data_confidence([self.report()])

        self.assertEqual(trust["score"], 100)
        self.assertEqual(trust["level"], "yüksek")
        self.assertEqual(trust["reasons"], [])

    def test_missing_data_is_zero(self) -> None:
        trust = quality.data_confidence([])

        self.assertEqual(trust["score"], 0)
        self.assertEqual(trust["reasons"][0]["code"], "veri_yok")

    def test_stale_data_collapses_trust(self) -> None:
        trust = quality.data_confidence([self.report(stale=True)])

        self.assertLessEqual(trust["score"], 60)
        self.assertIn(
            "eski",
            [item["code"] for item in trust["reasons"]],
        )

    def test_each_defect_lowers_the_score(self) -> None:
        temiz = quality.data_confidence([self.report()])["score"]

        for kwargs, code in (
            ({"gaps": 2}, "delik"),
            ({"closed_count": 30}, "az_mum"),
            (
                {"outliers": {"count": 2, "max_ratio": 12.0}},
                "aykiri",
            ),
        ):
            trust = quality.data_confidence([self.report(**kwargs)])

            self.assertLess(trust["score"], temiz, kwargs)
            self.assertIn(
                code,
                [item["code"] for item in trust["reasons"]],
            )

    def test_clock_skew_lowers_trust(self) -> None:
        trust = quality.data_confidence(
            [self.report()],
            clock={"skew_ms": 60_000},
        )

        self.assertLess(trust["score"], 100)
        self.assertIn(
            "saat",
            [item["code"] for item in trust["reasons"]],
        )

    def test_score_never_leaves_range(self) -> None:
        trust = quality.data_confidence([
            self.report(
                stale=True,
                gaps=99,
                closed_count=1,
                outliers={"count": 50, "max_ratio": 90.0},
            )
        ])

        self.assertGreaterEqual(trust["score"], 0)
        self.assertEqual(trust["level"], "çok düşük")

    def test_probability_ceiling_only_shrinks(self) -> None:
        self.assertEqual(quality.probability_ceiling(100), 95.0)
        self.assertEqual(quality.probability_ceiling(0), 50.0)

        # Tavan puanla birlikte tekdüze artmalı.
        previous = 0.0

        for score in range(0, 101, 10):
            ceiling = quality.probability_ceiling(score)

            self.assertGreaterEqual(ceiling, previous)
            self.assertLessEqual(ceiling, 95.0)

            previous = ceiling


class ForecastImpactTest(unittest.TestCase):
    """Zincirin ucu: kötü veri güveni artırmamalı."""

    def read(self, candles: list[dict]) -> dict:
        reference = candles[-1]["close_time"] + 1

        reports = [candle_quality(candles, "15m", reference)]
        trust = quality.data_confidence(reports)

        repaired, _ = quality.repair_candles(candles)

        horizon = forecast_all(
            symbol="TESTUSDT",
            candles_by_interval={
                "15m": repaired,
                "4h": repaired,
                "1d": repaired,
            },
            change_24h=1.0,
            data_confidence=trust,
        )["horizons"]["short"]

        return {
            "trust": trust["score"],
            "confidence": horizon["confidence"],
            "probability": horizon["primary_targets"][0]["probability"],
            "move": horizon["expected_range"]["move_percent"],
        }

    def test_bad_print_does_not_inflate_the_signal(self) -> None:
        """Botun en tehlikeli hatası: hatalı veriyle emin olmak.

        Onarımdan önce tek bir kötü tik olasılığı %95'e, beklenen
        aralığı dört katına çıkarıyordu.
        """

        temiz = self.read(calm())
        bozuk = self.read(with_bad_print(calm()))

        self.assertLess(bozuk["probability"], 90.0)
        self.assertLess(bozuk["move"], temiz["move"] * 2)

    def test_real_burst_still_widens_the_range(self) -> None:
        temiz = self.read(calm())
        gercek = self.read(with_real_burst(calm()))

        self.assertGreater(gercek["move"], temiz["move"] * 2)

    def test_confidence_never_exceeds_data_trust(self) -> None:
        for candles in (calm(), with_bad_print(calm())):
            reading = self.read(candles)

            self.assertLessEqual(
                reading["confidence"],
                reading["trust"],
            )


@unittest.skipUnless(NODE, "node bulunamadı")
class GapCutTest(unittest.TestCase):
    """Delik: ölçmek yetmez, göstergeden de çıkarılmalı.

    Delikli seriyi kesintisiz sanan bir gösterge, deliğin iki
    yakasını yan yana koyup olmamış bir sıçramayı gerçek sanar.
    Kesintisiz son parça yeterince uzunsa analiz onunla yapılır;
    değilse tam seri kalır — eldeki tek şey delikli seriyse onu
    atmak sinyali büsbütün susturur.
    """

    STEP = 15 * 60_000

    def series(self, count: int) -> list[dict]:
        candles = make_candles(count=count)

        for index, candle in enumerate(candles):
            candle["open_time"] = index * self.STEP
            candle["close_time"] = candle["open_time"] + self.STEP - 1

        return candles

    def punch(self, candles: list[dict], at: int) -> list[dict]:
        """`at` indisinden sonrasını ileri kaydırarak delik açar."""

        holed = copy.deepcopy(candles)

        for candle in holed[at:]:
            candle["open_time"] += self.STEP * 20
            candle["close_time"] += self.STEP * 20

        return holed

    def test_clean_series_is_untouched(self) -> None:
        candles = self.series(200)

        kept, report = quality.contiguous_tail(candles, self.STEP, 60)

        self.assertFalse(report["applied"])
        self.assertEqual(len(kept), 200)

    def test_gap_is_cut_when_tail_is_long_enough(self) -> None:
        candles = self.punch(self.series(200), 40)

        kept, report = quality.contiguous_tail(candles, self.STEP, 60)

        self.assertTrue(report["applied"])
        self.assertEqual(report["dropped"], 40)
        self.assertEqual(len(kept), 160)
        self.assertEqual(kept[0]["open_time"], candles[40]["open_time"])

    def test_short_tail_keeps_the_whole_series(self) -> None:
        """Kalan parça göstergeyi besleyemiyorsa seri bölünmez."""

        candles = self.punch(self.series(200), 170)

        kept, report = quality.contiguous_tail(candles, self.STEP, 60)

        self.assertFalse(report["applied"])
        self.assertEqual(len(kept), 200)

    def test_last_gap_wins(self) -> None:
        """İki delik varsa sondaki geçerlidir."""

        candles = self.punch(self.punch(self.series(240), 30), 80)

        kept, report = quality.contiguous_tail(candles, self.STEP, 60)

        self.assertTrue(report["applied"])
        self.assertEqual(report["dropped"], 80)

    def test_gap_no_longer_fakes_a_jump(self) -> None:
        """Deliğin iki yakası arasındaki sıçrama ATR'yi şişirmemeli."""

        candles = self.series(200)

        holed = copy.deepcopy(candles)

        for candle in holed[186:]:
            candle["open_time"] += self.STEP * 20
            candle["close_time"] += self.STEP * 20

            # Delikten sonra fiyat başka bir seviyede.
            for key in ("open", "high", "low", "close"):
                candle[key] *= 1.4

        whole = indicators.atr(holed)

        kept, report = quality.contiguous_tail(holed, self.STEP, 14)

        self.assertTrue(report["applied"])

        cut = indicators.atr(kept)

        self.assertLess(cut, whole)

    def test_matches_javascript(self) -> None:
        cases = [
            (self.series(200), 60),
            (self.punch(self.series(200), 40), 60),
            (self.punch(self.series(200), 170), 60),
            (self.punch(self.punch(self.series(240), 30), 80), 60),
        ]

        for candles, minimum in cases:
            kept, report = quality.contiguous_tail(
                candles, self.STEP, minimum
            )

            js = run({
                "mode": "quality",
                "operation": "contiguous_tail",
                "candles": candles,
                "step_ms": self.STEP,
                "minimum": minimum,
            })

            self.assertEqual(report, js["report"])
            self.assertEqual(
                [candle["open_time"] for candle in kept],
                js["open_times"],
            )


class QuoteDivergenceTest(unittest.TestCase):
    """Borsalar ayrışıyorsa bot kendi fiyatından emin olamaz.

    Diğer borsaların fiyatı zaten çekiliyordu ve ayrışma
    ölçülüyordu; ama veri güvenine hiç girmiyordu. Sağlama için
    veri çekip sonucunu kullanmamak, tek kaynağa güvenmekle aynı
    şeydi. Bu testler bağlantının kurulu kaldığını sınar.
    """

    def rows(self, others: list[float]) -> list[dict]:
        rows = [{
            "exchange": "binance",
            "name": "Binance Global",
            "short": "Binance",
            "price": 100.0,
            "color": "#f0b90b",
            "mark": "B",
        }]

        for index, price in enumerate(others):
            rows.append({
                "exchange": f"borsa{index}",
                "name": f"Borsa {index}",
                "short": f"B{index}",
                "price": price,
                "color": "#888888",
                "mark": "X",
            })

        return rows

    def test_agreeing_exchanges_do_not_reduce_trust(self) -> None:
        report = build_quotes(self.rows([100.02, 99.98]))

        trust = quality.data_confidence([], quotes=report)

        # Rapor boşken puan zaten sıfırdır; ayrışma cezası
        # aranmamalı.
        codes = [reason["code"] for reason in trust["reasons"]]

        self.assertNotIn("borsa_ayrisma", codes)

    def test_diverging_exchanges_reduce_trust(self) -> None:
        candles = calm()
        reports = [candle_quality(candles, "15m", candles[-1]["close_time"])]

        temiz = quality.data_confidence(
            reports,
            quotes=build_quotes(self.rows([100.02, 99.98])),
        )

        ayrik = quality.data_confidence(
            reports,
            quotes=build_quotes(self.rows([103.0, 97.5])),
        )

        self.assertLess(ayrik["score"], temiz["score"])

        self.assertIn(
            "borsa_ayrisma",
            [reason["code"] for reason in ayrik["reasons"]],
        )

    def test_detail_feeds_quotes_into_trust(self) -> None:
        """Servis, ayrışmayı gerçekten puana veriyor mu?

        Ayrı bir test: fonksiyon doğru çalışsa da servis onu
        çağırmayı unutursa bağlantı yine kopuk olur.
        """

        source = Path("signals/service.py").read_text(encoding="utf-8")

        çağrı = source.split("trust = data_confidence(")[1].split(")")[0]

        self.assertIn("quotes=quotes_report", çağrı)


class QualityParityTest(unittest.TestCase):
    """İki motor aynı veriyi aynı okumalı."""

    def test_outlier_report_matches(self) -> None:
        for name, candles in (
            ("temiz", calm()),
            ("kötü tik", with_bad_print(calm())),
            ("gerçek patlama", with_real_burst(calm())),
        ):
            js = run({
                "mode": "quality",
                "operation": "outliers",
                "candles": candles,
            })

            py = quality.true_range_outliers(candles, 4.0)

            self.assertEqual(py["count"], js["count"], name)
            self.assertEqual(py["indices"], js["indices"], name)
            self.assertAlmostEqual(
                py["max_ratio"],
                js["max_ratio"],
                places=6,
                msg=name,
            )

    def test_robust_atr_matches(self) -> None:
        for candles in (calm(), with_bad_print(calm())):
            js = run({
                "mode": "quality",
                "operation": "robust_atr",
                "candles": candles,
            })

            self.assertAlmostEqual(
                quality.robust_atr(candles),
                js["robust"],
                places=9,
            )

    def test_repair_matches(self) -> None:
        candles = with_bad_print(calm())

        js = run({
            "mode": "quality",
            "operation": "repair",
            "candles": candles,
        })

        repaired, report = quality.repair_candles(candles)

        self.assertEqual(report["count"], js["report"]["count"])
        self.assertEqual(report["indices"], js["report"]["indices"])

        for produced, expected in zip(repaired, js["candles"]):
            self.assertAlmostEqual(
                produced["high"],
                expected["high"],
                places=9,
            )
            self.assertAlmostEqual(
                produced["low"],
                expected["low"],
                places=9,
            )

    def test_data_confidence_matches(self) -> None:
        reports = [
            {
                "interval": "15m",
                "stale": False,
                "gaps": 2,
                "closed_count": 300,
                "outliers": {"count": 2, "max_ratio": 9.5, "share": 0.01},
            },
            {
                "interval": "4h",
                "stale": True,
                "gaps": 0,
                "closed_count": 40,
                "outliers": {"count": 0, "max_ratio": 0.0, "share": 0.0},
            },
        ]

        clock = {"skew_ms": 42_000}

        js = run({
            "mode": "quality",
            "operation": "confidence",
            "reports": reports,
            "clock": clock,
        })

        py = quality.data_confidence(reports, clock=clock)

        self.assertEqual(json.loads(json.dumps(py)), js)

    def test_ceilings_match(self) -> None:
        scores = [0, 17, 40, 55, 70, 88, 100]

        js = run({
            "mode": "quality",
            "operation": "ceilings",
            "scores": scores,
        })

        self.assertEqual(
            [quality.confidence_ceiling(score) for score in scores],
            js["confidence"],
        )

        for score, produced in zip(scores, js["probability"]):
            self.assertAlmostEqual(
                quality.probability_ceiling(score),
                produced,
                places=9,
            )


if __name__ == "__main__":
    unittest.main()
