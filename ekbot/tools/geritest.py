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
import math
import os
import statistics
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


def market_regime(days: list[dict]) -> str:
    """Kaydın doğduğu andaki piyasa hâli: eğilim × oynaklık (yalnız kapanmış günlük mumlar).

    Eğilim eşiği sabit bir yüzde değildir (CLAUDE.md, `trend_threshold`): 20 günlük değişim,
    günlük medyan hareketin √20 katıyla karşılaştırılır. Oynaklık, son 14 günün medyan
    hareketinin son 120 günün medyanına oranıdır.
    """

    if len(days) < 40:
        return "bilinmiyor"
    moves = [abs(d["close"] - d["open"]) / d["open"] * 100 for d in days if d["open"] > 0]
    median_all = statistics.median(moves[-120:])
    if median_all <= 0:
        return "bilinmiyor"
    change = (days[-1]["close"] / days[-21]["close"] - 1) * 100
    scale = median_all * math.sqrt(20)
    trend = "yukselis" if change > scale else "dusus" if change < -scale else "yatay"
    ratio = statistics.median(moves[-14:]) / median_all
    calm = "hareketli" if ratio > 1.2 else "sakin" if ratio < 0.8 else "olagan"
    return f"{trend}-{calm}"


def round_trip_cost(options: dict) -> float:
    """Gidiş-dönüş maliyeti (yüzde): komisyon ve kayma iki yönde (kağıt hesabıyla aynı varsayım)."""

    return 2 * (float(options.get("fee_rate", 0.001)) + float(options.get("slippage", 0.0005))) * 100


def target_reach(entry: dict) -> float | None:
    """Giriş bölgesinin ortasından hedefe uzaklık (yüzde)."""

    low, high = entry.get("entry_low") or 0, entry.get("entry_high") or 0
    mid = (low + high) / 2 if high > low else (entry.get("price") or 0)
    target = entry.get("target") or 0
    if mid <= 0 or target <= 0:
        return None
    return abs(target - mid) / mid * 100


def mean_ci(values: list[float]) -> dict:
    if not values:
        return {"n": 0, "ort": None, "alt": None, "ust": None}
    avg = sum(values) / len(values)
    if len(values) < 2:
        return {"n": 1, "ort": avg, "alt": None, "ust": None}
    var = sum((v - avg) ** 2 for v in values) / (len(values) - 1)
    err = 1.96 * math.sqrt(var / len(values))
    return {"n": len(values), "ort": round(avg, 4), "alt": round(avg - err, 4), "ust": round(avg + err, 4)}


def period_of(created_at: int, resolved_at: int | None, cut: int) -> str | None:
    """Kaydın dönemi: öğrenme, sınav ya da hiçbiri.

    Öğrenme kaydı sınırdan önce açılıp **sınırdan önce sonuçlanmış** olmalıdır. Sınırdan önce
    açılıp sınav döneminde sonuçlanan kayıt, sınav döneminin fiyatını taşır; öğrenme tarafına
    (vade seçicinin tablosuna) girerse seçici sınavı önceden görmüş olur. Böyle kayıt iki
    döneme de girmez (None) ve sayısı rapora yazılır.
    """

    if created_at >= cut:
        return "sinav"
    if resolved_at is None or resolved_at >= cut:
        return None
    return "ogrenme"


def tradable_like_paper(e: dict, journal) -> str | None:
    """Kağıt hesabın bir kapanmış kayda girerken baktığı denetimler; geçerse None, geçmezse neden.

    Vade analizi kağıt hesapla aynı kayıtları saymalıdır: giriş bölgesine hiç girilemeyen ya da
    sonucu doğrulanmamış kayıt, kağıt hesapta işlem değildir; analizde sayılırsa "iyi görünen
    vade" işlem yapılabilir vade demek olmaz.
    """

    if e.get("direction") != "up":
        return "yukselis_degil"
    if not journal.was_enterable(e):
        return "girilemedi"
    if journal.verification_of(e) != journal.VERIFIED or (e.get("outcome_price") or 0) <= 0:
        return "dogrulanmadi"
    return None


GATES = (0.0, 1.0, 2.0, 3.0)  # hedef uzaklığı ≥ kat × gidiş-dönüş maliyeti
MIN_CELL = 30                  # vade seçicinin güveneceği en küçük öğrenme hücresi


def horizon_analysis(learn: list[dict], test: list[dict], cost: float, journal) -> dict:
    """Vadeye göre brüt/net, piyasa hâline göre net, masraf kapısı ve vade seçici.

    Yalnız **kural onaylı yükseliş** kayıtları sayılır: spotta açığa satış yoktur, kağıt
    hesabı da yalnız bunlara girer. Net = brüt − gidiş-dönüş maliyeti. Birim kayıttır
    (her vade ayrı bir işlem olurdu).

    Vade seçici öğrenme döneminden bir tablo kurar: (piyasa hâli, vade) → net ortalama.
    Sınavda her an (coin + üretim anı) kapıyı geçen vadeler arasından tablodaki en iyi
    vadeyi seçer; tabloda yeterli örnek yoksa ya da en iyisi bile eksideyse **işlem
    yapmaz**. Tablo sınav verisini hiç görmez.
    """

    dropped = {"ogrenme": {}, "sinav": {}}

    def tradable(part: list[dict], name: str) -> list[dict]:
        out = []
        for e in part:
            if not journal.is_signal(e) or e.get("direction") != "up":
                continue
            why = tradable_like_paper(e, journal)
            if why:
                dropped[name][why] = dropped[name].get(why, 0) + 1
                continue
            gross = journal.record_return(e)
            reach = target_reach(e)
            if gross is None or reach is None:
                continue
            out.append({**e, "_brut": gross, "_net": gross - cost, "_reach": reach})
        return out

    tl, tt = tradable(learn, "ogrenme"), tradable(test, "sinav")
    horizons = sorted({e["horizon"] for e in tl + tt})

    def by_horizon(part: list[dict]) -> dict:
        return {
            h: {
                "brut": mean_ci([e["_brut"] for e in part if e["horizon"] == h]),
                "net": mean_ci([e["_net"] for e in part if e["horizon"] == h]),
                "hedef_uzakligi_medyan": round(statistics.median([e["_reach"] for e in part if e["horizon"] == h]), 3)
                if any(e["horizon"] == h for e in part) else None,
                "kapi": {
                    str(g): mean_ci([e["_net"] for e in part if e["horizon"] == h and e["_reach"] >= g * cost])
                    for g in GATES if g > 0
                },
            }
            for h in horizons
        }

    def by_regime(part: list[dict]) -> dict:
        cells: dict[str, dict] = {}
        for e in part:
            cells.setdefault(e["rejim"], {}).setdefault(e["horizon"], []).append(e["_net"])
        return {r: {h: mean_ci(v) for h, v in hs.items()} for r, hs in sorted(cells.items())}

    table = {}
    for e in tl:
        table.setdefault((e["rejim"], e["horizon"]), []).append(e["_net"])
    learned = {k: sum(v) / len(v) for k, v in table.items() if len(v) >= MIN_CELL}

    def select(part: list[dict], gate: float) -> dict:
        moments: dict[tuple, list[dict]] = {}
        for e in part:
            moments.setdefault((e["symbol"], e["created_at"]), []).append(e)
        chosen, skipped = [], 0
        for group in moments.values():
            options = [e for e in group if e["_reach"] >= gate * cost and learned.get((e["rejim"], e["horizon"]), -1) > 0]
            if not options:
                skipped += 1
                continue
            best = max(options, key=lambda e: learned[(e["rejim"], e["horizon"])])
            chosen.append(best)
        return {
            "net": mean_ci([e["_net"] for e in chosen]),
            "secilen_vade": {h: sum(1 for e in chosen if e["horizon"] == h) for h in horizons},
            "islem_yok_an": skipped,
        }

    return {
        "maliyet_gidis_donus": round(cost, 4),
        "kapsam": "kural onaylı yükseliş (spot), kağıt hesabın girdiği kayıtlar (girilebilir + doğrulanmış), birim kayıt",
        "elenen": dropped,
        "vade": {"ogrenme": by_horizon(tl), "sinav": by_horizon(tt)},
        "rejim_net": {"ogrenme": by_regime(tl), "sinav": by_regime(tt)},
        "secici_tablo": {f"{r}|{h}": round(v, 4) for (r, h), v in sorted(learned.items())},
        "vade_secici": {
            "ogrenme": {str(g): select(tl, g) for g in GATES},
            "sinav": {str(g): select(tt, g) for g in GATES},
        },
    }


def run_one(data: Path, symbols: list[str], step_hours: float, split: float) -> dict:
    """Tek ayar için bütün dönem; kayıtlar öğrenme/sınav diye etiketlenir."""

    from analysis.quality import contiguous_tail, data_confidence, repair_candles
    from config import DATA_MIN_CANDLES, HORIZONS, HORIZON_ORDER, INTERVAL_MINUTES
    from market.binance import candle_quality
    from signals import forecast as forecast_module, journal, paper, rules

    entries: list[dict] = []
    started = time.time()
    steps = 0
    crossed = 0  # sınırdan önce açılıp sınav döneminde sonuçlanan, iki döneme de girmeyen kayıt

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
            regime = market_regime(closed_upto(series.get("1d") or [], now, 140))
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
                period = period_of(entry["created_at"], outcome["at"], cut)
                if period is None:
                    crossed += 1
                    continue
                entry["donem"] = period
                entry["rejim"] = regime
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
            # Kağıt hesabı aynı kurallarla ama başka vadede işleseydi (varsayılan yalnız kısa vade)
            "kagit_vade": {
                h: {k: other.get(k) for k in ("closed_count", "return_percent", "max_drawdown_percent", "expectancy")}
                for h in HORIZON_ORDER
                for other in [paper.ledger(part, {**paper.settings(), "horizon": h})]
            },
        }

    learn = [e for e in entries if e["donem"] == "ogrenme"]
    test = [e for e in entries if e["donem"] == "sinav"]
    cost = round_trip_cost(paper.settings())
    return {
        "adim": steps,
        "sure_sn": round(time.time() - started, 1),
        "sinir_disi": crossed,
        "ogrenme": summary(learn),
        "sinav": summary(test),
        "analiz": horizon_analysis(learn, test, cost, journal),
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
