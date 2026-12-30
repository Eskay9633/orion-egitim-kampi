"""Kağıt al-sat: hesap doğru mu, iki motor aynı mı?

Emir gönderilmez; bu testler yalnızca sanal hesabın aritmetiğini,
kısıtlarını (spot, nakit, coin başına tek işlem, açık işlem
sınırı, doğrulanmamış sonuç) ve `signals/paper.py` ile
`web/engine/paper.js` eşliğini bağlar.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import config
from signals import journal, paper

RUNNER = ROOT / "tests" / "parity_runner.js"
NODE = shutil.which("node") or shutil.which("nodejs")

MIN = 60_000
T0 = 1_700_000_000_000

NO_COST = {"fee_rate": 0.0, "slippage": 0.0}


def rec(symbol="AUSDT", t=0, closes=60, exit_price=110.0, **extra) -> dict:
    base = {
        "id": f"{symbol}:short:{t}",
        "symbol": symbol,
        "horizon": "short",
        "direction": "up",
        "price": 100.0,
        "entry_low": 99.0,
        "entry_high": 101.0,
        "target": 110.0,
        "invalidation": 95.0,
        "rule_action": paper.BUY_ACTION,
        "created_at": T0 + t * MIN,
        "deadline": T0 + (t + 240) * MIN,
        "status": "hit",
        "resolved_at": T0 + (t + closes) * MIN,
        "outcome_price": exit_price,
        "outcome_reason": "hedef",
        "rule_version": journal.RULE_VERSION,
        "entered": True,
    }
    base.update(extra)
    return base


class PaperLedgerTest(unittest.TestCase):
    def test_single_trade_without_costs(self) -> None:
        book = paper.ledger([rec()], NO_COST)

        # 1000'in %10'u 100 $; 100'den alınıp 110'dan satıldı.
        self.assertAlmostEqual(book["realized_pnl"], 10.0)
        self.assertAlmostEqual(book["equity"], 1010.0)
        self.assertAlmostEqual(book["return_percent"], 1.0)
        self.assertEqual(book["wins"], 1)
        self.assertEqual(book["closed_count"], 1)

    def test_costs_always_hurt(self) -> None:
        free = paper.ledger([rec()], NO_COST)
        real = paper.ledger([rec()])

        self.assertLess(real["equity"], free["equity"])
        self.assertGreater(real["fees_paid"], 0)

        # Elle hesap: 100 $, %0,1 komisyon, %0,05 kayma iki yönde.
        qty = 100 * (1 - 0.001) / (100 * 1.0005)
        proceeds = qty * 110 * (1 - 0.0005) * (1 - 0.001)
        self.assertAlmostEqual(real["equity"], 900 + proceeds)

    def test_losing_trade(self) -> None:
        book = paper.ledger(
            [rec(status="miss", exit_price=95.0, outcome_reason="sınır")],
            NO_COST,
        )

        self.assertAlmostEqual(book["realized_pnl"], -5.0)
        self.assertEqual(book["losses"], 1)

    def test_spot_has_no_short_selling(self) -> None:
        down = rec(direction="down", rule_action="SATIŞ BASKISI")
        book = paper.ledger([down], NO_COST)

        self.assertEqual(book["closed_count"], 0)
        self.assertEqual(book["skipped"][paper.SKIP_SHORT], 1)
        self.assertAlmostEqual(book["equity"], 1000.0)

    def test_unapproved_reading_is_not_a_trade(self) -> None:
        book = paper.ledger([rec(rule_action="BEKLE")], NO_COST)

        self.assertEqual(book["closed_count"], 0)
        self.assertEqual(sum(book["skipped"].values()), 0)

    def test_unverified_outcome_is_skipped(self) -> None:
        book = paper.ledger([rec(outcome_unproven=True)], NO_COST)

        self.assertEqual(book["closed_count"], 0)
        self.assertEqual(book["skipped"][paper.SKIP_UNVERIFIED], 1)

    def test_never_entered_zone_is_skipped(self) -> None:
        book = paper.ledger([rec(entered=False, price=105.0)], NO_COST)

        self.assertEqual(book["skipped"][paper.SKIP_NOT_ENTERED], 1)

    def test_one_position_per_coin(self) -> None:
        book = paper.ledger([rec(t=0), rec(t=10)], NO_COST)

        self.assertEqual(book["closed_count"], 1)
        self.assertEqual(book["skipped"][paper.SKIP_SAME_COIN], 1)

    def test_same_coin_again_after_close(self) -> None:
        book = paper.ledger([rec(t=0, closes=5), rec(t=10)], NO_COST)

        self.assertEqual(book["closed_count"], 2)

    def test_max_open_positions(self) -> None:
        rows = [rec(symbol=f"C{i}USDT", t=i) for i in range(7)]
        book = paper.ledger(rows, {**NO_COST, "max_open": 5})

        self.assertEqual(book["closed_count"], 5)
        self.assertEqual(book["skipped"][paper.SKIP_MAX_OPEN], 2)

    def test_cash_runs_out(self) -> None:
        rows = [rec(symbol=f"C{i}USDT", t=i) for i in range(12)]
        book = paper.ledger(
            rows, {**NO_COST, "max_open": 50, "position_fraction": 0.3}
        )

        self.assertGreater(book["skipped"][paper.SKIP_NO_CASH], 0)
        self.assertGreaterEqual(book["cash"], 0)

    def test_open_signal_is_held_at_cost(self) -> None:
        book = paper.ledger(
            [rec(status=journal.OPEN, resolved_at=0, outcome_price=0)],
            NO_COST,
        )

        self.assertEqual(len(book["open"]), 1)
        self.assertEqual(book["closed_count"], 0)
        # Fiyatı bilinmeyen açık işlem kâr iddia etmez.
        self.assertAlmostEqual(book["equity"], 1000.0)

    def test_other_horizons_ignored(self) -> None:
        book = paper.ledger([rec(horizon="long")], NO_COST)

        self.assertEqual(book["closed_count"], 0)

    def test_drawdown_measured(self) -> None:
        rows = [
            rec(symbol="AUSDT", t=0, closes=5, status="miss", exit_price=90.0),
            rec(symbol="BUSDT", t=10, closes=5),
        ]
        book = paper.ledger(rows, NO_COST)

        self.assertGreater(book["max_drawdown_percent"], 0)

    def test_python_and_js_configs_match(self) -> None:
        source = (ROOT / "web/engine/config.js").read_text(encoding="utf-8")
        block = re.search(r"paper:\s*\{(.*?)\}", source, re.S).group(1)
        js = dict(
            (key, value.strip().strip('"'))
            for key, value in re.findall(r"(\w+):\s*([^,\n]+)", block)
        )

        self.assertEqual(float(js["startBalance"]), config.PAPER_START_BALANCE)
        self.assertEqual(float(js["positionFraction"]), config.PAPER_POSITION_FRACTION)
        self.assertEqual(float(js["feeRate"]), config.PAPER_FEE_RATE)
        self.assertEqual(float(js["slippage"]), config.PAPER_SLIPPAGE)
        self.assertEqual(int(js["maxOpen"]), config.PAPER_MAX_OPEN)
        self.assertEqual(float(js["minOrder"]), config.PAPER_MIN_ORDER)
        self.assertEqual(js["horizon"], config.PAPER_HORIZON)

    def test_no_order_code(self) -> None:
        """Kağıt hesabı ağa çıkmaz, emir uç noktası bilmez."""

        for path in (ROOT / "signals/paper.py", ROOT / "web/engine/paper.js"):
            text = path.read_text(encoding="utf-8")
            for word in ("/api/v3/order", "fetch(", "urllib", "XMLHttpRequest", "signature"):
                self.assertNotIn(word, text, f"{path.name}: {word}")


@unittest.skipIf(NODE is None, "node yok")
class PaperParityTest(unittest.TestCase):
    def run_js(self, entries, options=None) -> dict:
        result = subprocess.run(
            [NODE, str(RUNNER)],
            input=json.dumps({"mode": "paper", "entries": entries, "options": options}),
            capture_output=True,
            text=True,
            timeout=60,
        )
        if result.returncode != 0:
            raise AssertionError(result.stderr[:1500])
        return json.loads(result.stdout)

    def assert_close(self, a, b, where="") -> None:
        if isinstance(a, dict):
            self.assertEqual(sorted(a), sorted(b), where)
            for key in a:
                self.assert_close(a[key], b[key], f"{where}.{key}")
        elif isinstance(a, (list, tuple)):
            self.assertEqual(len(a), len(b), where)
            for i, (x, y) in enumerate(zip(a, b)):
                self.assert_close(x, y, f"{where}[{i}]")
        elif isinstance(a, float) or isinstance(b, float):
            self.assertAlmostEqual(float(a), float(b), places=6, msg=where)
        else:
            self.assertEqual(a, b, where)

    def test_mixed_book_matches(self) -> None:
        rows = []
        for i in range(30):
            symbol = f"C{i % 7}USDT"
            win = i % 3 != 0
            rows.append(
                rec(
                    symbol=symbol,
                    t=i * 7,
                    closes=10 + (i * 13) % 40,
                    status="hit" if win else "miss",
                    exit_price=100 + (i % 5) * 2.5 if win else 96.0 - i % 3,
                    entered=i % 11 != 0,
                    price=100.0 if i % 11 else 103.0,
                )
            )
        rows.append(rec(symbol="DUSDT", t=5, direction="down", rule_action="SATIŞ BASKISI"))
        rows.append(rec(symbol="EUSDT", t=9, outcome_unproven=True))
        rows.append(rec(symbol="FUSDT", t=300, status=journal.OPEN, resolved_at=0, outcome_price=0))
        rows.append(rec(symbol="GUSDT", t=12, horizon="medium"))

        for options in (None, {"max_open": 2, "position_fraction": 0.4}):
            py = paper.ledger(rows, options)
            js = self.run_js(rows, options)
            py = json.loads(json.dumps(py))
            self.assert_close(py, js)


class HorizonCompareTest(unittest.TestCase):
    assert_close = PaperParityTest.assert_close

    """Üç vade aynı defter ve maliyetle; ayar değişmez (2026-12-30)."""

    def book(self) -> list[dict]:
        rows = []
        for i, horizon in enumerate(("short", "medium", "long") * 4):
            win = i % 3 != 1
            rows.append(
                rec(
                    symbol=f"H{i}USDT",
                    t=i * 30,
                    horizon=horizon,
                    status="hit" if win else "miss",
                    exit_price=108.0 if win else 96.0,
                )
            )
        return rows

    def test_each_horizon_is_its_own_ledger(self) -> None:
        rows = self.book()
        cmp = paper.compare_horizons(rows)
        for horizon in ("short", "medium", "long"):
            alone = paper.ledger(rows, {"horizon": horizon})
            got = cmp["horizons"][horizon]
            self.assertEqual(got["closed_count"], alone["closed_count"])
            self.assertAlmostEqual(got["return_percent"], alone["return_percent"])

    def test_same_costs_and_setting_untouched(self) -> None:
        cmp = paper.compare_horizons(self.book())
        self.assertEqual(cmp["current"], config.PAPER_HORIZON)
        self.assertEqual(cmp["fee_rate"], config.PAPER_FEE_RATE)
        self.assertEqual(cmp["slippage"], config.PAPER_SLIPPAGE)
        self.assertEqual(paper.settings()["horizon"], config.PAPER_HORIZON)

    @unittest.skipUnless(NODE, "node yok")
    def test_engines_agree(self) -> None:
        rows = self.book()
        result = subprocess.run(
            [NODE, str(RUNNER)],
            input=json.dumps({"mode": "paper_compare", "entries": rows, "options": None}),
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr[:1500])
        js = json.loads(result.stdout)
        py = json.loads(json.dumps(paper.compare_horizons(rows)))
        self.assert_close(py, js)


class HorizonCompareScreenTest(unittest.TestCase):
    def test_karne_shows_the_three_horizons(self) -> None:
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        api = (ROOT / "web" / "engine" / "api.js").read_text(encoding="utf-8")
        self.assertIn("function horizonCompareCard()", app)
        self.assertIn("${horizonCompareCard()}", app)
        self.assertIn("paperCompare:", api)
        self.assertIn("Yatırım tavsiyesi değildir", app)

    def test_compare_never_feeds_trader(self) -> None:
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        body = app.split("function horizonCompareCard()", 1)[1].split("function renderScore()", 1)[0]
        for word in ("SignalBotNative", "trader", "Trader."):
            self.assertNotIn(word, body)


if __name__ == "__main__":
    unittest.main()
