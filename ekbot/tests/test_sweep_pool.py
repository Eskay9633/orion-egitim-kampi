"""Arka plan taramasının havuzu.

Bot yalnızca elle açılan coini analiz ediyordu; giriş bölgesi de
ancak tam analizden çıktığı için "şu an girilebilir" listesi hiç
açılmamış bir coini gösteremiyordu.

Havuz bir **öncelik sırasıdır**: botun tavsiyesi, favoriler ve
ilk 20 yükselen. Sınıra takılınca sondaki elenir.

Üst sınır istek hızını belirlemez — hız adım sıklığındadır, her
adımda tek coin analiz edilir. Sınır yalnızca tam turun ne kadar
süreceğini söyler.

Tazelik ölçüsü **saat değil mum kapanışıdır**. Analizin çıktısı
ancak yeni bir mum kapandığında değişir; sabit süreli bir sayaç
iki türlü de yanılır: erken sorarsa istek boşa gider, geç
sorarsa kapanmış mum beklemede kalır. Bu yüzden hızlanmanın
bedeli yok — adım sıklaşınca **keşif** hızlanır, aynı coin yine
mum başına bir kez istenir.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

RUNNER = Path(__file__).resolve().parent / "sweep_runner.js"

NODE = shutil.which("node") or shutil.which("nodejs")

# Bir tam analizin Binance isteği (ölçüldü).
REQUESTS_PER_ANALYSIS = 7

# Tüm havuz aynı anda tazelendiğinde (soğuk açılış ya da yeni mum
# kapanışı) dakikada bu kadar istekten fazlası yapılmaz.
MAX_BURST_PER_MINUTE = 48

# Yerleşik düzende, yani mum başına bir tur; ortalama hız budur.
MAX_SUSTAINED_PER_MINUTE = 24


def run(**payload) -> dict:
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


def gainers(*symbols) -> list[dict]:
    return [{"symbol": symbol} for symbol in symbols]


@unittest.skipUnless(NODE, "node bulunamadı")
class SweepPoolTest(unittest.TestCase):
    def test_priority_order_is_picks_then_favourites_then_gainers(self):
        result = run(
            picks={
                "momentum": {"symbol": "PICKUSDT"},
                "risky": {"symbol": "RISKUSDT"},
            },
            watchlist=["FAVUSDT"],
            gainers=gainers("G1USDT", "G2USDT"),
            limit=24,
        )

        self.assertEqual(
            result["pool"],
            ["PICKUSDT", "RISKUSDT", "FAVUSDT", "G1USDT", "G2USDT"],
        )

    def test_gainers_fill_the_pool_when_there_are_no_favourites(self):
        """Favori tutmayan kullanıcı da boş listeye bakmasın."""

        result = run(
            gainers=gainers("G1USDT", "G2USDT", "G3USDT"),
            limit=24,
        )

        self.assertEqual(
            result["pool"],
            ["G1USDT", "G2USDT", "G3USDT"],
        )

    def test_the_limit_drops_from_the_end(self):
        result = run(
            picks={"momentum": {"symbol": "PICKUSDT"}},
            watchlist=["FAVUSDT"],
            gainers=gainers("G1USDT", "G2USDT", "G3USDT"),
            limit=3,
        )

        self.assertEqual(
            result["pool"],
            ["PICKUSDT", "FAVUSDT", "G1USDT"],
        )

    def test_a_coin_is_never_swept_twice_in_one_round(self):
        """Favorideki coin yükselenlerde de olabilir."""

        result = run(
            picks={"momentum": {"symbol": "G1USDT"}},
            watchlist=["G2USDT"],
            gainers=gainers("G1USDT", "G2USDT", "G3USDT"),
            limit=24,
        )

        self.assertEqual(
            result["pool"],
            ["G1USDT", "G2USDT", "G3USDT"],
        )

    def test_an_empty_pool_is_empty_not_broken(self):
        self.assertEqual(run(limit=24)["pool"], [])

    def test_the_burst_rate_stays_within_budget(self):
        """Havuz büyüklüğü istek hızını değiştirmemeli.

        Hız adım sıklığındadır: her adımda tek coin. Havuzu
        büyütmek yalnızca tam turu uzatır — bu kural bozulursa
        arka plan taraması sessizce pahalılaşır.
        """

        result = run(limit=24)

        rate = REQUESTS_PER_ANALYSIS * 60 / result["step"]

        self.assertLessEqual(
            rate,
            MAX_BURST_PER_MINUTE,
            f"tarama en yoğun anında dakikada {rate:.0f} istek yapıyor",
        )

    def test_the_sustained_rate_stays_within_budget(self):
        """Yerleşik düzende hız mumun sıklığına bağlıdır.

        Her coin mum başına bir kez istenir; ortalama hız
        havuz / mum süresidir. Adımı sıklaştırmak bu sayıyı
        değiştirmez — bedelsiz hızlanmanın gerekçesi budur.
        """

        result = run(limit=24)

        rate = (
            result["limit"]
            * REQUESTS_PER_ANALYSIS
            / result["intervalMinutes"]
        )

        self.assertLessEqual(
            rate,
            MAX_SUSTAINED_PER_MINUTE,
            f"tarama sürekli olarak dakikada {rate:.0f} istek yapıyor",
        )

    def test_a_full_round_finishes_within_one_candle(self):
        """Tur mumdan uzun sürerse tarama kapanışa yetişemez.

        Her mum kapanışında havuzun tamamı tazelenmeye hak
        kazanır; tur o mum bitmeden kapanmazsa sıranın sonundaki
        coinler kalıcı olarak bir mum geriden gelir.
        """

        result = run(limit=24)

        minutes = result["limit"] * result["step"] / 60

        self.assertLessEqual(
            minutes,
            result["intervalMinutes"],
            f"tam tur {minutes:.0f} dakika, mum "
            f"{result['intervalMinutes']} dakika",
        )


MINUTE = 60_000
CANDLE = 15 * MINUTE


@unittest.skipUnless(NODE, "node bulunamadı")
class SweepFreshnessTest(unittest.TestCase):
    """Aynı coin ne zaman yeniden analiz edilir?"""

    def due(self, *cases) -> list[bool]:
        return run(limit=24, due=list(cases))["due"]

    def test_an_unseen_coin_is_analysed_at_once(self):
        """Havuza yeni giren coin sırasını beklemez."""

        self.assertEqual(
            self.due({"last": 0, "lastClose": 0, "at": 10 * CANDLE}),
            [True],
        )

    def test_the_same_candle_is_never_analysed_twice(self):
        """Mum kapanmadan çıktı değişmez; istek boşa gider."""

        closed = 9 * CANDLE
        at = 10 * CANDLE

        self.assertEqual(
            self.due({
                "last": at - 5 * MINUTE,
                "lastClose": closed,
                "at": at,
                "closed": closed,
            }),
            [False],
        )

    def test_a_new_close_reopens_the_coin(self):
        self.assertEqual(
            self.due({
                "last": 10 * CANDLE,
                "lastClose": 9 * CANDLE,
                "at": 11 * CANDLE + MINUTE,
                "closed": 10 * CANDLE,
            }),
            [True],
        )

    def test_the_floor_holds_even_after_a_close(self):
        """Dakikalık dilimde mum sık kapanır; taban durur."""

        result = run(limit=24, due=[{
            "last": 11 * CANDLE,
            "lastClose": 9 * CANDLE,
            "at": 11 * CANDLE + 5_000,
            "closed": 10 * CANDLE,
        }])

        self.assertLess(5_000, result["floor"] * 1000)
        self.assertEqual(result["due"], [False])

    def test_the_closed_candle_is_the_previous_one(self):
        """Oluşmakta olan mum analize girmez.

        `lastClosedOpen` şu anki mumun değil bir öncekinin
        açılışını verir; aksi hâlde her coin, kapanmamış bir mum
        yüzünden yeniden analiz edilir.
        """

        at = 10 * CANDLE + 5 * MINUTE

        # Kapanmış son mum 9. mumdur; onu okuyan tazedir.
        self.assertEqual(
            self.due({
                "last": at - 10 * MINUTE,
                "lastClose": 9 * CANDLE,
                "at": at,
            }),
            [False],
        )


if __name__ == "__main__":
    unittest.main()
