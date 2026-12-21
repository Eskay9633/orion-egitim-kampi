"""Bildirim kısıtları.

Sürekli izleme açıkken bot iki dakikada bir tarıyor. Hareketli bir
günde bu, gece üçte arka arkaya bildirim demek — ve bir noktadan
sonra kullanıcı bildirimleri tamamen kapatıyor. Kapatılan bildirim,
hiç olmayan bildirimdir.

Üç kısıt vardır ve hepsi kullanıcınındır:

- **Sessiz saatler.** Bu aralıkta bildirim gelmez. Tek istisna
  geçersizlemedir: senaryonun bozulduğunu sabaha bırakmak,
  susmanın pahalıya patladığı tek durumdur.
- **Coin başına bekleme.** Aynı coin için en az şu kadar süre
  geçmeden ikinci bildirim gönderilmez.
- **Yalnızca favoriler.** Açıkken favori olmayan coinler susar.

Saat ölçüsü burada **cihazın yerel saatidir**, borsanın değil:
"gece 03:00" kullanıcının gecesidir, borsanın değil. Bu, botun
geri kalanındaki borsa saati kuralının bilinçli istisnasıdır.

Karar saf bir fonksiyondur; üç motorda da aynı yazılıdır
(`web/engine/notify.js`, `android/.../NotifyPolicy.java`).
"""

from __future__ import annotations

DAY_MINUTES = 24 * 60

# Geçersizleme bildirimi sessiz saatleri deler.
URGENT_TYPES = ("invalidation",)


def defaults() -> dict:
    return {
        "quiet_enabled": False,
        "quiet_start": 30,      # 00:30
        "quiet_end": 8 * 60,    # 08:00
        "cooldown_minutes": 30,
        "cooldown_enabled": True,
        "favorites_only": False,
    }


def normalize(settings: dict | None) -> dict:
    merged = defaults()

    for key, value in (settings or {}).items():
        if key not in merged:
            continue

        if isinstance(merged[key], bool):
            merged[key] = bool(value)
        else:
            try:
                merged[key] = int(value)
            except (TypeError, ValueError):
                pass

    merged["quiet_start"] = merged["quiet_start"] % DAY_MINUTES
    merged["quiet_end"] = merged["quiet_end"] % DAY_MINUTES
    merged["cooldown_minutes"] = max(0, merged["cooldown_minutes"])

    return merged


def in_quiet_hours(minute_of_day: int, start: int, end: int) -> bool:
    """Gece yarısını aşan aralık da doğru okunmalı.

    23:00–07:00 gibi bir aralık gün numarasında geriye sarar;
    basit bir "start <= t < end" karşılaştırması bunu kaçırır ve
    sessiz saatler hiç çalışmaz.
    """

    minute_of_day %= DAY_MINUTES

    if start == end:
        return False

    if start < end:
        return start <= minute_of_day < end

    return minute_of_day >= start or minute_of_day < end


def allows(
    alert: dict,
    settings: dict | None,
    minute_of_day: int,
    last_notified_ms: int = 0,
    now_ms: int = 0,
    is_favorite: bool = False,
) -> dict:
    """Bu uyarı bildirilsin mi? Gerekçesiyle birlikte döner."""

    options = normalize(settings)

    urgent = str(alert.get("type", "")) in URGENT_TYPES

    if options["favorites_only"] and not is_favorite and not urgent:
        return {"allowed": False, "reason": "favori_degil"}

    if (
        options["quiet_enabled"]
        and not urgent
        and in_quiet_hours(
            minute_of_day,
            options["quiet_start"],
            options["quiet_end"],
        )
    ):
        return {"allowed": False, "reason": "sessiz_saat"}

    if (
        options["cooldown_enabled"]
        and options["cooldown_minutes"] > 0
        and last_notified_ms > 0
        and not urgent
    ):
        elapsed = now_ms - last_notified_ms

        if elapsed < options["cooldown_minutes"] * 60_000:
            return {"allowed": False, "reason": "coin_araligi"}

    return {"allowed": True, "reason": ""}
