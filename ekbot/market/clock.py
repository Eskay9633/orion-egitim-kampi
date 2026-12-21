"""Uygulamanın saati — borsanınki.

Cihazın saati yanlış olabilir; telefon saatleri dakikalarca
kayabilir. Analiz mum zaman damgalarıyla çalışır ve o damgalar
**borsa saatindedir**. İkisi karışırsa:

- Saat ileriyse oluşmakta olan mum "kapanmış" sayılır ve analiz
  yarım mumla yapılır — projenin baştan yasakladığı şey.
- Saat geriyse taze veri "eski" görünür ve kural K1 boşuna
  sinyal keser.
- Sinyal defterindeki vade ve geçersizleme zamanları mum
  zamanlarıyla karşılaştırıldığı için sonuç yanlış ölçülür.

Bu yüzden zaman damgası üreten her yer buradan okur. Cihaz saati
yalnızca **süre ölçmek** için kullanılır (şu istek kaç ms sürdü
gibi); orada sapmanın önemi yoktur.

Sapma ölçülemezse sıfır kabul edilir: saat yüzünden analiz
durmaz, yalnızca veri güveni düşer.

Bu dosya `web/engine/clock.js` ile aynı davranışı verir.
"""

from __future__ import annotations

import threading
import time

_state = {
    "skew_ms": 0,
    "synced_at": 0.0,
    "measured": False,
    "error": "",
    "latency_ms": 0.0,
}

_lock = threading.Lock()


def device_now_ms() -> int:
    """Cihazın saati. Yalnızca sapmayı ölçmek için kullanılır."""

    return int(time.time() * 1000)


def now_ms() -> int:
    """Borsa saatine göre şimdiki zaman (ms).

    Zaman damgası üreten her yer bunu çağırır.
    """

    with _lock:
        skew = _state["skew_ms"] if _state["measured"] else 0

    return device_now_ms() + skew


def status() -> dict:
    with _lock:
        return dict(_state)


def needs_sync(interval_seconds: float) -> bool:
    with _lock:
        return time.time() - _state["synced_at"] >= interval_seconds


def apply(server_ms: float, started_ms: int, finished_ms: int) -> dict:
    """Ölçümü kaydeder.

    Gidiş-dönüş süresinin yarısı yol payı sayılır: borsanın
    verdiği an, isteğin ortasına denk gelir.
    """

    middle = (started_ms + finished_ms) / 2

    with _lock:
        _state["skew_ms"] = int(round(float(server_ms) - middle))
        _state["synced_at"] = time.time()
        _state["measured"] = True
        _state["error"] = ""
        _state["latency_ms"] = round(finished_ms - started_ms, 1)

        return dict(_state)


def mark_failure(error: str) -> dict:
    """Ölçüm yapılamadı.

    Önceki sapma korunur; hiç ölçülmemişse sıfır kalır. Yeniden
    denemek için bekleme süresi yine de başlatılır ki her istekte
    ağ yoklanmasın.
    """

    with _lock:
        _state["synced_at"] = time.time()
        _state["error"] = str(error)

        return dict(_state)


def reset() -> None:
    """Testler için başlangıç durumuna döner."""

    with _lock:
        _state["skew_ms"] = 0
        _state["synced_at"] = 0.0
        _state["measured"] = False
        _state["error"] = ""
        _state["latency_ms"] = 0.0
