"""Karne özeti: botun kendi ölçüsü tek bakışta (sahibin kararı 2026-12-19).

EK BOT Orion'un içinde de çalışır; Orion'un denetim masası (Mike › Lyra)
EK BOT'un ne kadar iyi gittiğini bilmek ister. Hesabı Orion'da üçüncü
kez yazmak iki motoru tutarlı tutmayı imkânsız kılardı; bu yüzden özet
burada, defterin kendi fonksiyonlarıyla kurulur ve Orion yalnızca
okur. Yeni bir ölçü icat edilmez: tahmin isabeti (Wilson aralığıyla),
beklenen değer, kağıt hesabı, kalibrasyon ve ölçülmeyi bekleyen
kayıt sayısı zaten karnede olan sayılardır.

Sayılar burada yuvarlanmaz. `web/engine/scorecard.js` aynı hesaptır;
`tests/test_scorecard.py` ikisini karşılaştırır.
"""

from __future__ import annotations

from signals import journal, paper

VERSION = 1


def worst_calibration(buckets: dict) -> dict | None:
    """En "iddialı" kova: botun dediği gerçekleşenden en çok yukarıda.

    Aralık botun dediği yüzdeyi kapsıyorsa ("belirsiz") sapma
    iddia edilmez; yalnızca kanıtlanmış iddialılık sayılır.
    """

    worst = None

    for key in sorted(buckets):
        bucket = buckets[key]

        if bucket.get("verdict") != "iddialı":
            continue

        gap = bucket["predicted"] - bucket["realized"]

        if worst is None or gap > worst["gap"]:
            worst = {
                "bucket": key,
                "predicted": bucket["predicted"],
                "realized": bucket["realized"],
                "gap": gap,
                "groups": bucket.get("groups", 0),
            }

    return worst


def overdue(entries: list[dict], now: int) -> int:
    """Vadesi geçtiği hâlde hâlâ açık kayıt: ölçüm turu çalışmamış."""

    return len([
        entry
        for entry in entries or []
        if entry.get("status") == journal.OPEN
        and (entry.get("deadline") or 0) > 0
        and entry["deadline"] < now
    ])


def scorecard(entries: list[dict], now: int) -> dict:
    entries = list(entries or [])
    summary = journal.stats(entries)
    signals = summary["signals"]
    exp = summary["expectancy"]
    book = paper.ledger(entries)

    return {
        "v": VERSION,
        "at": now,
        "records": len(entries),
        "predictions": {
            "closed": signals["closed"],
            "hits": signals["hits"],
            "hit_rate": signals["hit_rate"],
            "hit_low": signals["hit_low"],
            "hit_high": signals["hit_high"],
            "open": signals["open"],
            "pending": signals["pending"],
        },
        "expectancy": {
            "count": exp["count"],
            "average": exp["average"],
            "low": exp["low"],
            "high": exp["high"],
            "sign_clear": exp["sign_clear"],
        },
        "paper": {
            "start_balance": book["start_balance"],
            "equity": book["equity"],
            "return_percent": book["return_percent"],
            "closed_count": book["closed_count"],
            "win_rate": book["win_rate"],
            "max_drawdown_percent": book["max_drawdown_percent"],
            "fees_paid": book["fees_paid"],
            "open_count": len(book["open"]),
        },
        "calibration": worst_calibration(summary["buckets"]),
        "overdue": overdue(entries, now),
    }
