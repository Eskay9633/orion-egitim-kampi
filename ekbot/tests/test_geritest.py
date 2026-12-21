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


def day(close: float, open_: float) -> dict:
    return {"open": open_, "close": close}


def fake_entry(horizon: str, regime: str, created: int, gross: float, reach: float) -> dict:
    # giriş ortası 100; çıkış fiyatı brüt getiriyi, hedef uzaklığı verir
    return {
        "symbol": "X", "created_at": created, "horizon": horizon, "rejim": regime, "direction": "up",
        "rule_action": "ALIM İZLENEBİLİR", "entry_low": 99.0, "entry_high": 101.0, "price": 100.0,
        "outcome_price": 100.0 + gross, "target": 100.0 + reach,
        "entered": True, "rule_version": _rule_version(),
    }


def _rule_version() -> int:
    from signals import journal
    return journal.RULE_VERSION


class HorizonAnalysisTest(unittest.TestCase):
    def setUp(self):
        from signals import journal
        self.journal = journal

    def test_record_crossing_the_split_belongs_to_neither_period(self):
        cut = 1_000
        self.assertEqual(geritest.period_of(100, 900, cut), "ogrenme")
        # sınırdan önce açılıp sınav döneminde sonuçlanan: sınavın fiyatını taşır, öğrenmeye giremez
        self.assertIsNone(geritest.period_of(900, 1_200, cut))
        self.assertIsNone(geritest.period_of(900, None, cut))
        self.assertEqual(geritest.period_of(1_000, 1_500, cut), "sinav")

    def test_horizon_analysis_counts_only_what_paper_could_trade(self):
        good = [fake_entry("medium", "yatay-olagan", i, 2.0, 3.0) for i in range(40)]
        # bölgeye hiç girilmedi: fiyat bölgenin dışında doğdu ve sonra uğramadı
        missed = [{**fake_entry("medium", "yatay-olagan", 100 + i, 9.0, 3.0), "entered": False, "price": 110.0} for i in range(40)]
        unproven = [{**fake_entry("medium", "yatay-olagan", 200 + i, 9.0, 3.0), "outcome_unproven": True} for i in range(40)]
        for e in missed:
            self.assertEqual(geritest.tradable_like_paper(e, self.journal), "girilemedi")
        for e in unproven:
            self.assertEqual(geritest.tradable_like_paper(e, self.journal), "dogrulanmadi")
        out = geritest.horizon_analysis(good + missed + unproven, [], 0.3, self.journal)
        self.assertEqual(out["vade"]["ogrenme"]["medium"]["brut"]["n"], 40)
        self.assertAlmostEqual(out["vade"]["ogrenme"]["medium"]["brut"]["ort"], 2.0)
        self.assertEqual(out["elenen"]["ogrenme"], {"girilemedi": 40, "dogrulanmadi": 40})

    def test_cost_is_round_trip_fee_and_slippage(self):
        self.assertAlmostEqual(geritest.round_trip_cost({"fee_rate": 0.001, "slippage": 0.0005}), 0.3)

    def test_regime_threshold_scales_with_daily_move_not_fixed_percent(self):
        flat = [day(100.0 * (1 + (0.01 if i % 2 else -0.01)), 100.0) for i in range(60)]
        self.assertTrue(geritest.market_regime(flat).startswith("yatay"))
        rising = [day(100 * 1.01 ** (i + 1), 100 * 1.01 ** i) for i in range(60)]
        self.assertTrue(geritest.market_regime(rising).startswith("yukselis"))
        self.assertEqual(geritest.market_regime(rising[:10]), "bilinmiyor")

    def test_net_is_gross_minus_cost(self):
        learn = [fake_entry("short", "yatay-olagan", i, 0.5, 1.0) for i in range(40)]
        out = geritest.horizon_analysis(learn, [], 0.3, self.journal)
        self.assertAlmostEqual(out["vade"]["ogrenme"]["short"]["net"]["ort"], 0.2, places=6)

    def test_selector_learns_only_from_learning_period_and_skips_losing_cells(self):
        # öğrenmede kısa vade net eksi, orta vade net artı
        learn = []
        for i in range(40):
            learn.append(fake_entry("short", "yatay-olagan", i, 0.1, 0.5))
            learn.append(fake_entry("medium", "yatay-olagan", i, 1.0, 2.0))
        # sınavda tersine dönse bile seçici öğrendiği vadeyi seçer (sınav verisi tabloya girmez)
        test = []
        for i in range(10):
            test.append(fake_entry("short", "yatay-olagan", 100 + i, 2.0, 0.5))
            test.append(fake_entry("medium", "yatay-olagan", 100 + i, -1.0, 2.0))
            test.append(fake_entry("medium", "dusus-sakin", 200 + i, 3.0, 2.0))  # öğrenilmemiş hâl: işlem yok
        out = geritest.horizon_analysis(learn, test, 0.3, self.journal)
        chosen = out["vade_secici"]["sinav"]["0.0"]
        self.assertEqual(chosen["secilen_vade"], {"medium": 10, "short": 0})
        self.assertEqual(chosen["islem_yok_an"], 10)
        self.assertLess(out["secici_tablo"]["yatay-olagan|short"], 0)  # eksi hücre tabloda görünür ama seçilmez

    def test_cost_gate_drops_targets_closer_than_the_cost(self):
        learn = [fake_entry("short", "yatay-olagan", i, 0.2, 0.4) for i in range(40)]
        out = geritest.horizon_analysis(learn, [], 0.3, self.journal)
        self.assertEqual(out["vade"]["ogrenme"]["short"]["kapi"]["1.0"]["n"], 40)  # 0,4 ≥ 0,3
        self.assertEqual(out["vade"]["ogrenme"]["short"]["kapi"]["2.0"]["n"], 0)   # 0,4 < 0,6
