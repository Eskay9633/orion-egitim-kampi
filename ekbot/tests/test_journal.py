"""Sinyal defteri: kayıt, sonuç ölçümü ve kalibrasyon.

Botun isabeti tahminle değil sayımla ölçülür. Bu testler ölçümün
kurallarını sabitler: hedefe mi yoksa senaryo sınırına mı önce
değildiği, süre dolduğunda ne olduğu ve oranların nasıl toplandığı.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from signals import journal

RUNNER = Path(__file__).resolve().parent / "parity_runner.js"

NODE = shutil.which("node") or shutil.which("nodejs")

MINUTE = 60_000
CREATED = 1_700_000_000_000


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


def entry(direction: str = "up", **overrides) -> dict:
    base = {
        "id": "TESTUSDT:short:1",
        "symbol": "TESTUSDT",
        "base_asset": "TEST",
        "horizon": "short",
        "horizon_title": "Kısa vade",
        "interval": "15m",
        "direction": direction,
        "price": 100.0,
        "target": 104.0 if direction == "up" else 96.0,
        "invalidation": 97.0 if direction == "up" else 103.0,
        "probability": 70.0,
        "confidence": 75,
        "created_at": CREATED,
        "deadline": CREATED + 16 * 15 * MINUTE,
        "status": "open",
        # Kayıt güncel ölçüm kuralıyla kapanmış sayılır;
        # doğrulanmış kümeye girmesi için sürümü yazılı olmalı.
        "rule_version": journal.RULE_VERSION,
    }

    base.update(overrides)

    return base


def candle(offset_minutes: int, high: float, low: float) -> dict:
    open_time = CREATED + offset_minutes * MINUTE

    return {
        "open_time": open_time,
        "close_time": open_time + 15 * MINUTE - 1,
        "open": 100.0,
        "high": high,
        "low": low,
        "close": (high + low) / 2,
        "volume": 10.0,
    }


@unittest.skipUnless(NODE, "node bulunamadı")
class JournalResolveTest(unittest.TestCase):
    def resolve(self, entry_data, candles, now=None):
        return run({
            "mode": "journal",
            "operation": "resolve",
            "entry": entry_data,
            "candles": candles,
            "now": now or (CREATED + 60 * MINUTE),
        })

    def test_target_hit_is_recorded(self) -> None:
        result = self.resolve(
            entry(),
            [candle(15, 102, 99), candle(30, 105, 101)],
        )

        self.assertEqual(result["status"], "hit")
        self.assertAlmostEqual(result["price"], 104.0)

    def test_invalidation_first_is_a_miss(self) -> None:
        result = self.resolve(
            entry(),
            [candle(15, 101, 96.5), candle(30, 106, 100)],
        )

        self.assertEqual(result["status"], "miss")

    def test_same_candle_counts_as_miss(self) -> None:
        """İkisi de aynı mumda olduysa hangisi önce bilinemez."""

        result = self.resolve(entry(), [candle(15, 105, 96)])

        self.assertEqual(result["status"], "miss")

    def test_downward_signal_uses_mirrored_levels(self) -> None:
        result = self.resolve(
            entry("down"),
            [candle(15, 101, 95.5)],
        )

        self.assertEqual(result["status"], "hit")

    def test_expired_after_deadline(self) -> None:
        result = self.resolve(
            entry(),
            [candle(15, 101, 99)],
            now=CREATED + 20 * 15 * MINUTE,
        )

        self.assertEqual(result["status"], "expired")

    def test_still_open_before_deadline(self) -> None:
        result = self.resolve(
            entry(),
            [candle(15, 101, 99)],
            now=CREATED + 30 * MINUTE,
        )

        self.assertEqual(result["status"], "open")

    def test_candles_before_signal_are_ignored(self) -> None:
        early = candle(-60, 110, 90)

        result = self.resolve(entry(), [early, candle(15, 101, 99)])

        self.assertEqual(result["status"], "open")


@unittest.skipUnless(NODE, "node bulunamadı")
class JournalEvidenceTest(unittest.TestCase):
    """Kayıt kendi başına doğrulanabilir olmalı.

    "Tuttu" demek yetmez: hangi fiyattan girilseydi tutacağı
    yazmıyorsa sonuç dışarıdan sağlanamaz. Kayıt giriş bölgesini
    de taşır; kullanıcı borsanın grafiğinde aynı iki fiyata bakıp
    karneyi kendi doğrulayabilir.
    """

    def detail(self) -> dict:
        return {
            "symbol": "TESTUSDT",
            "base_asset": "TEST",
            "rules": {
                "verdict": {"action": "AL"},
                "score": 70,
            },
            "forecast": {
                "horizons": {
                    "short": {
                        "title": "Kısa vade",
                        "interval": "15m",
                        "primary_direction": "up",
                        "price": 100.0,
                        "confidence": 75,
                        "horizon_candles": 16,
                        "primary_targets": [
                            {
                                "price": 104.0,
                                "zone_low": 103.0,
                                "zone_high": 105.0,
                                "probability": 70.0,
                            }
                        ],
                        "invalidation": {"price": 97.0},
                        "entry_zone": {
                            "low": 99.2,
                            "high": 99.8,
                        },
                    }
                }
            },
        }

    def test_entry_zone_is_recorded(self) -> None:
        entries = journal.build_entries(self.detail(), CREATED)

        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["entry_low"], 99.2)
        self.assertEqual(entries[0]["entry_high"], 99.8)

    def test_missing_zone_does_not_break_the_record(self) -> None:
        """Giriş bölgesi üretilemeyen tahmin de deftere girmeli."""

        detail = self.detail()

        del detail["forecast"]["horizons"]["short"]["entry_zone"]

        entries = journal.build_entries(detail, CREATED)

        self.assertEqual(entries[0]["entry_low"], 0)

    def test_exit_price_is_the_level_that_triggered(self) -> None:
        """Çıkış fiyatı, kaydı kapatan seviyenin kendisidir.

        Mumun en uç noktası değil: seviye, kullanıcının grafikte
        arayıp bulabileceği tek sayıdır.
        """

        opened = entry()

        hit = journal.resolve(opened, [candle(15, 105.0, 99.0)], CREATED)

        self.assertEqual(hit["status"], journal.HIT)
        self.assertEqual(hit["price"], opened["target"])

        miss = journal.resolve(opened, [candle(15, 101.0, 96.0)], CREATED)

        self.assertEqual(miss["status"], journal.MISS)
        self.assertEqual(miss["price"], opened["invalidation"])

    def test_matches_javascript(self) -> None:
        produced = journal.build_entries(self.detail(), CREATED)

        js = run({
            "mode": "journal",
            "operation": "record",
            "detail": self.detail(),
            "now": CREATED,
        })

        self.assertEqual(
            [
                (item["entry_low"], item["entry_high"])
                for item in produced
            ],
            [
                (item["entry_low"], item["entry_high"])
                for item in js["entries"]
            ],
        )


class SignalGroupingTest(unittest.TestCase):
    """Aynı coinin üç vadesi tek tahmin sayılır.

    Bir coini analiz etmek üç kayıt üretir; üçü de aynı mumları,
    aynı yönü ve aynı hareketi okur. Üçünü ayrı saymak bir doğru
    tahmini üç isabet gibi gösterir — karne olduğundan iyi
    görünür.
    """

    def batch(self, symbol: str, created: int, statuses: list[str]):
        return [
            entry(
                id=f"{symbol}:{key}:{created}",
                symbol=symbol,
                base_asset=symbol.replace("USDT", ""),
                horizon=key,
                created_at=created,
                status=status,
            )
            for key, status in zip(
                ("short", "medium", "long"), statuses
            )
        ]

    def test_three_horizons_count_as_one_prediction(self) -> None:
        entries = self.batch("AAAUSDT", CREATED, ["hit", "hit", "hit"])

        summary = journal.stats(entries)

        # Kayıt sayımı olduğu gibi kalır…
        self.assertEqual(summary["closed"], 3)
        self.assertEqual(summary["hits"], 3)

        # …ama karnenin başlığı tahmin başınadır.
        self.assertEqual(summary["signals"]["closed"], 1)
        self.assertEqual(summary["signals"]["hits"], 1)
        self.assertEqual(summary["signals"]["hit_rate"], 100.0)

    def test_two_coins_are_two_predictions(self) -> None:
        entries = (
            self.batch("AAAUSDT", CREATED, ["hit", "hit", "hit"])
            + self.batch("BBBUSDT", CREATED, ["miss", "miss", "miss"])
        )

        summary = journal.stats(entries)

        self.assertEqual(summary["signals"]["closed"], 2)
        self.assertEqual(summary["signals"]["hit_rate"], 50.0)

    def test_majority_decides_and_ties_lose(self) -> None:
        """Berabere kalırsa tutmadı sayılır."""

        çoğunluk = self.batch(
            "AAAUSDT", CREATED, ["hit", "hit", "miss"]
        )

        self.assertEqual(
            journal.stats(çoğunluk)["signals"]["hits"], 1
        )

        berabere = [
            entry(
                id="BBBUSDT:short:1",
                symbol="BBBUSDT",
                horizon="short",
                created_at=CREATED,
                status="hit",
            ),
            entry(
                id="BBBUSDT:medium:1",
                symbol="BBBUSDT",
                horizon="medium",
                created_at=CREATED,
                status="miss",
            ),
        ]

        summary = journal.stats(berabere)

        self.assertEqual(summary["signals"]["closed"], 1)
        self.assertEqual(summary["signals"]["hits"], 0)

    def test_group_waits_for_every_record(self) -> None:
        """Bir vadesi açıksa tahmin henüz sonuçlanmamıştır."""

        entries = self.batch("AAAUSDT", CREATED, ["hit", "hit", "open"])

        summary = journal.stats(entries)

        self.assertEqual(summary["signals"]["closed"], 0)
        self.assertEqual(summary["signals"]["open"], 1)

    def test_same_coin_different_moments_are_separate(self) -> None:
        """Farklı zamanlarda üretilen tahminler ayrı sayılır."""

        entries = (
            self.batch("AAAUSDT", CREATED, ["hit", "hit", "hit"])
            + self.batch(
                "AAAUSDT",
                CREATED + 60 * MINUTE,
                ["miss", "miss", "miss"],
            )
        )

        self.assertEqual(
            journal.stats(entries)["signals"]["closed"], 2
        )

    def test_matches_javascript(self) -> None:
        entries = (
            self.batch("AAAUSDT", CREATED, ["hit", "hit", "miss"])
            + self.batch("BBBUSDT", CREATED, ["miss", "expired", "hit"])
            + self.batch("CCCUSDT", CREATED, ["hit", "open", "hit"])
        )

        produced = journal.stats(entries)["signals"]

        js = run({
            "mode": "journal",
            "operation": "stats",
            "entries": entries,
        })["signals"]

        for key in (
            "total",
            "open",
            "closed",
            "hits",
            "misses",
            "expired",
            "hit_rate",
        ):
            self.assertEqual(produced[key], js[key], key)


class EntryTouchTest(unittest.TestCase):
    """Fiyat giriş bölgesine hiç uğramadıysa o işleme girilemezdi.

    Tahmin doğru olabilir ama alınamayan bir sinyal karnede
    başarı sayılmamalı; ikisi ayrı ölçülür.
    """

    def zoned(self, **overrides) -> dict:
        return entry(entry_low=99.0, entry_high=99.5, **overrides)

    def test_price_dips_into_the_zone_then_hits(self) -> None:
        result = journal.resolve(
            self.zoned(),
            [candle(15, 100.5, 99.2), candle(30, 105.0, 101.0)],
            CREATED + 60 * MINUTE,
        )

        self.assertEqual(result["status"], journal.HIT)
        self.assertTrue(result["entered"])

    def test_price_never_visits_the_zone(self) -> None:
        result = journal.resolve(
            self.zoned(),
            [candle(15, 102.0, 100.2), candle(30, 105.0, 103.0)],
            CREATED + 60 * MINUTE,
        )

        self.assertEqual(result["status"], journal.HIT)
        self.assertFalse(result["entered"])

    def test_same_candle_touch_and_target_is_not_entered(self) -> None:
        """Aynı mumda ikisi de olduysa sıra bilinemez.

        Defterin her yerinde olduğu gibi belirsizlikte temkinli
        taraf kazanır: girilemedi sayılır.
        """

        result = journal.resolve(
            self.zoned(),
            [candle(15, 105.0, 99.2)],
            CREATED + 60 * MINUTE,
        )

        self.assertEqual(result["status"], journal.HIT)
        self.assertFalse(result["entered"])

    def test_record_without_a_zone_is_never_entered(self) -> None:
        result = journal.resolve(
            entry(),
            [candle(15, 105.0, 99.2)],
            CREATED + 60 * MINUTE,
        )

        self.assertFalse(result["entered"])

    def test_entered_rate_is_measured_separately(self) -> None:
        entries = [
            entry(
                id="AAAUSDT:short:1",
                symbol="AAAUSDT",
                horizon="short",
                created_at=CREATED,
                status="hit",
                entered=True,
            ),
            entry(
                id="BBBUSDT:short:1",
                symbol="BBBUSDT",
                horizon="short",
                created_at=CREATED,
                status="hit",
                entered=False,
            ),
        ]

        signals = journal.stats(entries)["signals"]

        # İki tahmin de tuttu ama yalnızca biri alınabilirdi.
        self.assertEqual(signals["hit_rate"], 100.0)
        self.assertEqual(signals["entered"], 1)
        self.assertEqual(signals["entered_hits"], 1)

    def test_matches_javascript(self) -> None:
        candles = [candle(15, 100.5, 99.2), candle(30, 105.0, 101.0)]

        produced = journal.resolve(
            self.zoned(), candles, CREATED + 60 * MINUTE
        )

        js = run({
            "mode": "journal",
            "operation": "resolve",
            "entry": self.zoned(),
            "candles": candles,
            "now": CREATED + 60 * MINUTE,
        })

        self.assertEqual(produced["entered"], js["entered"])
        self.assertEqual(produced["status"], js["status"])


class OpenSignalsTest(unittest.TestCase):
    """Listede gösterilecek açık tahminler.

    `open_levels` bildirim içindir ve her kaydı ayrı verir; liste
    ise coin başına tek satır ister. Bir coinde üç vade birden
    açık olabileceği için en kısa vadeli seçilir: en yakın, en
    somut olan odur.
    """

    def open_entry(self, symbol: str, horizon: str, **overrides):
        return entry(
            id=f"{symbol}:{horizon}:{overrides.get('created_at', CREATED)}",
            symbol=symbol,
            base_asset=symbol.replace("USDT", ""),
            horizon=horizon,
            status="open",
            entry_low=99.0,
            entry_high=99.5,
            **overrides,
        )

    def test_shortest_horizon_wins(self) -> None:
        entries = [
            self.open_entry("AAAUSDT", "long", target=120.0),
            self.open_entry("AAAUSDT", "short", target=104.0),
            self.open_entry("AAAUSDT", "medium", target=110.0),
        ]

        signals = journal.open_signals(entries)

        self.assertEqual(list(signals), ["AAAUSDT"])
        self.assertEqual(signals["AAAUSDT"]["horizon"], "short")
        self.assertEqual(signals["AAAUSDT"]["target"], 104.0)

    def test_newest_wins_within_the_same_horizon(self) -> None:
        entries = [
            self.open_entry("AAAUSDT", "short", target=104.0),
            self.open_entry(
                "AAAUSDT",
                "short",
                target=106.0,
                created_at=CREATED + 60 * MINUTE,
            ),
        ]

        signals = journal.open_signals(entries)

        self.assertEqual(signals["AAAUSDT"]["target"], 106.0)

    def test_closed_records_are_not_listed(self) -> None:
        entries = [
            self.open_entry("AAAUSDT", "short"),
            entry(
                id="BBBUSDT:short:1",
                symbol="BBBUSDT",
                horizon="short",
                status="hit",
            ),
        ]

        self.assertEqual(
            list(journal.open_signals(entries)),
            ["AAAUSDT"],
        )

    def test_entry_zone_travels_with_the_signal(self) -> None:
        """Hızlı bakış kartı giriş bölgesini gösterebilmeli."""

        signals = journal.open_signals(
            [self.open_entry("AAAUSDT", "short")]
        )

        self.assertEqual(signals["AAAUSDT"]["entry_low"], 99.0)
        self.assertEqual(signals["AAAUSDT"]["entry_high"], 99.5)
        self.assertEqual(signals["AAAUSDT"]["invalidation"], 97.0)

    def test_matches_javascript(self) -> None:
        entries = [
            self.open_entry("AAAUSDT", "long", target=120.0),
            self.open_entry("AAAUSDT", "short", target=104.0),
            self.open_entry("BBBUSDT", "medium", target=110.0),
            entry(
                id="CCCUSDT:short:1",
                symbol="CCCUSDT",
                horizon="short",
                status="miss",
            ),
        ]

        produced = journal.open_signals(entries)

        js = run({
            "mode": "journal",
            "operation": "open_signals",
            "entries": entries,
        })

        self.assertEqual(sorted(produced), sorted(js))

        for symbol in produced:
            self.assertEqual(produced[symbol], js[symbol], symbol)


class AlertTextTest(unittest.TestCase):
    """Uyarı metnindeki fiyat okunabilir olmalı.

    Uygulamada görülen: "Uzun vade sinyalinin hedefi **0**
    görüldü; fiyat **0**." Sebep, metinlerin `fixed(value)` ile
    yazılmasıydı; o fonksiyonun varsayılan basamak sayısı sıfır.
    0,0243 "0", 1,03 "1" oluyordu — bildirim hiçbir şey
    söylemiyordu.

    Python tarafı `:.6g` kullanıyordu; doğru basamağı veriyor ama
    küçük sayılarda bilimsel gösterime düşüyordu ("1.12e-05"),
    bildirimde o da okunmaz. İki motor artık aynı okunur metni
    üretir.
    """

    PRICES = [
        0.0242903,
        1.034,
        0.0000112,
        143.5567,
        62893.4,
        0.5,
        0,
    ]

    def test_small_prices_keep_their_digits(self) -> None:
        self.assertEqual(journal.signal_price(0.0242903), "0.0242903")
        self.assertEqual(journal.signal_price(0.0000112), "0.0000112")

    def test_no_scientific_notation(self) -> None:
        for value in self.PRICES:
            self.assertNotIn("e", journal.signal_price(value).lower())

    def test_large_prices_lose_pointless_decimals(self) -> None:
        self.assertEqual(journal.signal_price(62893.4), "62893.4")
        self.assertEqual(journal.signal_price(143.5567), "143.557")

    def test_alert_message_carries_the_real_price(self) -> None:
        """Metin "0" değil, gerçek fiyatı taşımalı."""

        level = {
            "id": "HUMAUSDT:long:1",
            "symbol": "HUMAUSDT",
            "base_asset": "HUMA",
            "horizon": "long",
            "horizon_title": "Uzun vade",
            "direction": "up",
            "target": 0.0242903,
            "invalidation": 0.0198,
            "deadline": CREATED + 10 * 24 * 60 * MINUTE,
        }

        alerts = journal.level_alerts(
            [level],
            {"HUMAUSDT": 0.0243500},
            CREATED,
        )

        self.assertEqual(len(alerts), 1)

        message = alerts[0]["message"]

        self.assertIn("0.0242903", message)
        self.assertIn("0.02435", message)
        self.assertNotIn("hedefi 0 ", message)

    def test_matches_javascript(self) -> None:
        level = {
            "id": "HUMAUSDT:long:1",
            "symbol": "HUMAUSDT",
            "base_asset": "HUMA",
            "horizon": "long",
            "horizon_title": "Uzun vade",
            "direction": "up",
            "target": 0.0242903,
            "invalidation": 0.0198,
            "deadline": CREATED + 10 * 24 * 60 * MINUTE,
        }

        for price, label in (
            (0.02435, "hedef"),
            (0.0197, "geçersizleme"),
        ):
            produced = journal.level_alerts(
                [level], {"HUMAUSDT": price}, CREATED
            )

            js = run({
                "mode": "journal",
                "operation": "level_alerts",
                "levels": [level],
                "prices": {"HUMAUSDT": price},
                "now": CREATED,
            })["alerts"]

            self.assertEqual(len(produced), len(js), label)

            for mine, theirs in zip(produced, js):
                self.assertEqual(mine["message"], theirs["message"], label)


class SignalVersusReadingTest(unittest.TestCase):
    """Karne, botun sinyalini mi yoksa her okumayı mı ölçüyor?

    Defter, kullanıcı bir coini her açtığında üç kayıt yazar —
    kurallar "BEKLE" ya da "UZAK DUR" dese bile. O kayıtları
    sinyalmiş gibi saymak "botun isabeti"ni değil, "her ekrana
    bakışta ne olurdu"yu ölçer.

    Kayıt atılmaz: veri değerlidir ve çok değişkenli bir piyasada
    veri birikmesini beklemek en pahalı hatadır. Yalnızca ayrılır.
    """

    def entry_with(self, symbol: str, action: str, status: str):
        return entry(
            id=f"{symbol}:short:1",
            symbol=symbol,
            base_asset=symbol.replace("USDT", ""),
            horizon="short",
            created_at=CREATED,
            status=status,
            rule_action=action,
        )

    def test_only_rule_approved_records_are_signals(self) -> None:
        self.assertTrue(
            journal.is_signal({"rule_action": "ALIM İZLENEBİLİR"})
        )
        self.assertTrue(
            journal.is_signal({"rule_action": "SATIŞ BASKISI"})
        )
        self.assertFalse(journal.is_signal({"rule_action": "BEKLE"}))
        self.assertFalse(journal.is_signal({"rule_action": "UZAK DUR"}))
        self.assertFalse(journal.is_signal({}))

    def test_readings_are_counted_but_kept_separate(self) -> None:
        entries = [
            self.entry_with("AAAUSDT", "ALIM İZLENEBİLİR", "hit"),
            self.entry_with("BBBUSDT", "BEKLE", "hit"),
            self.entry_with("CCCUSDT", "BEKLE", "hit"),
            self.entry_with("DDDUSDT", "SATIŞ BASKISI", "miss"),
        ]

        signals = journal.stats(entries)["signals"]

        # Hiçbir kayıt atılmadı.
        self.assertEqual(signals["closed"], 4)
        self.assertEqual(signals["hit_rate"], 75.0)

        # Ama botun gerçekten sinyal verdiği iki tahmin ayrı.
        self.assertEqual(signals["flagged"], 2)
        self.assertEqual(signals["flagged_hits"], 1)
        self.assertEqual(signals["flagged_rate"], 50.0)

    def test_matches_javascript(self) -> None:
        entries = [
            self.entry_with("AAAUSDT", "ALIM İZLENEBİLİR", "hit"),
            self.entry_with("BBBUSDT", "BEKLE", "hit"),
            self.entry_with("CCCUSDT", "UZAK DUR", "miss"),
            self.entry_with("DDDUSDT", "SATIŞ BASKISI", "miss"),
        ]

        produced = journal.stats(entries)["signals"]

        js = run({
            "mode": "journal",
            "operation": "stats",
            "entries": entries,
        })["signals"]

        for key in ("flagged", "flagged_hits", "flagged_rate"):
            self.assertEqual(produced[key], js[key], key)


class UncertaintyTest(unittest.TestCase):
    """Oran beklenmez, belirsizliği yazılır.

    Önce "on tahmin birikene kadar oranı gizle" denenmişti;
    yanlıştı. Çok değişkenli bir piyasada veri birikmesini
    beklemek en pahalı hatadır — karar o arada verilir. Doğrusu
    saklamak değil, aralığı da göstermek.
    """

    def test_single_record_is_shown_but_wide(self) -> None:
        low, high = journal.wilson_interval(1, 1)

        self.assertLess(low, 40)
        self.assertEqual(high, 100.0)

    def test_interval_narrows_as_records_pile_up(self) -> None:
        genis = journal.wilson_interval(3, 4)
        dar = journal.wilson_interval(150, 200)

        self.assertGreater(genis[1] - genis[0], dar[1] - dar[0])

    def test_interval_never_leaves_zero_hundred(self) -> None:
        for hits, total in ((0, 1), (0, 5), (5, 5), (200, 200)):
            low, high = journal.wilson_interval(hits, total)

            self.assertGreaterEqual(low, 0.0)
            self.assertLessEqual(high, 100.0)
            self.assertLessEqual(low, high)

    def test_empty_journal_is_safe(self) -> None:
        self.assertEqual(journal.wilson_interval(0, 0), (0.0, 100.0))

    def test_stats_carry_the_interval(self) -> None:
        entries = [
            entry(
                id="AAAUSDT:short:1",
                symbol="AAAUSDT",
                horizon="short",
                created_at=CREATED,
                status="hit",
                rule_action="ALIM İZLENEBİLİR",
            )
        ]

        signals = journal.stats(entries)["signals"]

        self.assertEqual(signals["hit_rate"], 100.0)
        self.assertLess(signals["hit_low"], 40)
        self.assertEqual(signals["hit_high"], 100.0)

    def test_matches_javascript(self) -> None:
        entries = [
            entry(
                id=f"C{index}USDT:short:1",
                symbol=f"C{index}USDT",
                horizon="short",
                created_at=CREATED,
                status="hit" if index % 3 else "miss",
                rule_action="ALIM İZLENEBİLİR",
            )
            for index in range(7)
        ]

        produced = journal.stats(entries)["signals"]

        js = run({
            "mode": "journal",
            "operation": "stats",
            "entries": entries,
        })["signals"]

        self.assertAlmostEqual(produced["hit_low"], js["hit_low"], places=1)
        self.assertAlmostEqual(produced["hit_high"], js["hit_high"], places=1)


class JournalStatsTest(unittest.TestCase):
    def test_probability_buckets(self) -> None:
        result = run({
            "mode": "journal",
            "operation": "bucket",
            "values": [95, 82, 70, 55, 40, 10],
        })

        self.assertEqual(
            result["buckets"],
            ["80-95", "80-95", "65-80", "50-65", "35-50", "0-35"],
        )

    def test_stats_counts_and_calibration(self) -> None:
        entries = [
            entry(status="hit", probability=80),
            entry(status="hit", probability=85),
            entry(status="miss", probability=82),
            entry(status="expired", probability=60, horizon="medium"),
            entry(status="open", probability=70),
        ]

        stats = run({
            "mode": "journal",
            "operation": "stats",
            "entries": entries,
        })

        self.assertEqual(stats["total"], 5)
        self.assertEqual(stats["closed"], 4)
        self.assertEqual(stats["open"], 1)
        self.assertEqual(stats["hits"], 2)
        self.assertEqual(stats["misses"], 1)
        self.assertEqual(stats["expired"], 1)
        self.assertAlmostEqual(stats["hit_rate"], 50.0)

        bucket = stats["buckets"]["80-95"]

        self.assertEqual(bucket["closed"], 3)
        self.assertAlmostEqual(bucket["realized"], 200 / 3, places=4)
        self.assertGreater(bucket["predicted"], 80)

    def test_empty_journal_is_safe(self) -> None:
        stats = run({
            "mode": "journal",
            "operation": "stats",
            "entries": [],
        })

        self.assertEqual(stats["total"], 0)
        self.assertIsNone(stats["hit_rate"])

    def test_record_is_written_once_per_open_signal(self) -> None:
        detail = {
            "symbol": "TESTUSDT",
            "base_asset": "TEST",
            "rules": {"verdict": {"action": "BEKLE"}, "score": 55},
            "forecast": {
                "horizons": {
                    "short": {
                        "title": "Kısa vade",
                        "interval": "15m",
                        "horizon_candles": 16,
                        "price": 100.0,
                        "confidence": 70,
                        "primary_direction": "up",
                        "primary_targets": [
                            {
                                "price": 104.0,
                                "zone_low": 103.5,
                                "zone_high": 104.5,
                                "probability": 66.0,
                            }
                        ],
                        "invalidation": {"price": 97.0},
                    },
                    "medium": {"error": "veri yok"},
                    "long": {
                        "title": "Uzun vade",
                        "interval": "1d",
                        "horizon_candles": 10,
                        "price": 100.0,
                        "confidence": 60,
                        "primary_direction": "down",
                        "primary_targets": [],
                        "invalidation": {"price": 110.0},
                    },
                }
            },
        }

        result = run({
            "mode": "journal",
            "operation": "record",
            "detail": detail,
        })

        # Yalnızca hedefi olan vade yazılır, tekrar açılışta çoğalmaz.
        self.assertEqual(result["first"], 1)
        self.assertEqual(result["second"], 0)

        written = result["entries"][0]

        self.assertEqual(written["symbol"], "TESTUSDT")
        self.assertEqual(written["horizon"], "short")
        self.assertEqual(written["status"], "open")
        self.assertAlmostEqual(written["target"], 104.0)
        self.assertGreater(written["deadline"], written["created_at"])


if __name__ == "__main__":
    unittest.main()
