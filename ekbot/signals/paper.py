"""Kağıt üzerinde al-sat: botun sinyallerine otomatik girilseydi?

Hiçbir emir borsaya gitmez; cüzdana ve API anahtarına dokunulmaz.
Defterdeki kayıtlardan **saf bir hesapla** sanal bir hesap
yürütülür. Kayıt tek başına doğrulanabilir olduğu için işlem de
doğrulanabilirdir: giriş fiyatı kaydın giriş bölgesinin ortası,
çıkış fiyatı kaydı kapatan fiyattır — `record_return` ile aynı
ölçü. Fark, gerçeğin maliyetleridir:

  * komisyon alışta da satışta da ödenir,
  * kayma alışı pahalılaştırır, satışı ucuzlatır,
  * nakit sınırlıdır: işlem varlığın bir payıyla açılır, para
    bitince yeni sinyal kaçar,
  * aynı coinde ikinci işlem açılmaz, açık işlem sayısı sınırlıdır,
  * spot piyasada açığa satış yoktur: yalnızca yükseliş yönlü,
    kural onaylı kayıt işlem olur.

Bu yüzden kağıt hesabı karnedeki beklenen değerden her zaman
kötüdür; aradaki fark "bot doğru söylüyor ama para kazandırıyor
mu?" sorusunun cevabıdır. Gerçek al-sat ancak bu hesap komisyon
sonrası da açıkça artıdaysa konuşulur (sahibin kararı
2026-12-18).

Eşik ve oranlar `config.py` PAPER_* değerlerinden gelir. Aynı
hesap `web/engine/paper.js` içindedir; `tests/test_paper.py`
ikisini karşılaştırır.
"""

from __future__ import annotations

from typing import Any

import config
from signals import journal

BUY_ACTION = "ALIM İZLENEBİLİR"

# Sinyalin işleme dönüşmeme nedenleri. Atılan sinyal sessiz
# kalmaz: karne neden kaçtığını sayısıyla yazar.
SKIP_SHORT = "acik_satis_yok"
SKIP_NOT_ENTERED = "bolgeye_girmedi"
SKIP_UNVERIFIED = "dogrulanamadi"
SKIP_SAME_COIN = "ayni_coin_acik"
SKIP_MAX_OPEN = "acik_islem_siniri"
SKIP_NO_CASH = "nakit_yetmedi"


def settings() -> dict[str, Any]:
    return {
        "start_balance": config.PAPER_START_BALANCE,
        "position_fraction": config.PAPER_POSITION_FRACTION,
        "fee_rate": config.PAPER_FEE_RATE,
        "slippage": config.PAPER_SLIPPAGE,
        "max_open": config.PAPER_MAX_OPEN,
        "min_order": config.PAPER_MIN_ORDER,
        "horizon": config.PAPER_HORIZON,
    }


def entry_price(entry: dict) -> float:
    """Giriş bölgesinin ortası (`record_return` ile aynı ölçü)."""

    low = entry.get("entry_low") or 0
    high = entry.get("entry_high") or 0

    return (low + high) / 2 if high > low else (entry.get("price") or 0)


def ledger(entries: list[dict], options: dict | None = None) -> dict:
    """Defter kayıtlarından sanal hesabın tamamı.

    Olaylar zamana göre işlenir: bir sinyal doğduğunda önce o ana
    kadar kapanmış işlemler kapatılır (para kasaya döner), sonra
    yenisine bakılır. Açık kalan kayıt açık işlemdir; fiyatı
    bilinmediği için maliyetiyle sayılır, kâr iddia edilmez.
    """

    o = {**settings(), **(options or {})}
    fee = o["fee_rate"]
    slip = o["slippage"]

    chosen = [
        e
        for e in entries or []
        if e.get("horizon") == o["horizon"]
        and e.get("rule_action") == BUY_ACTION
    ]
    chosen.sort(key=lambda e: (e.get("created_at") or 0, e.get("symbol", "")))

    skipped = {
        SKIP_SHORT: len([
            e
            for e in entries or []
            if e.get("horizon") == o["horizon"]
            and journal.is_signal(e)
            and e.get("rule_action") != BUY_ACTION
        ]),
        SKIP_NOT_ENTERED: 0,
        SKIP_UNVERIFIED: 0,
        SKIP_SAME_COIN: 0,
        SKIP_MAX_OPEN: 0,
        SKIP_NO_CASH: 0,
    }

    cash = float(o["start_balance"])
    holding: list[dict] = []  # açık pozisyonlar (kasadan çıkmış para)
    trades: list[dict] = []
    fees_paid = 0.0
    peak = cash
    drawdown = 0.0

    def equity() -> float:
        return cash + sum(p["cost"] for p in holding)

    def close_until(moment: float) -> None:
        nonlocal cash, fees_paid, peak, drawdown

        due = sorted(
            [p for p in holding if p["closes_at"] and p["closes_at"] <= moment],
            key=lambda p: (p["closes_at"], p["symbol"]),
        )

        for p in due:
            holding.remove(p)
            e = p["entry"]
            sell = e["outcome_price"] * (1 - slip)
            gross = p["qty"] * sell
            sell_fee = gross * fee
            proceeds = gross - sell_fee
            fees_paid += sell_fee
            cash += proceeds
            pnl = proceeds - p["cost"]

            trades.append({
                "symbol": e.get("symbol", ""),
                "created_at": e.get("created_at") or 0,
                "resolved_at": e.get("resolved_at") or 0,
                "entry_price": p["price"],
                "exit_price": e["outcome_price"],
                "reason": e.get("outcome_reason", ""),
                "cost": p["cost"],
                "proceeds": proceeds,
                "pnl": pnl,
                "pnl_percent": pnl / p["cost"] * 100,
            })

            value = equity()
            peak = max(peak, value)
            drawdown = max(drawdown, (peak - value) / peak * 100 if peak > 0 else 0.0)

    for e in chosen:
        moment = e.get("created_at") or 0
        close_until(moment)

        if e.get("direction") != "up":
            skipped[SKIP_SHORT] += 1
            continue

        if not journal.was_enterable(e):
            skipped[SKIP_NOT_ENTERED] += 1
            continue

        is_open = e.get("status") == journal.OPEN

        if not is_open and (
            journal.verification_of(e) != journal.VERIFIED
            or (e.get("outcome_price") or 0) <= 0
        ):
            skipped[SKIP_UNVERIFIED] += 1
            continue

        if any(p["symbol"] == e.get("symbol") for p in holding):
            skipped[SKIP_SAME_COIN] += 1
            continue

        if len(holding) >= o["max_open"]:
            skipped[SKIP_MAX_OPEN] += 1
            continue

        price = entry_price(e)
        alloc = min(cash, equity() * o["position_fraction"])

        if price <= 0 or alloc < o["min_order"]:
            skipped[SKIP_NO_CASH] += 1
            continue

        buy_fee = alloc * fee
        qty = (alloc - buy_fee) / (price * (1 + slip))
        fees_paid += buy_fee
        cash -= alloc

        holding.append({
            "symbol": e.get("symbol", ""),
            "entry": e,
            "price": price,
            "qty": qty,
            "cost": alloc,
            "closes_at": 0 if is_open else (e.get("resolved_at") or moment),
        })

    close_until(float("inf"))

    wins = len([t for t in trades if t["pnl"] > 0])
    realized = sum(t["pnl"] for t in trades)
    low, high = journal.wilson_interval(wins, len(trades))

    return {
        "start_balance": o["start_balance"],
        "cash": cash,
        "equity": equity(),
        "realized_pnl": realized,
        "return_percent": (equity() - o["start_balance"]) / o["start_balance"] * 100,
        "fees_paid": fees_paid,
        "max_drawdown_percent": drawdown,
        "trades": trades,
        "open": [
            {
                "symbol": p["symbol"],
                "created_at": p["entry"].get("created_at") or 0,
                "deadline": p["entry"].get("deadline") or 0,
                "entry_price": p["price"],
                "cost": p["cost"],
            }
            for p in holding
        ],
        "closed_count": len(trades),
        "wins": wins,
        "losses": len(trades) - wins,
        "win_rate": wins / len(trades) * 100 if trades else None,
        "win_low": low,
        "win_high": high,
        # Birim işlemdir; aralık sıfırın iki yanına yayılıyorsa
        # kağıt hesabı bile işaretini kanıtlamamıştır.
        "expectancy": journal.expectancy(
            [{"return_percent": t["pnl_percent"]} for t in trades]
        ),
        "skipped": skipped,
        "settings": o,
    }


COMPARE_HORIZONS = ("short", "medium", "long")


def compare_horizons(entries: list[dict], options: dict | None = None) -> dict:
    """Üç vadenin gölge hesabı yan yana (sahibin onayı 2026-12-30).

    Aynı defter, aynı başlangıç parası, aynı komisyon ve kayma; tek
    fark vadedir. Ayarlardaki vade (`PAPER_HORIZON`) değişmez, Trader'a
    hiçbir şey gitmez: bu yalnız karşılaştırmadır, karar sahibindir.
    """

    rows = {}

    for horizon in COMPARE_HORIZONS:
        book = ledger(entries, {**(options or {}), "horizon": horizon})
        rows[horizon] = {
            "closed_count": book["closed_count"],
            "open_count": len(book["open"]),
            "wins": book["wins"],
            "win_rate": book["win_rate"],
            "win_low": book["win_low"],
            "win_high": book["win_high"],
            "return_percent": book["return_percent"],
            "realized_pnl": book["realized_pnl"],
            "fees_paid": book["fees_paid"],
            "max_drawdown_percent": book["max_drawdown_percent"],
            "expectancy": book["expectancy"],
        }

    base = {**settings(), **(options or {})}

    return {
        "horizons": rows,
        "order": list(COMPARE_HORIZONS),
        "current": base["horizon"],
        "fee_rate": base["fee_rate"],
        "slippage": base["slippage"],
        "start_balance": base["start_balance"],
    }
