package com.signalbot.app;

/**
 * Bildirim kısıtları — signals/notify.py ve web/engine/notify.js
 * ile aynı karar.
 *
 * Arka plan taraması motora erişemediği için kural burada bir kez
 * daha yazılmıştır; sapma olmasın diye tests/test_notify_policy.py
 * üç kopyayı aynı girdilerle karşılaştırır.
 *
 * Saat ölçüsü cihazın **yerel** saatidir, borsanın değil: "gece
 * 03:00" kullanıcının gecesidir.
 */
public final class NotifyPolicy {

    public static final int DAY_MINUTES = 24 * 60;

    public static final String ALLOWED = "";
    public static final String QUIET = "sessiz_saat";
    public static final String COOLDOWN = "coin_araligi";
    public static final String NOT_FAVORITE = "favori_degil";

    private NotifyPolicy() {
    }

    /** Geçersizleme bildirimi sessiz saatleri deler. */
    public static boolean urgent(String type) {
        return "invalidation".equals(type);
    }

    /**
     * Gece yarısını aşan aralık da doğru okunmalı: 23:00–07:00
     * gün numarasında geriye sarar ve basit bir aralık
     * karşılaştırması bunu kaçırır.
     */
    public static boolean inQuietHours(
        int minuteOfDay,
        int start,
        int end
    ) {
        int minute = ((minuteOfDay % DAY_MINUTES) + DAY_MINUTES)
            % DAY_MINUTES;

        if (start == end) {
            return false;
        }

        if (start < end) {
            return minute >= start && minute < end;
        }

        return minute >= start || minute < end;
    }

    /**
     * Bildirilsin mi? Engellendiyse gerekçe kodu, izin verildiyse
     * boş dize döner.
     */
    public static String decide(
        String type,
        boolean quietEnabled,
        int quietStart,
        int quietEnd,
        boolean cooldownEnabled,
        int cooldownMinutes,
        boolean favoritesOnly,
        int minuteOfDay,
        long lastNotifiedMs,
        long nowMs,
        boolean isFavorite
    ) {
        boolean isUrgent = urgent(type);

        if (favoritesOnly && !isFavorite && !isUrgent) {
            return NOT_FAVORITE;
        }

        if (
            quietEnabled
                && !isUrgent
                && inQuietHours(minuteOfDay, quietStart, quietEnd)
        ) {
            return QUIET;
        }

        if (
            cooldownEnabled
                && cooldownMinutes > 0
                && lastNotifiedMs > 0
                && !isUrgent
        ) {
            long elapsed = nowMs - lastNotifiedMs;

            if (elapsed < cooldownMinutes * 60_000L) {
                return COOLDOWN;
            }
        }

        return ALLOWED;
    }
}
