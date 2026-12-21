"""Sembol listesi indirilirken bağlantının kopmaması.

Uygulamada görülen hata buydu: Binance'in `exchangeInfo` yanıtı
8 MB'ı aştı, native köprü yanıtı sessizce kesti ve arayüz
"Unterminated string in JSON" hatası gösterdi. Yani sorun ağda
değil, yarım veriyi veri sanmaktaydı.

İki önlem alındı ve burada sınanır:

1. İstek küçültülür — okumadığımız izin kümeleri indirilmez.
2. Küçültme bir bağımlılık değildir: parametreler borsa
   tarafında değişirse sade istekle yeniden denenir.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from market import binance
from tests.synthetic import _fake_exchange_info


class ExchangeInfoRequestTest(unittest.TestCase):
    def setUp(self) -> None:
        self.calls: list[dict] = []
        self.original = binance.request_json

        self.addCleanup(
            lambda: setattr(binance, "request_json", self.original)
        )

    def install(self, handler) -> None:
        def spy(path, params=None, timeout=15):
            self.calls.append({"path": path, "params": params or {}})

            return handler(path, params or {})

        binance.request_json = spy

    def test_request_is_made_smaller(self) -> None:
        """İzin kümeleri indirilmez; yanıtın büyük kısmı odur."""

        self.install(lambda path, params: _fake_exchange_info())

        binance.fetch_exchange_info()

        self.assertEqual(len(self.calls), 1)

        params = self.calls[0]["params"]

        self.assertEqual(params.get("showPermissionSets"), "false")
        self.assertEqual(params.get("permissions"), "SPOT")

    def test_falls_back_when_parameters_are_rejected(self) -> None:
        """Parametreler 400 dönerse sade istekle yeniden denenir."""

        def handler(path, params):
            if params:
                raise ValueError("Bilinmeyen parametre")

            return _fake_exchange_info()

        self.install(handler)

        data = binance.fetch_exchange_info()

        self.assertTrue(data["symbols"])
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(self.calls[1]["params"], {})

    def test_falls_back_when_reply_has_no_symbols(self) -> None:
        """Boş yanıt da kabul edilmez; sade istek denenir."""

        def handler(path, params):
            return {} if params else _fake_exchange_info()

        self.install(handler)

        data = binance.fetch_exchange_info()

        self.assertTrue(data["symbols"])
        self.assertEqual(len(self.calls), 2)

    def test_error_is_raised_when_both_attempts_fail(self) -> None:
        """İkisi de düşerse hata yutulmaz; kural K1 devreye girer."""

        def handler(path, params):
            raise OSError("ağ yok")

        self.install(handler)

        with self.assertRaises(OSError):
            binance.fetch_exchange_info()


class RelayTruncationTest(unittest.TestCase):
    """Native köprü yarım yanıt döndürmemeli.

    Java tarafı burada çalıştırılamaz; kaynak üzerinden sessiz
    kesmenin geri gelmediği doğrulanır. Yarım JSON, veri
    olmamasından kötüdür: hata nedeni görünmez olur.
    """

    SOURCE = (
        Path(__file__).resolve().parents[1]
        / "android/src/com/signalbot/app/Relay.java"
    )

    def test_overflow_returns_an_error_not_a_partial_body(self) -> None:
        source = self.SOURCE.read_text(encoding="utf-8")

        self.assertIn("overflow = true", source)
        self.assertIn("Yanıt çok büyük", source)

        # Sınırın aşıldığı yerde yanıt döndürülmeden önce
        # açıkça hata üretilmeli.
        overflow = source.index("if (overflow)")
        buffer_return = source.index("buffer.toByteArray()")

        self.assertLess(overflow, buffer_return)


if __name__ == "__main__":
    unittest.main()
