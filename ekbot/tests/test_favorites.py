"""Favori listesi.

Liste, ilk 20 yükselen / düşen / hacim listelerinin birleşimi
süzülerek kuruluyordu. O üç listeye girmeyen bir coini favoriye
eklemek sessizce etkisiz kalıyordu: aramadan bulunan sakin bir
coin yıldızlanıyor, yıldız görünüyor, ama liste boş kalıyordu.

Favori kullanıcının seçimidir; piyasanın sıralamasının artığı
değil. Süzgeç tüm künyeler üzerinde çalışır.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import SCAN_MIN_QUOTE_VOLUME
from signals import service
from signals.service import compose_market, favorite_tickers

RUNNER = Path(__file__).resolve().parent / "sweep_runner.js"

NODE = shutil.which("node") or shutil.which("nodejs")

TOP_LIMIT = 20


def ticker(symbol: str, change: float, volume: float = 5e7) -> dict:
    return {
        "symbol": symbol,
        "base_asset": symbol.replace("USDT", ""),
        "price": 1.0 + change / 100,
        "change_percent": change,
        "quote_volume": volume,
        "high": 1.1,
        "low": 0.9,
    }


def market(count: int = 60) -> list[dict]:
    """Karışık sıralı bir piyasa.

    Değişim yüzdesi sembol adıyla **aynı sırada değildir**: aksi
    hâlde "ada göre sırala" ile "değişime göre sırala" aynı
    sonucu verir ve sıralama kuralı sınanmamış olur.

    Ortadaki coinler hiçbir ilk 20 listesine girmez; hata tam
    olarak orada yaşıyordu.
    """

    return [
        ticker(
            f"C{index:03d}USDT",
            40.0 - ((index * 7) % count) * 1.5,
        )
        for index in range(count)
    ]


def quiet_symbol(tickers: list[dict]) -> str:
    """Ne ilk 20 yükselende ne ilk 20 düşende olan bir coin."""

    ordered = sorted(
        tickers,
        key=lambda item: item["change_percent"],
        reverse=True,
    )

    middle = ordered[TOP_LIMIT : len(ordered) - TOP_LIMIT]

    assert middle, "orta bölge boş: fikstür ilk 20'leri ayıramıyor"

    return middle[len(middle) // 2]["symbol"]


# Hacim eşiğinin altında kalan, "ince" bir piyasa.
THIN_VOLUME = SCAN_MIN_QUOTE_VOLUME / 10


class ThinFavoriteTest(unittest.TestCase):
    """Hacim eşiği listeler içindir, kullanıcının seçimi için değil.

    Bu, ilk düzeltmenin bir katman altında kalan aynı hatasıydı.
    Favori listesi ilk 20 listelerinden değil tüm künyelerden
    süzülür oldu — ama o "tüm künyeler" kümesi de piyasa
    listelerini kurmak için `SCAN_MIN_QUOTE_VOLUME` ile
    süzülüyordu. Sonuç aynı: ince piyasadaki bir coini yıldızlamak
    sessizce etkisiz kalıyordu.

    Doğrusu: coin listede **görünür**, "ince" diye işaretlenir ve
    sinyali kural K2 tarafından engellenir.
    """

    def market(self) -> list[dict]:
        return [
            ticker("KALINUSDT", 5.0, volume=SCAN_MIN_QUOTE_VOLUME * 8),
            ticker("INCEUSDT", 4.0, volume=THIN_VOLUME),
        ]

    def test_a_thin_favourite_reaches_the_list(self):
        self.assertEqual(
            [
                item["symbol"]
                for item in favorite_tickers(self.market(), ["INCEUSDT"])
            ],
            ["INCEUSDT"],
        )

    def test_the_market_lists_still_respect_the_threshold(self):
        """Eşik kalkmadı: liste tarafı olduğu gibi kaldı.

        Favoriyi kurtarmak için eşiği tümden kaldırmak, piyasa
        listelerini ölü coinlerle doldururdu.
        """

        thin = [
            item
            for item in self.market()
            if item["quote_volume"] < SCAN_MIN_QUOTE_VOLUME
        ]

        self.assertTrue(thin, "fikstür ince coin üretmedi")

        snapshot = compose_market([
            item
            for item in self.market()
            if item["quote_volume"] >= SCAN_MIN_QUOTE_VOLUME
        ])

        self.assertNotIn(
            "INCEUSDT",
            [item["symbol"] for item in snapshot["gainers"]],
        )

    def test_a_thin_favourite_is_marked_thin(self):
        """Görünsün ama kendini saklamasın."""

        from signals.service import enrich_ticker

        row = enrich_ticker(
            favorite_tickers(self.market(), ["INCEUSDT"])[0]
        )

        self.assertTrue(row["thin"])


class ServerSnapshotTest(unittest.TestCase):
    """Uçtan uca: sunucu paketi ince favoriyi taşıyor mu?

    `favorite_tickers` doğru çalışsa bile `build_market_snapshot`
    ona süzülmüş listeyi verirse hata geri gelir. Asıl hata tam
    olarak o kabloydu.
    """

    def setUp(self) -> None:
        self.everything = [
            ticker("KALINUSDT", 5.0, volume=SCAN_MIN_QUOTE_VOLUME * 8),
            ticker("INCEUSDT", 4.08, volume=THIN_VOLUME),
        ]

        self.original = service.get_all_tickers
        service.get_all_tickers = lambda: self.everything
        service._market_cache._data.clear()

    def tearDown(self) -> None:
        service.get_all_tickers = self.original
        service._market_cache._data.clear()

    def test_the_snapshot_carries_a_thin_favourite(self):
        snapshot = service.build_market_snapshot(
            watchlist=["INCEUSDT"],
        )

        self.assertEqual(
            [item["symbol"] for item in snapshot["favorites"]],
            ["INCEUSDT"],
        )

        self.assertTrue(snapshot["favorites"][0]["thin"])

    def test_the_market_lists_still_respect_the_threshold(self):
        snapshot = service.build_market_snapshot(
            watchlist=["INCEUSDT"],
        )

        self.assertNotIn(
            "INCEUSDT",
            [item["symbol"] for item in snapshot["gainers"]],
        )

    def test_the_unfiltered_set_never_leaves_the_server(self):
        """`all_tickers` yalnızca süzgeç içindir, yanıta girmez."""

        for include in (False, True):
            with self.subTest(include_tickers=include):
                snapshot = service.build_market_snapshot(
                    include_tickers=include,
                    watchlist=["INCEUSDT"],
                )

                self.assertNotIn("all_tickers", snapshot)


class FavoriteListTest(unittest.TestCase):
    def test_a_quiet_coin_reaches_the_list(self):
        """Asıl hata: sakin coin yıldızlanıyor ama görünmüyordu."""

        tickers = market()
        symbol = quiet_symbol(tickers)

        snapshot = compose_market(tickers)

        # Hatanın kaynağı: coin üç listenin hiçbirinde yok.
        for key in ("gainers", "losers", "volume_leaders"):
            self.assertNotIn(
                symbol,
                [item["symbol"] for item in snapshot[key]],
                f"fikstür bozuk: coin {key} içinde",
            )

        self.assertEqual(
            [
                item["symbol"]
                for item in favorite_tickers(tickers, [symbol])
            ],
            [symbol],
        )

    def test_the_order_is_by_change_not_by_the_users_taps(self):
        tickers = market()

        # Bu dörtlü ne ada göre artan ne azalan sırada değişime
        # göre dizilir; "ada göre sırala" bu testi geçemez.
        chosen = ["C001USDT", "C009USDT", "C017USDT", "C026USDT"]

        self.assertEqual(
            [
                item["symbol"]
                for item in favorite_tickers(tickers, chosen)
            ],
            ["C026USDT", "C009USDT", "C001USDT", "C017USDT"],
        )

    def test_lowercase_and_blank_entries_are_tolerated(self):
        tickers = market()

        self.assertEqual(
            [
                item["symbol"]
                for item in favorite_tickers(
                    tickers,
                    ["c002usdt", "", None],
                )
            ],
            ["C002USDT"],
        )

    def test_a_delisted_favourite_is_skipped_not_faked(self):
        """Borsadan kalkan coin listeye boş satır olarak girmez."""

        self.assertEqual(
            favorite_tickers(market(), ["YOKUSDT"]),
            [],
        )

    def test_no_favourites_is_an_empty_list(self):
        self.assertEqual(favorite_tickers(market(), []), [])

    @unittest.skipUnless(NODE, "node bulunamadı")
    def test_parity_with_javascript(self):
        tickers = market()

        for name, chosen in (
            ("sakin", [quiet_symbol(tickers)]),
            ("karisik", ["C001USDT", "C009USDT", "C017USDT", "C026USDT"]),
            ("kucuk_harf", ["c002usdt", "", None]),
            ("borsada_yok", ["YOKUSDT"]),
            ("bos", []),
        ):
            with self.subTest(name):
                result = subprocess.run(
                    [NODE, str(RUNNER)],
                    input=json.dumps({
                        "tickers": tickers,
                        "watchlist": chosen,
                        "limit": 24,
                    }),
                    capture_output=True,
                    text=True,
                    timeout=60,
                )

                if result.returncode != 0:
                    raise AssertionError(result.stderr[:1500])

                self.assertEqual(
                    json.loads(result.stdout)["favorites"],
                    [
                        item["symbol"]
                        for item in favorite_tickers(tickers, chosen)
                    ],
                )


if __name__ == "__main__":
    unittest.main()
