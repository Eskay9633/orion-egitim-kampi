"""EK BOT geri testi (sahibin kararı 2026-12-20): geçmiş mumlarda binlerce tahmin.

Ne yapar
--------
Botun **kendi** motorunu (`forecast_all` + `rules.evaluate` + defter `resolve`
+ kağıt hesabı `paper.ledger`) geçmiş mumların üzerinde zamanda yürütür:

* Her adımda motor yalnızca **o ana kadar kapanmış** mumları görür. Bir
  sonraki mum hiçbir zaman analize girmez; yalnızca tahminin sonucunu
  ölçmek için (`resolve`) kullanılır. Gelecekten sızma yoktur.
* Dönem ikiye bölünür: **öğrenme** ve **sınav**. Aday ayarlar öğrenme
  döneminde sıralanır; seçilen aday hiç görmediği sınav döneminde
  ölçülür. Sınavda iyi görünmeyen aday "kazandı" sayılmaz.
* Ölçü isabet değil, **komisyon ve kayma düşülmüş beklenen değer**dir
  (`journal.expectancy`, `paper.ledger`).

Ne yapmaz
---------
* Eşiği kendi değiştirmez. Sonuç yalnızca bir rapordur; değişikliği
  sahip onaylar (Mike'ın onay kartı).
* Geçmişte emir defteri, işlem akışı, haber, vadeli veri ve borsa
  sağlaması yoktur. Bunlara dayanan kurallar geri testte "okunamadı"
  durumunda çalışır; rapor bunu açıkça yazar.
* Ağa çıkmaz; mumları diskteki dosyalardan okur (`geritest_veri.py`).

Kullanım: python3 tools/geritest.py --data DIR --symbols BTCUSDT,ETHUSDT
          [--candidate AD:ORTAM=DEGER,ORTAM=DEGER ...] --out sonuc.json
Her aday ayrı süreçte koşar (eşikler config'te ortam değişkeninden okunur).
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Geri test, borsa saatini sormasın: zaman mumların kendisidir.
os.environ.setdefault("SIGNALBOT_FUTURES", "0")
os.environ.setdefault("SIGNALBOT_QUOTES", "0")
os.environ.setdefault("SIGNALBOT_MARKET_ENABLED", "0")


def load_csv(path: Path) -> list[dict]:
    """Binance kamu verisi biçimi (başlıksız 12 sütun). Zaman mikro saniye
    olabilir (2025 sonrası spot dosyaları); milisaniyeye indirilir."""

    rows: list[dict] = []
    seen: set[int] = set()

    with path.open(newline="") as handle:
        for row in csv.reader(handle):
            if not row or not row[0].strip().lstrip("-").isdigit():
                continue
            open_time = int(row[0])
            close_time = int(row[6])
            if open_time > 10**14:
                open_time //= 1000
                close_time //= 1000
            if open_time in seen:
                continue
            seen.add(open_time)
            rows.append({
                "open_time": open_time,
                "open": float(row[1]),
                "high": float(row[2]),
                "low": float(row[3]),
                "close": float(row[4]),
                "volume": float(row[5]),
                "close_time": close_time,
                "quote_volume": float(row[7]),
                "trade_count": int(float(row[8])),
                "taker_buy_base": float(row[9]),
                "taker_buy_quote": float(row[10]),
            })

    rows.sort(key=lambda c: c["open_time"])
    return rows


def closed_upto(candles: list[dict], now: int, limit: int) -> list[dict]:
    """`now` anında kapanmış son `limit` mum (ikili arama)."""

    lo, hi = 0, len(candles)
    while lo < hi:
        mid = (lo + hi) // 2
        if candles[mid]["close_time"] < now:
            lo = mid + 1
        else:
            hi = mid
    return candles[max(0, lo - limit):lo]


def after(candles: list[dict], start: int, count: int) -> list[dict]:
    lo, hi = 0, len(candles)
    while lo < hi:
        mid = (lo + hi) // 2
        if candles[mid]["open_time"] < start:
            lo = mid + 1
        else:
            hi = mid
    return candles[lo:lo + count]


def run_one(data: Path, symbols: list[str], step_hours: float, split: float) -> dict:
    """Tek ayar için bütün dönem; kayıtlar öğrenme/sınav diye etiketlenir."""

    from analysis.quality import contiguous_tail, data_confidence, repair_candles
    from config import DATA_MIN_CANDLES, HORIZONS, HORIZON_ORDER, INTERVAL_MINUTES
    from market.binance import candle_quality
    from signals import forecast as forecast_module, journal, paper, rules

    entries: list[dict] = []
    started = time.time()
    steps = 0

    for symbol in symbols:
        series = {}
        for key in HORIZON_ORDER:
            interval = HORIZONS[key]["interval"]
            path = data / f"{symbol}-{interval}.csv"
            if path.exists():
                series[interval] = load_csv(path)
        short = series.get(HORIZONS["short"]["interval"])
        if not short or len(short) < 400:
            continue

        first = short[300]["close_time"] + 1
        last = short[-1]["close_time"]
        cut = first + int((last - first) * split)
        step_ms = int(step_hours * 3_600_000)
        now = first

        while now < last:
            by_interval = {
                interval: closed_upto(values, now, max(HORIZONS[k]["lookback"] for k in HORIZON_ORDER) + 60)
                for interval, values in series.items()
                for k in [next(k for k in HORIZON_ORDER if HORIZONS[k]["interval"] == interval)]
            }
            day = closed_upto(short, now, int(24 * 60 / INTERVAL_MINUTES.get(HORIZONS["short"]["interval"], 15)))
            quote_volume = sum(c["quote_volume"] for c in day)
            change = (day[-1]["close"] / day[0]["open"] - 1) * 100 if day and day[0]["open"] else 0.0

            try:
                # Canlı yolla aynı hazırlık (service.build_detail): kalite raporu, delik kesimi, tek tik onarımı,
                # veri güveni. Borsa sağlaması, saat ve emir defteri yok: güven bunları "ölçülemedi" sayar.
                quality_reports, closed_by = [], {}
                for interval, values in by_interval.items():
                    quality_reports.append(candle_quality(values, interval, now))
                    tail, _ = contiguous_tail(values, INTERVAL_MINUTES.get(interval, 15) * 60_000, DATA_MIN_CANDLES)
                    closed_by[interval] = repair_candles(tail)[0]
                trust = data_confidence(quality_reports, quotes=None, clock=None, order_book=None)
                forecast = forecast_module.forecast_all(
                    symbol=symbol,
                    candles_by_interval=closed_by,
                    change_24h=change,
                    data_confidence=trust,
                )
                report = rules.evaluate(
                    ticker={"quote_volume": quote_volume, "change_percent": change, "price": day[-1]["close"]},
                    forecast=forecast,
                    order_book=None,
                    quality_reports=quality_reports,
                    data_confidence=trust,
                )
            except Exception:
                now += step_ms
                continue

            steps += 1
            detail = {"symbol": symbol, "forecast": forecast, "rules": report}
            for entry in journal.build_entries(detail, now):
                interval = entry["interval"]
                values = series.get(interval) or []
                span = int((entry["deadline"] - entry["created_at"]) / journal.interval_ms(interval)) + 3
                future = after(values, entry["created_at"], span)
                if not journal.covers_window(entry, future):
                    continue
                outcome = journal.resolve(entry, future, entry["deadline"] + journal.interval_ms(interval))
                if outcome["status"] == journal.OPEN:
                    continue
                entry["status"] = outcome["status"]
                entry["resolved_at"] = outcome["at"]
                entry["outcome_price"] = outcome["price"]
                entry["outcome_reason"] = outcome["reason"]
                entry["outcome_unproven"] = outcome["unproven"]
                entry["entered"] = bool(outcome.get("entered"))
                entry["donem"] = "ogrenme" if now < cut else "sinav"
                entries.append(entry)
            now += step_ms

    def summary(part: list[dict]) -> dict:
        flagged = [e for e in part if journal.is_signal(e)]
        book = paper.ledger(part)
        return {
            "kayit": len(part),
            "kural_onayli": len(flagged),
            # Birim tahmin (coin + an); botun karnesiyle aynı hesap
            "beklenen_deger_tum_okumalar": journal.stats(part).get("expectancy"),
            "beklenen_deger": journal.stats(flagged).get("expectancy") if flagged else None,
            "kagit": {k: book.get(k) for k in ("closed_count", "balance", "return_percent", "max_drawdown_percent", "expectancy")},
        }

    learn = [e for e in entries if e["donem"] == "ogrenme"]
    test = [e for e in entries if e["donem"] == "sinav"]
    return {
        "adim": steps,
        "sure_sn": round(time.time() - started, 1),
        "ogrenme": summary(learn),
        "sinav": summary(test),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True)
    parser.add_argument("--symbols", default="BTCUSDT,ETHUSDT")
    parser.add_argument("--step-hours", type=float, default=4.0)
    parser.add_argument("--split", type=float, default=0.7)
    parser.add_argument("--candidate", action="append", default=[],
                        help="AD:ORTAM=DEGER,ORTAM=DEGER (ör. genis-giris:SIGNALBOT_ENTRY_ATR=0.9)")
    parser.add_argument("--out", default="geritest-sonuc.json")
    parser.add_argument("--one", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]

    if args.one:
        print(json.dumps(run_one(Path(args.data), symbols, args.step_hours, args.split), ensure_ascii=False))
        return

    candidates = [("mevcut", {})]
    for text in args.candidate:
        name, _, pairs = text.partition(":")
        env = dict(p.split("=", 1) for p in pairs.split(",") if "=" in p)
        if not all(k.startswith("SIGNALBOT_") for k in env):
            raise SystemExit("Aday yalnız SIGNALBOT_ ayarlarını değiştirebilir.")
        candidates.append((name, env))

    results = {}
    for name, env in candidates:
        proc = subprocess.run(
            [sys.executable, __file__, "--one", "--data", args.data, "--symbols", ",".join(symbols),
             "--step-hours", str(args.step_hours), "--split", str(args.split)],
            env={**os.environ, **env}, capture_output=True, text=True,
        )
        if proc.returncode != 0:
            results[name] = {"hata": proc.stderr[-800:]}
            continue
        results[name] = {"ayar": env, **json.loads(proc.stdout.strip().splitlines()[-1])}
        print(name, json.dumps(results[name]["sinav"]["beklenen_deger"], ensure_ascii=False)[:200], flush=True)

    report = {
        "not": ("Geri test: yalnız kapanmış mumlar; emir defteri, işlem akışı, haber ve vadeli veri yok "
                "(bu kurallar 'okunamadı' durumunda). Eşik değiştirilmez; öneri sahibin onayına gider."),
        "semboller": symbols,
        "adim_saat": args.step_hours,
        "bolme": args.split,
        "adaylar": results,
    }
    Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
