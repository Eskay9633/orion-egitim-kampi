/* Uygulamanın saati — borsanınki.

   Cihazın saati yanlış olabilir; telefon saatleri dakikalarca
   kayabilir. Analiz mum zaman damgalarıyla çalışır ve o damgalar
   borsa saatindedir. İkisi karışırsa:

   - Saat ileriyse oluşmakta olan mum "kapanmış" sayılır ve
     analiz yarım mumla yapılır.
   - Saat geriyse taze veri "eski" görünür ve kural K1 boşuna
     sinyal keser.
   - Sinyal defterindeki vade ve geçersizleme zamanları mum
     zamanlarıyla karşılaştırıldığı için sonuç yanlış ölçülür.

   Bu yüzden zaman damgası üreten her yer buradan okur. Cihaz
   saati yalnızca süre ölçmek için kullanılır (şu istek kaç ms
   sürdü gibi); orada sapmanın önemi yoktur.

   Bu dosya `market/clock.py` ile aynı davranışı verir. */

(function (root) {
    "use strict";

    const state = {
        skew_ms: 0,
        synced_at: 0,
        measured: false,
        error: "",
        latency_ms: 0,
    };

    /** Cihazın saati. Yalnızca sapmayı ölçmek için kullanılır. */
    function deviceNowMs() {
        return Date.now();
    }

    /** Borsa saatine göre şimdiki zaman (ms). */
    function nowMs() {
        return deviceNowMs() + (state.measured ? state.skew_ms : 0);
    }

    function status() {
        return Object.assign({}, state);
    }

    function needsSync(intervalSeconds) {
        return deviceNowMs() - state.synced_at >= intervalSeconds * 1000;
    }

    /**
     * Ölçümü kaydeder.
     *
     * Gidiş-dönüş süresinin yarısı yol payı sayılır: borsanın
     * verdiği an, isteğin ortasına denk gelir.
     */
    function apply(serverMs, startedMs, finishedMs) {
        const middle = (startedMs + finishedMs) / 2;

        state.skew_ms = Math.round(Number(serverMs) - middle);
        state.synced_at = deviceNowMs();
        state.measured = true;
        state.error = "";
        state.latency_ms = finishedMs - startedMs;

        return status();
    }

    /**
     * Ölçüm yapılamadı.
     *
     * Önceki sapma korunur; hiç ölçülmemişse sıfır kalır.
     * Yeniden denemek için bekleme süresi yine de başlatılır ki
     * her istekte ağ yoklanmasın.
     */
    function markFailure(error) {
        state.synced_at = deviceNowMs();
        state.error = String(error);

        return status();
    }

    /** Testler için başlangıç durumuna döner. */
    function reset() {
        state.skew_ms = 0;
        state.synced_at = 0;
        state.measured = false;
        state.error = "";
        state.latency_ms = 0;
    }

    root.SBClock = {
        deviceNowMs: deviceNowMs,
        nowMs: nowMs,
        status: status,
        needsSync: needsSync,
        apply: apply,
        markFailure: markFailure,
        reset: reset,
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
