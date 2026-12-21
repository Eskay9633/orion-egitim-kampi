"""Bot tavsiyesi neden sürekli değişiyordu?

Sıralama her turda sıfırdan yapılıyordu. Ölçüldü: aday havuzunda
en iyi iki skor arasındaki fark çoğu zaman binde birkaçtır ve
fiyatın normal oynaması sıralamayı değiştirmeye yeter. Piyasa
ekranı altı saniyede bir yenilendiği için kullanıcı sürekli başka
bir coin görüyor ve hiçbirine güvenemiyordu.

Çözüm beklemek değil: mevcut aday **belirgin** bir farkla
geçilmedikçe yerinde kalır. Geçerliliğini yitirirse beklemeden
düşer — tutmanın anlamı yoktur.
"""

from __future__ import annotations

import json
import random
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from signals.picks import PICK_SWITCH_MARGIN, build_picks

RUNNER = Path(__file__).resolve().parent / "parity_runner.js"

NODE = shutil.which("node") or shutil.which("nodejs")

# Altı saniyede bir yenilenen ekranda yüz tur ~10 dakika eder.
ROUNDS = 100

# On dakikada bundan fazla değişmemeli.
MAX_SWITCHES = 1


def ticker(symbol, change, volume, position, trades=30_000) -> dict:
    return {
        "symbol": symbol,
        "base_asset": symbol.replace("USDT", ""),
        "price": 1.0,
        "change_percent": change,
        "quote_volume": volume,
        "range_position": position,
        "trade_count": trades,
    }


def market(seed: int) -> list[dict]:
    """Skorları birbirine yakın kümelenmiş gerçekçi bir piyasa."""

    generator = random.Random(seed)

    return [
        ticker(
            "C%03dUSDT" % index,
            generator.gauss(4.5, 2.2),
            10 ** generator.gauss(7.6, 0.4),
            generator.gauss(0.68, 0.15),
            int(10 ** generator.gauss(4.6, 0.5)),
        )
        for index in range(300)
    ]


def jitter(tickers: list[dict], generator) -> list[dict]:
    """Bir turluk normal fiyat oynaması."""

    moved = []

    for item in tickers:
        copy = dict(item)

        copy["change_percent"] = item["change_percent"] + generator.gauss(
            0, 0.06
        )
        copy["range_position"] = min(
            0.99,
            max(0.01, item["range_position"] + generator.gauss(0, 0.005)),
        )
        copy["quote_volume"] = item["quote_volume"] * (
            1 + generator.gauss(0, 0.003)
        )

        moved.append(copy)

    return moved


def rounds(seed: int) -> list[list[dict]]:
    generator = random.Random(seed + 500)
    base = market(seed)

    return [jitter(base, generator) for _ in range(ROUNDS)]


def switches(picks: list[tuple]) -> int:
    return sum(
        1
        for index in range(1, len(picks))
        if picks[index] != picks[index - 1]
    )


class StabilityTest(unittest.TestCase):
    def run_rounds(self, seed: int, remember: bool) -> list[tuple]:
        held = None
        seen = []

        for tickers in rounds(seed):
            result = build_picks(
                tickers,
                previous=held if remember else None,
            )

            if remember:
                held = result

            seen.append((
                (result["momentum"] or {}).get("symbol"),
                (result["risky"] or {}).get("symbol"),
            ))

        return seen

    def test_recommendation_stops_flickering(self):
        for seed in (11, 23, 42):
            with self.subTest(seed=seed):
                steady = switches(self.run_rounds(seed, True))

                self.assertLessEqual(
                    steady,
                    MAX_SWITCHES,
                    f"tavsiye {ROUNDS} turda {steady} kez değişti",
                )

    def test_the_old_behaviour_really_was_unstable(self):
        """Düzeltme gerçek bir sorunu çözmeli.

        Histerezissiz hâl en az bir tohumda titremiyorsa bu test
        hiçbir şey ölçmüyor demektir.
        """

        loose = sum(
            switches(self.run_rounds(seed, False))
            for seed in (11, 23, 42)
        )

        self.assertGreater(loose, 0, "eski davranış zaten kararlıydı")


class SwitchingStillWorksTest(unittest.TestCase):
    """Kararlılık, donmak değildir."""

    def held(self, symbol: str) -> dict:
        return {"momentum": {"symbol": symbol}}

    def test_a_clearly_better_candidate_wins(self):
        result = build_picks(
            [
                ticker("AAAUSDT", 2.0, 3e7, 0.90),
                ticker("BBBUSDT", 12.0, 9e7, 0.70),
            ],
            previous=self.held("AAAUSDT"),
        )

        self.assertEqual(result["momentum"]["symbol"], "BBBUSDT")

    def test_a_hair_better_candidate_does_not_win(self):
        result = build_picks(
            [
                ticker("AAAUSDT", 6.0, 5e7, 0.70),
                ticker("BBBUSDT", 6.1, 5e7, 0.70),
            ],
            previous=self.held("AAAUSDT"),
        )

        self.assertEqual(result["momentum"]["symbol"], "AAAUSDT")

    def test_a_candidate_that_lost_its_threshold_drops_at_once(self):
        """Geçerliliğini yitiren öneri bekletilmez."""

        result = build_picks(
            [
                ticker("AAAUSDT", 0.2, 5e7, 0.70),
                ticker("BBBUSDT", 5.0, 5e7, 0.70),
            ],
            previous=self.held("AAAUSDT"),
        )

        self.assertEqual(result["momentum"]["symbol"], "BBBUSDT")

    def test_a_candidate_that_vanished_drops_at_once(self):
        """Yerine geçen, listenin ilki değil **en iyisi** olmalı.

        Aday sırası rastgeledir; düşen adayın yerine listedeki
        ilk coini koymak sessizce yanlış öneri üretir.
        """

        result = build_picks(
            [
                ticker("ZAYIFUSDT", 1.2, 2.1e7, 0.90),
                ticker("GUCLUUSDT", 11.0, 9e7, 0.70),
                ticker("ORTAUSDT", 4.0, 4e7, 0.80),
            ],
            previous=self.held("AAAUSDT"),
        )

        self.assertEqual(result["momentum"]["symbol"], "GUCLUUSDT")

    def test_a_vanished_holder_does_not_pass_its_seat_along(self):
        """Düşen adayın koltuğu listedeki ilk coine devredilemez.

        Devredilirse histerezis o coini korumaya başlar: en iyi
        aday onu %8 farkla geçemediği sürece yanlış öneri
        ekranda kalır. Buradaki iki aday arasındaki fark %1,6 —
        marjın altında, yani hata gizlenir.
        """

        result = build_picks(
            [
                ticker("YAKINUSDT", 7.4, 6.0e7, 0.70),
                ticker("ENIYIUSDT", 7.8, 6.4e7, 0.70),
            ],
            previous=self.held("YOKUSDT"),
        )

        self.assertEqual(result["momentum"]["symbol"], "ENIYIUSDT")

    def test_a_lost_threshold_falls_back_to_the_best_not_the_first(self):
        result = build_picks(
            [
                ticker("AAAUSDT", 0.2, 5e7, 0.70),
                ticker("ZAYIFUSDT", 1.2, 2.1e7, 0.90),
                ticker("GUCLUUSDT", 11.0, 9e7, 0.70),
            ],
            previous=self.held("AAAUSDT"),
        )

        self.assertEqual(result["momentum"]["symbol"], "GUCLUUSDT")

    def test_without_history_the_best_wins(self):
        result = build_picks([
            ticker("AAAUSDT", 6.0, 5e7, 0.70),
            ticker("BBBUSDT", 9.0, 7e7, 0.70),
        ])

        self.assertEqual(result["momentum"]["symbol"], "BBBUSDT")

    def test_margin_is_configurable_and_positive(self):
        self.assertGreater(PICK_SWITCH_MARGIN, 0)


@unittest.skipUnless(NODE, "node bulunamadı")
class PickParityTest(unittest.TestCase):
    def test_both_engines_hold_the_same_pick(self):
        series = rounds(11)

        held = None
        mine = []

        for tickers in series:
            held = build_picks(tickers, previous=held)

            mine.append({
                "momentum": (held["momentum"] or {}).get("symbol"),
                "risky": (held["risky"] or {}).get("symbol"),
            })

        result = subprocess.run(
            [NODE, str(RUNNER)],
            input=json.dumps({"mode": "picks", "rounds": series}),
            capture_output=True,
            text=True,
            timeout=120,
        )

        if result.returncode != 0:
            raise AssertionError(result.stderr[:1500])

        theirs = json.loads(result.stdout)["picks"]

        self.assertEqual(mine, theirs)


if __name__ == "__main__":
    unittest.main()
