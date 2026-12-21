/* Bildirim kısıtları — signals/notify.py portu.

   Sürekli izleme açıkken bot iki dakikada bir tarıyor. Hareketli
   bir günde bu, gece üçte arka arkaya bildirim demek — ve bir
   noktadan sonra kullanıcı bildirimleri tamamen kapatıyor.
   Kapatılan bildirim, hiç olmayan bildirimdir.

   Saat ölçüsü burada cihazın **yerel** saatidir, borsanın değil:
   "gece 03:00" kullanıcının gecesidir. Bu, botun geri kalanındaki
   borsa saati kuralının bilinçli istisnasıdır. */

(function (root) {
    "use strict";

    const DAY_MINUTES = 24 * 60;

    // Geçersizleme bildirimi sessiz saatleri deler.
    const URGENT_TYPES = ["invalidation"];

    function defaults() {
        return {
            quiet_enabled: false,
            quiet_start: 30,
            quiet_end: 8 * 60,
            cooldown_minutes: 30,
            cooldown_enabled: true,
            favorites_only: false,
        };
    }

    function normalize(settings) {
        const merged = defaults();

        Object.keys(settings || {}).forEach((key) => {
            if (!(key in merged)) return;

            if (typeof merged[key] === "boolean") {
                merged[key] = !!settings[key];
                return;
            }

            const value = parseInt(settings[key], 10);

            if (!isNaN(value)) merged[key] = value;
        });

        merged.quiet_start =
            ((merged.quiet_start % DAY_MINUTES) + DAY_MINUTES) % DAY_MINUTES;
        merged.quiet_end =
            ((merged.quiet_end % DAY_MINUTES) + DAY_MINUTES) % DAY_MINUTES;
        merged.cooldown_minutes = Math.max(0, merged.cooldown_minutes);

        return merged;
    }

    /* Gece yarısını aşan aralık da doğru okunmalı: 23:00–07:00
       gün numarasında geriye sarar, basit bir aralık
       karşılaştırması bunu kaçırır ve sessiz saatler hiç
       çalışmaz. */
    function inQuietHours(minuteOfDay, start, end) {
        const minute =
            ((minuteOfDay % DAY_MINUTES) + DAY_MINUTES) % DAY_MINUTES;

        if (start === end) return false;

        if (start < end) return minute >= start && minute < end;

        return minute >= start || minute < end;
    }

    function allows(
        alert,
        settings,
        minuteOfDay,
        lastNotifiedMs,
        nowMs,
        isFavorite
    ) {
        const options = normalize(settings);

        const urgent =
            URGENT_TYPES.indexOf(String((alert || {}).type || "")) !== -1;

        if (options.favorites_only && !isFavorite && !urgent) {
            return { allowed: false, reason: "favori_degil" };
        }

        if (
            options.quiet_enabled &&
            !urgent &&
            inQuietHours(
                minuteOfDay,
                options.quiet_start,
                options.quiet_end
            )
        ) {
            return { allowed: false, reason: "sessiz_saat" };
        }

        if (
            options.cooldown_enabled &&
            options.cooldown_minutes > 0 &&
            (lastNotifiedMs || 0) > 0 &&
            !urgent
        ) {
            const elapsed = (nowMs || 0) - lastNotifiedMs;

            if (elapsed < options.cooldown_minutes * 60000) {
                return { allowed: false, reason: "coin_araligi" };
            }
        }

        return { allowed: true, reason: "" };
    }

    root.SBNotify = {
        DAY_MINUTES: DAY_MINUTES,
        URGENT_TYPES: URGENT_TYPES,
        defaults: defaults,
        normalize: normalize,
        inQuietHours: inQuietHours,
        allows: allows,
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
