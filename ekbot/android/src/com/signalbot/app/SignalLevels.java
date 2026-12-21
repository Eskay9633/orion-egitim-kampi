package com.signalbot.app;

/**
 * Sinyal seviyesi kararı.
 *
 * Aynı kural üç yerde çalışır: `signals/journal.py`,
 * `web/engine/journal.js` ve burası. Arka plan taraması uygulama
 * kapalıyken çalıştığı için motorun kendisine erişemez; karar
 * veren satırlar bu yüzden kopyalanmıştır.
 *
 * Kopyanın sapmaması için sınıf Android'e bağlı değildir ve
 * `tests/test_signal_levels.py` içinde Python motoruyla aynı
 * girdilerle karşılaştırılır.
 */
public final class SignalLevels {

    /** Hedefe de geçersizlemeye de değilmedi. */
    public static final String NONE = "";

    /** Hedef bölgesi görüldü. */
    public static final String TARGET = "target";

    /** Senaryo sınırı kırıldı. */
    public static final String INVALIDATION = "invalidation";

    private SignalLevels() {
    }

    /**
     * Bir sinyalin şu anki durumunu söyler.
     *
     * Geçersizleme önce bakılır: tek fiyatla ikisine birden
     * değildiyse hangisinin önce olduğu bilinemez, temkinli
     * taraf kazanır.
     *
     * @param up          sinyal yukarı yönlü mü
     * @param price       anlık fiyat
     * @param target      hedef bölgesinin fiyatı
     * @param invalidation senaryonun bozulduğu fiyat
     * @param now         şimdiki zaman (ms)
     * @param deadline    vade bitişi (ms), 0 ise sınırsız
     */
    public static String verdict(
        boolean up,
        double price,
        double target,
        double invalidation,
        long now,
        long deadline
    ) {
        // Süresi dolmuş kayıt uyarı üretmez; ölçümü defter yapar.
        if (deadline > 0 && now > deadline) {
            return NONE;
        }

        if (price <= 0) {
            return NONE;
        }

        boolean brokeInvalidation = up
            ? price <= invalidation
            : price >= invalidation;

        if (brokeInvalidation) {
            return INVALIDATION;
        }

        boolean reachedTarget = up
            ? price >= target
            : price <= target;

        if (reachedTarget) {
            return TARGET;
        }

        return NONE;
    }
}
