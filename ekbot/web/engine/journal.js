/* Sinyal defteri ve isabet ölçümü.

   Bot tahmin üretir; defter bu tahminin ne olduğunu yazar ve
   sonradan gerçekleşen fiyatla karşılaştırır:

     tuttu    -> hedef bölgesine, senaryo sınırından önce değdi
     tutmadı  -> önce senaryo sınırına değdi
     süresi doldu -> vade bitti, ikisi de olmadı

   Böylece "bot ne kadar isabetli" sorusu tahmine değil ölçüme
   dayanır. Olasılık kovaları ile gerçekleşen oran karşılaştırılır
   (kalibrasyon); model yapay zekâ değil, sayım ve oran. */

(function (root) {
    "use strict";

    const fixed = root.SBFormat.fixed;
    const roundTo = root.SBFormat.roundTo;
    const signalPrice = root.SBFormat.signalPrice;

    const STORAGE_KEY = "signalbot.journal";

    // Eşikler iki motorda da yapılandırmadan okunur.
    const maxEntries = () => root.SBConfig.journalMaxEntries;
    const maxEvaluations = () => root.SBConfig.journalMaxEvaluations;

    const OPEN = "open";
    const HIT = "hit";
    const MISS = "miss";
    const EXPIRED = "expired";

    /* Ölçüm kuralının sürümü.

       Vade sonrası temas artık sayılmıyor (bkz. resolve). Eski
       kuralla kapanmış kayıtlar silinmez; rule_version ile
       işaretlenir ve yeterli mum geçmişi bulunabilirse yeniden
       ölçülür. Bulunamazsa kayıt "doğrulanamadı" diye durur.
       signals/journal.py -> RULE_VERSION */
    const RULE_VERSION = 2;

    // Sonucun **nedeni**; signals/journal.py ile aynı kodlar.
    const REASON_TARGET = "hedef";
    const REASON_INVALIDATION = "stop";
    const REASON_BOTH = "ayni_mum";
    const REASON_DEADLINE = "vade";
    const REASON_DEADLINE_NO_DATA = "vade_veri_yok";
    const REASON_DEADLINE_BOUNDARY = "vade_siniri";
    const REASON_LEGACY_UNVERIFIED = "eski_kural_dogrulanamadi";

    function load() {
        try {
            const raw = localStorage.getItem(STORAGE_KEY);
            const parsed = raw ? JSON.parse(raw) : [];

            return Array.isArray(parsed) ? parsed : [];
        } catch (error) {
            return [];
        }
    }

    function save(entries) {
        try {
            localStorage.setItem(
                STORAGE_KEY,
                JSON.stringify(entries.slice(-maxEntries()))
            );
        } catch (error) {
            /* depolama kapalı ya da dolu olabilir */
        }
    }

    function intervalMs(interval) {
        const minutes =
            (root.SBConfig.intervalMinutes[interval] || 15) * 60000;

        return minutes;
    }

    /**
     * Bir analiz sonucundan kayıt üretir.
     *
     * Aynı coin ve vade için açık kayıt varsa yenisi yazılmaz;
     * kullanıcı ekranı her açtığında defter şişmesin.
     *
     * `at` verilmezse şimdiki zaman kullanılır.
     */
    function record(detail, at) {
        if (!detail || !detail.forecast) return [];

        const entries = load();
        const created = [];

        // Zaman dışarıdan verilebilir: iki motor aynı girdiyle
        // sınanabilsin diye. Verilmezse borsa saati okunur —
        // cihaz saati değil: kayıt zamanı mum zamanlarıyla
        // karşılaştırılacak.
        const now = at || root.SBClock.nowMs();

        root.SBConfig.horizonOrder.forEach((key) => {
            const horizon = detail.forecast.horizons[key];

            if (!horizon || horizon.error) return;

            const targets = horizon.primary_targets;

            if (!targets || !targets.length) return;

            const isOpen = entries.some(
                (entry) =>
                    entry.status === OPEN &&
                    entry.symbol === detail.symbol &&
                    entry.horizon === key
            );

            if (isOpen) return;

            const target = targets[0];

            /* Giriş bölgesi kayda da girer: defter şimdiye kadar
               yalnızca "tuttu" diyordu, hangi fiyattan girilseydi
               tutacağı yazmıyordu. Sonucu sağlaması olmayan bir
               karne, karne değildir. */
            const zone = horizon.entry_zone || {};

            const entry = {
                id: detail.symbol + ":" + key + ":" + now,
                symbol: detail.symbol,
                base_asset: detail.base_asset,
                horizon: key,
                horizon_title: horizon.title,
                interval: horizon.interval,
                direction: horizon.primary_direction,
                price: horizon.price,
                target: target.price,
                target_zone_low: target.zone_low,
                target_zone_high: target.zone_high,
                entry_low: zone.low || 0,
                entry_high: zone.high || 0,
                probability: target.probability,
                confidence: horizon.confidence,
                invalidation: horizon.invalidation.price,
                rule_action: detail.rules
                    ? detail.rules.verdict.action
                    : "",
                rule_score: detail.rules ? detail.rules.score : 0,
                created_at: now,
                deadline:
                    now +
                    intervalMs(horizon.interval) *
                        horizon.horizon_candles,
                status: OPEN,
                resolved_at: 0,
                outcome_price: 0,
                // Sonucun nedeni ve kanıtlanabilirliği kayda
                // girer; ekran "tutmadı" derken neyin
                // kapattığını da söyler.
                outcome_reason: "",
                outcome_unproven: false,
                // Hangi ölçüm kuralıyla kapandığı kayda yazılır.
                rule_version: RULE_VERSION,
                entered: false,
                notified_at: 0,
                checked_at: 0,
            };

            entries.push(entry);
            created.push(entry);
        });

        if (created.length) save(entries);

        return created;
    }

    /**
     * Açık kayıtları gerçekleşen mumlarla kapatır.
     *
     * fetchCandles(symbol, interval, limit) -> mum listesi
     */
    async function evaluate(fetchCandles) {
        const entries = load();

        // Vade ve geçersizleme mum zamanlarıyla ölçülür; saat
        // borsadan okunmalı.
        const now = root.SBClock.nowMs();

        // Ölçüm saate değil mum kapanışına bağlıdır: yeni bir mum
        // kapanmadan sonuç değişemez. Kayda en son ne zaman
        // bakıldığı tutulur ve o mumun süresi dolmadan yeniden
        // sorulmaz — yoksa bir günlük vadeli sinyal her tarama
        // turunda boşuna indirilir.
        const pending = entries
            .filter((entry) => entry.status === OPEN)
            .filter(
                (entry) =>
                    now -
                        Math.max(
                            entry.created_at,
                            entry.checked_at || 0
                        ) >=
                    intervalMs(entry.interval)
            )
            .sort((a, b) => a.created_at - b.created_at)
            .slice(0, maxEvaluations());

        /* Eski ölçüm kuralıyla kapanmış kayıtlar da sıraya girer.

           resolve artık vade sonrasındaki temasi saymıyor; o
           kuraldan önce kapanmış kayıtlar yanlış sonuç taşıyor
           olabilir. Kayıt **silinmez**: yeterli mum geçmişi
           bulunabilirse yeniden ölçülür, bulunamazsa
           "doğrulanamadı" diye işaretlenir. Her kayıt en fazla
           bir kez yeniden ölçülür (rule_version yazılır), yoksa
           tur sonsuza kadar aynı kayıtları indirirdi. */
        const stale = entries
            .filter(
                (entry) =>
                    entry.status !== OPEN &&
                    (entry.rule_version || 1) < RULE_VERSION
            )
            .sort((a, b) => b.created_at - a.created_at)
            .slice(0, Math.max(0, maxEvaluations() - pending.length));

        if (!pending.length && !stale.length) {
            return { evaluated: 0, closed: 0, rechecked: 0 };
        }

        let closed = 0;
        let rechecked = 0;

        for (const entry of stale) {
            let candles;

            try {
                const span = Math.ceil(
                    (entry.deadline - entry.created_at) /
                        intervalMs(entry.interval)
                );

                candles = await fetchCandles(
                    entry.symbol,
                    entry.interval,
                    Math.min(Math.max(span + 5, 30), 500)
                );
            } catch (error) {
                // Bakılamadı: kayıt eski kalır, sıradaki turda
                // yeniden denenir.
                continue;
            }

            rechecked += 1;
            entry.rule_version = RULE_VERSION;

            /* Geçmiş yeterli mi? İlk mum tahminin doğduğu andan
               sonra başlıyorsa aradaki hareketi görmüyoruz
               demektir; eldeki veri sonucu kanıtlamaz. */
            if (!coversWindow(entry, candles)) {
                entry.outcome_unproven = true;
                entry.outcome_reason = REASON_LEGACY_UNVERIFIED;

                continue;
            }

            const outcome = resolve(entry, candles, now);

            if (outcome.status === OPEN) {
                // Vadesi dolmuş bir kayıt açığa dönmez;
                // beklenmedik durum sessizce işaretlenir.
                entry.outcome_unproven = true;
                entry.outcome_reason = REASON_LEGACY_UNVERIFIED;

                continue;
            }

            entry.status = outcome.status;
            entry.resolved_at = outcome.at;
            entry.outcome_price = outcome.price;
            entry.outcome_reason = outcome.reason;
            entry.outcome_unproven = outcome.unproven;
        }

        for (const entry of pending) {
            let candles;

            try {
                const span = Math.ceil(
                    (now - entry.created_at) / intervalMs(entry.interval)
                );

                candles = await fetchCandles(
                    entry.symbol,
                    entry.interval,
                    Math.min(Math.max(span + 5, 30), 500)
                );
            } catch (error) {
                // Bakılamadı: sıradaki turda yeniden denenir.
                continue;
            }

            entry.checked_at = now;

            const outcome = resolve(entry, candles, now);

            // Bölgeye değme bilgisi kayıt açıkken de güncellenir:
            // sonuç beklenirken kaybolmasın.
            /* Bir kez değdiyse bir daha silinmez. Kayıt
               yaşlandıkça çekilen mum penceresi giriş anını
               dışarıda bırakabilir; o zaman yeniden hesap
               "değmedi" der ve olmuş bir şey olmamış olurdu. */
            entry.entered = !!entry.entered || !!outcome.entered;

            if (outcome.status !== OPEN) {
                entry.status = outcome.status;
                entry.resolved_at = outcome.at;
                entry.outcome_price = outcome.price;
                entry.outcome_reason = outcome.reason;
                entry.outcome_unproven = outcome.unproven;
                entry.rule_version = RULE_VERSION;
                closed += 1;
            }
        }

        save(entries);

        return {
            evaluated: pending.length,
            closed: closed,
            rechecked: rechecked,
        };
    }

    /**
     * Bu işleme girilebilir miydi?
     *
     * İki yoldan biri yeter: sinyal doğduğu anda fiyat zaten
     * giriş bölgesindeydi (bölge fiyatın etrafına kurulur), ya da
     * sonrasındaki bir mum bölgeye uğradı.
     *
     * Okuma anında hesaplanır, kayda yazılan bayrağa mahkûm
     * değildir. Sebep: `evaluate` yalnızca **açık** kayıtlara
     * bakar; bir kayıt kapandıktan sonra bayrağı bir daha
     * güncellenmez. Bu düzeltme yazılmadan önce kapanmış
     * kayıtlar "girilemedi" diye donmuştu.
     */
    function wasEnterable(entry) {
        return !!entry.entered || priceInZone(entry);
    }

    /**
     * Kaydın üretildiği fiyat giriş bölgesinin içinde miydi?
     *
     * Tahmin değil kayıt: `price` ile `entry_low`/`entry_high`
     * kaydın kendisinde yazılıdır, sonradan yeniden hesaplanmaz.
     */
    function priceInZone(entry) {
        const low = entry.entry_low || 0;
        const high = entry.entry_high || 0;
        const price = entry.price || 0;

        if (high <= low || price <= 0) return false;

        return low <= price && price <= high;
    }

    /** Mum, giriş bölgesinin içine girdi mi? */
    function touchesEntry(entry, candle) {
        const low = entry.entry_low || 0;
        const high = entry.entry_high || 0;

        if (high <= low) return false;

        return candle.low <= high && candle.high >= low;
    }

    /* Eldeki mumlar tahminin aralığını baştan kapsıyor mu?

       Yeniden ölçüm ancak geçmiş yeterliyse yapılabilir. İlk mum
       tahminin doğduğu andan **sonra** başlıyorsa aradaki hareket
       görülmüyordur ve "hedefe değmedi" demek bir ölçüm değil,
       veri eksikliğidir.
       signals/journal.py -> covers_window */
    function coversWindow(entry, candles) {
        if (!candles || !candles.length) return false;

        const first = Math.min(
            ...candles.map((candle) => candle.open_time)
        );

        return (
            first <= entry.created_at + intervalMs(entry.interval || "")
        );
    }

    /* Mum, tahminin geçerli zaman aralığının **tamamen** içinde mi?

       İki sınır da dışarıda bırakılır ve ikisinin de sebebi
       aynı: OHLC bir mumun içindeki **olay sırasını
       kanıtlamaz**.

       Baştaki sınır: tahmin bir mumun ortasında doğar. Sondaki
       sınır: vade de bir mumun ortasında biter; vadeyi kesen
       mumun hedefe değmesi, vade dolmadan değdiğini göstermez.
       Eskiden bu mum — ve ondan sonraki bütün mumlar —
       sayılıyordu: vadesi çoktan dolmuş bir tahmin, günler sonra
       hedefe değdiği için "tuttu" yazılabiliyordu.
       signals/journal.py -> in_window */
    function inWindow(entry, candle) {
        return (
            candle.open_time >= entry.created_at &&
            candle.close_time <= entry.deadline
        );
    }

    /* Sonuçla birlikte **giriş bölgesine değildi mi** de döner.

       Fiyat bölgeye hiç uğramadan hedefe giderse tahmin doğrudur
       ama o işleme girilemezdi; ikisini ayırmayan bir karne,
       gerçekte alınamayan sinyalleri de başarı sayar.

       `unproven`, sonucun eldeki veriyle kanıtlanamadığını
       söyler: mum geçmişi eksik ya da olay tam vade sınırındaki
       muma düşüyor.
       signals/journal.py -> resolve */
    function resolve(entry, candles, now) {
        const supplied = (candles || []).filter(
            (candle) => candle.open_time >= entry.created_at
        );

        const relevant = supplied.filter((candle) =>
            inWindow(entry, candle)
        );

        // Vade sınırını kesen mum: içinde hedefe ya da stopa
        // değmiş olabilir ama vadeden önce mi sonra mı olduğu
        // bilinemez.
        const straddling = supplied.filter(
            (candle) =>
                candle.open_time <= entry.deadline &&
                candle.close_time > entry.deadline
        );

        const up = entry.direction === "up";

        const reached = (candle) =>
            up
                ? candle.high >= entry.target
                : candle.low <= entry.target;

        const broke = (candle) =>
            up
                ? candle.low <= entry.invalidation
                : candle.high >= entry.invalidation;

        /* Sinyal doğduğu an zaten girilebilirdi.

           Giriş bölgesi fiyatın **etrafına** kurulur
           (buildEntryZone): yukarı senaryoda fiyatın biraz
           altına, aşağı senaryoda biraz üstüne uzanır ama her
           iki durumda da fiyatı içine alır. */
        let entered = priceInZone(entry);

        const result = (status, at, price, reason, unproven) => ({
            status: status,
            at: at,
            price: price,
            entered: entered,
            reason: reason,
            unproven: !!unproven,
        });

        for (let index = 0; index < relevant.length; index += 1) {
            const candle = relevant[index];

            const reachedTarget = reached(candle);
            const brokeInvalidation = broke(candle);

            // Aynı mumda ikisi de olduysa, hangisinin önce olduğu
            // bilinemez; temkinli davranıp tutmadı sayılır.
            // Politika iki motorda da aynıdır ve nedeni kayda
            // yazılır.
            if (brokeInvalidation) {
                return result(
                    MISS,
                    candle.close_time,
                    entry.invalidation,
                    reachedTarget ? REASON_BOTH : REASON_INVALIDATION,
                    false
                );
            }

            if (reachedTarget) {
                // Hedefe değen mumda giriş de olmuş olabilir ama
                // sırası bilinemez: temkinli taraf "girilemedi".
                return result(
                    HIT,
                    candle.close_time,
                    entry.target,
                    REASON_TARGET,
                    false
                );
            }

            if (!entered && touchesEntry(entry, candle)) {
                entered = true;
            }
        }

        if (now > entry.deadline) {
            // Vade sınırındaki mum bir seviyeye değdiyse sonuç
            // eldeki veriyle kanıtlanamaz: işaretlenir.
            const boundary = straddling.some(
                (candle) => reached(candle) || broke(candle)
            );

            if (!relevant.length) {
                return result(
                    EXPIRED,
                    entry.deadline,
                    0,
                    REASON_DEADLINE_NO_DATA,
                    true
                );
            }

            return result(
                EXPIRED,
                entry.deadline,
                relevant[relevant.length - 1].close,
                boundary ? REASON_DEADLINE_BOUNDARY : REASON_DEADLINE,
                boundary
            );
        }

        return result(OPEN, 0, 0, "", false);
    }

    function bucketOf(probability) {
        if (probability >= 80) return "80-95";
        if (probability >= 65) return "65-80";
        if (probability >= 50) return "50-65";
        if (probability >= 35) return "35-50";

        return "0-35";
    }

    /** Ölçülen isabet: vade, yön ve olasılık kovası bazında. */
    /* Aynı anda üretilen kayıtları tek bir tahminde toplar.

       Bir coini analiz etmek üç kayıt üretir (kısa, orta, uzun).
       Üçü de aynı mumları, aynı yönü ve aynı hareketi okur;
       üçünü ayrı saymak bir doğru tahmini üç isabet gibi gösterir
       ve karneyi şişirir. Ölçüm birimi kayıt değil **tahmindir**:
       coin + üretim anı.

       Grup, kayıtlarının tamamı kapanınca sonuçlanır. Sonucu
       çoğunluk verir; berabere kalırsa tutmadı sayılır. */
    /* Botun "işte sinyal" dediği kural kararları. Diğerleri
       (BEKLE, UZAK DUR) tahmin değil, okumadır.

       Defter, kullanıcı bir coini her açtığında üç kayıt yazar —
       kurallar "BEKLE" dese bile. Karne bunları sinyalmiş gibi
       sayınca "botun isabeti" değil, "her ekrana bakışta ne
       olurdu" ölçülmüş olur.

       Kayıt atılmaz: veri değerlidir ve coin piyasasında veri
       beklemek en pahalı hatadır. Yalnızca ayrılır. */
    const SIGNAL_ACTIONS = ["ALIM İZLENEBİLİR", "SATIŞ BASKISI"];

    function isSignal(entry) {
        return SIGNAL_ACTIONS.indexOf(entry.rule_action || "") !== -1;
    }

    /* Oranın gerçekte nerede olabileceği (%95 Wilson aralığı).

       Bir tahminden çıkan "%100" karneyi olduğundan iyi gösterir
       — ama oranı saklamak da doğru değil: çok değişkenli bir
       piyasada veri birikmesini beklemek en pahalı hatadır,
       karar o arada verilir. Çözüm beklemek değil, belirsizliği
       yazmak: 1/1 için oran %100 ama aralık %21–%100'dür. */
    function wilsonInterval(hits, total) {
        if (total <= 0) return [0, 100];

        const z = 1.96;
        const phat = hits / total;

        const denominator = 1 + (z * z) / total;
        const center = (phat + (z * z) / (2 * total)) / denominator;

        const spread =
            (z *
                Math.sqrt(
                    (phat * (1 - phat)) / total +
                        (z * z) / (4 * total * total)
                )) /
            denominator;

        return [
            root.SBFormat.roundTo(Math.max(0, center - spread) * 100, 1),
            root.SBFormat.roundTo(Math.min(1, center + spread) * 100, 1),
        ];
    }

    /* Bir kaydın yüzde getirisi.

       Ölçü giriş bölgesinin **ortasıdır**: bölgenin en iyi
       ucundan ölçmek karneyi kendi lehine çevirirdi.
       signals/journal.py -> record_return */
    function recordReturn(entry) {
        const exitPrice = entry.outcome_price || 0;

        if (exitPrice <= 0) return null;

        const low = entry.entry_low || 0;
        const high = entry.entry_high || 0;

        const mid = high > low ? (low + high) / 2 : entry.price || 0;

        if (mid <= 0) return null;

        const change = ((exitPrice - mid) / mid) * 100;

        return entry.direction === "up" ? change : -change;
    }

    function mean(values) {
        if (!values.length) return 0;

        return (
            values.reduce((total, value) => total + value, 0) /
            values.length
        );
    }

    /* Varsayımsal ortalama getiri ve belirsizliği.

       İsabet oranı tek başına yanıltır: %42 tutturan bir bot,
       ödülü riskinden büyükse kazandırır.

       Getirisi ölçülemeyen tahmin **sıfır sayılmaz**, dışarıda
       bırakılır; kapsam `count` ile `total` farkından okunur.

       Bölüşüm üç parçalıdır — artı, eksi ve **tam sıfır**.
       Sıfırlar kendi payında durur ve ortalamaya sıfır katkı
       verir, böylece özdeşlik kesindir:

           ortalama = artı payı × artı ortalaması
                    + eksi payı × eksi ortalaması

       Sayılar burada **yuvarlanmaz**; oranlar adetlerden
       okunsun diye wins/losses/zeros da döner.

       Aralık **en az iki örnek** ister. Tek örnekte standart
       hata tanımsızdır; eskiden sıfır kabul ediliyor,
       low == high == ortalama çıkıyor ve tek bir kayıt kesinlik
       iddiasına dönüşüyordu.
       signals/journal.py -> expectancy */
    function expectancy(signals) {
        const values = signals
            .map((signal) => signal.return_percent)
            .filter((value) => value !== null && value !== undefined);

        const empty = {
            count: 0,
            total: signals.length,
            average: null,
            low: null,
            high: null,
            wins: 0,
            losses: 0,
            zeros: 0,
            win_rate: null,
            loss_rate: null,
            zero_rate: null,
            average_win: null,
            average_loss: null,
            sign_clear: false,
        };

        if (!values.length) return empty;

        const average = mean(values);

        const wins = values.filter((value) => value > 0);
        const losses = values.filter((value) => value < 0);
        const zeros = values.filter((value) => value === 0);

        let low = null;
        let high = null;
        let signClear = false;

        // Aralık iki örnekten önce kurulamaz.
        if (values.length > 1) {
            const variance =
                values.reduce(
                    (total, value) =>
                        total + Math.pow(value - average, 2),
                    0
                ) /
                (values.length - 1);

            const error = Math.sqrt(variance / values.length);

            low = average - 1.96 * error;
            high = average + 1.96 * error;

            // Aralık sıfırın bir tarafına düşmediyse işaret bile
            // ayrışmamıştır; renk ancak o zaman verilir.
            signClear = low > 0 || high < 0;
        }

        const total = values.length;

        return {
            count: total,
            // Kapsam: kaç tahminin getirisi ölçülebildi.
            total: signals.length,
            average: average,
            low: low,
            high: high,
            wins: wins.length,
            losses: losses.length,
            zeros: zeros.length,
            /* Bölüşüm **getirinin işaretine** göredir, kaydın
               "tuttu / tutmadı" durumuna göre değil. */
            win_rate: (wins.length / total) * 100,
            loss_rate: (losses.length / total) * 100,
            zero_rate: (zeros.length / total) * 100,
            average_win: wins.length ? mean(wins) : null,
            average_loss: losses.length ? mean(losses) : null,
            sign_clear: signClear,
        };
    }

    /* Aynı anda üretilen kayıtları tek bir tahminde toplar.

       Grup, kayıtlarının tamamı kapanınca sonuçlanır. Sonucu
       **çoğunluk** verir; berabere kalırsa tutmadı sayılır. Bu
       yüzden grup sonucu tek bir vadenin hedef başarısı
       **değildir**; tek vadenin oranı için defter o vadeye
       süzülür.

       Gruplar **tam veri** üzerinden kurulmalıdır: kırpılmış bir
       listede grubun üçüncü kaydı dışarıda kalır ve kalan ikisi
       kapalıysa grup yanlışlıkla "sonuçlandı" sayılır.
       signals/journal.py -> group_signals */
    /* Bir kaydın sonucunun **ne kadar kanıtlanmış** olduğu.

       VERIFIED  — güncel ölçüm kuralıyla, yeterli mumla ölçüldü.
       LEGACY    — eski ölçüm kuralıyla kapanmış; yeterli mum
                   geçmişi bulundukça yeniden ölçülecek.
       UNPROVEN  — sonucu eldeki mum verisiyle kanıtlanamıyor.

       Üçünü tek bir "kapandı" kovasına atmak, ölçülemeyen bir
       sonucu ölçülmüş gibi gösterir. Kayıt silinmez; ayrı
       süzgeçte erişilebilir kalır ama doğrulanmış oranın
       paydasına girmez.

       signals/journal.py -> VERIFIED / LEGACY / UNPROVEN */
    const VERIFIED = "verified";
    const LEGACY = "legacy";
    const UNPROVEN = "unproven";

    const VERIFICATION_ORDER = { verified: 0, legacy: 1, unproven: 2 };

    function verificationOf(entry) {
        if (entry.outcome_unproven) return UNPROVEN;

        if ((entry.rule_version || 1) < RULE_VERSION) return LEGACY;

        return VERIFIED;
    }

    /* Grubun doğrulama durumu: en kötü kaydınki.

       Bir tahminin üç vadesinden biri doğrulanamıyorsa tahmin
       "doğrulandı" sayılamaz. Doğrulanamayan vadeyi atıp kalan
       ikisinden sonuç üretmek, ölçülemeyeni ölçülmüş
       göstermektir. */
    function groupVerification(closed) {
        if (!closed.length) return VERIFIED;

        return closed.reduce((worst, item) => {
            const name = verificationOf(item);

            return VERIFICATION_ORDER[name] > VERIFICATION_ORDER[worst]
                ? name
                : worst;
        }, VERIFIED);
    }

    function groupSignals(entries) {
        const groups = {};

        entries.forEach((entry) => {
            const key = entry.symbol + ":" + entry.created_at;

            if (!groups[key]) groups[key] = [];

            groups[key].push(entry);
        });

        return Object.keys(groups).map((key) => {
            const group = groups[key];

            const closed = group.filter(
                (item) => item.status !== OPEN
            );

            const horizons = [];

            group.forEach((item) => {
                const name = item.horizon || "";

                if (horizons.indexOf(name) < 0) horizons.push(name);
            });

            horizons.sort();

            const base = {
                key: key,
                symbol: group[0].symbol,
                base_asset: group[0].base_asset || "",
                created_at: group[0].created_at,
                records: group.length,
                records_closed: closed.length,
                // Ayrıntı panelini açabilmek için kimlikler.
                ids: group.map((item) => item.id || ""),
                entered: group.some((item) => wasEnterable(item)),
                signal: group.some((item) => isSignal(item)),
                // Sonucu kanıtlanamayan kayıt varsa tahmin de
                // işaretli kalır.
                unproven: group.some((item) => !!item.outcome_unproven),
                // Üç durumlu doğrulama: karma grup sessizce
                // küçültülmez, durumu açıkça yazılır.
                verification: groupVerification(closed),
                horizons: horizons,
            };

            if (closed.length < group.length) {
                return Object.assign(base, {
                    status: OPEN,
                    resolved_at: 0,
                    return_percent: null,
                });
            }

            /* Tahminin getirisi kayıtlarının ortalamasıdır: üç
               vade aynı okumadan doğar, üçüne birden girmek tek
               karardır. */
            const returns = closed
                .map(recordReturn)
                .filter((value) => value !== null);

            base.return_percent = returns.length ? mean(returns) : null;

            base.resolved_at = closed.reduce(
                (latest, item) =>
                    Math.max(latest, item.resolved_at || 0),
                0
            );

            const hits = closed.filter(
                (item) => item.status === HIT
            ).length;

            const expired = closed.filter(
                (item) => item.status === EXPIRED
            ).length;

            let status = MISS;

            if (hits * 2 > closed.length) {
                status = HIT;
            } else if (expired === closed.length) {
                status = EXPIRED;
            }

            return Object.assign(base, { status: status });
        });
    }

    /* Karne. Liste verilmezse defterin tamamı ölçülür.

       Ekran süzgeç uyguladığında (vade, kapsam) kartlar,
       grafikler ve listeler **aynı** alt kümeden çizilmelidir;
       o yüzden alt küme dışarıdan verilebilir.
       signals/journal.py -> stats(entries) */
    function stats(list) {
        const entries = list || load();

        const closedAll = entries.filter(
            (entry) => entry.status !== OPEN
        );

        /* Kayıt düzeyinde de ölçü **doğrulanmış** olandır:
           vadeye göre tablo ve kalibrasyon da buradan beslenir,
           yoksa ekranın bir yeri doğrulanmış kümeyi, başka bir
           yeri ham kümeyi sayar ve iki sayı birbirini tutmaz. */
        const closed = closedAll.filter(
            (entry) => verificationOf(entry) === VERIFIED
        );

        const hits = closed.filter((entry) => entry.status === HIT);

        // Karnenin başlığı tahmin başınadır, kayıt başına değil.
        const signals = groupSignals(entries);

        const signalsClosedAll = signals.filter(
            (signal) => signal.status !== OPEN
        );

        /* Ana isabet ve getiri **yalnızca doğrulanmış**
           tahminlerden çıkar. Doğrulanamayan bir kaydı "tutmadı"
           saymak da, sıfır getirili saymak da, açık kayda
           çevirmek de aynı hatanın üç ayrı hâlidir. */
        const signalsClosed = signalsClosedAll.filter(
            (signal) => (signal.verification || VERIFIED) === VERIFIED
        );

        const signalsPending = signalsClosedAll.filter(
            (signal) => signal.verification === LEGACY
        );

        const signalsUnproven = signalsClosedAll.filter(
            (signal) => signal.verification === UNPROVEN
        );

        const signalHits = signalsClosed.filter(
            (signal) => signal.status === HIT
        );

        // Gerçekten alınabilir sinyaller: fiyat giriş bölgesine
        // uğramadan hedefe gittiyse tahmin doğrudur ama o işleme
        // girilemezdi.
        const entered = signalsClosed.filter(
            (signal) => signal.entered
        );

        const enteredHits = entered.filter(
            (signal) => signal.status === HIT
        );

        const flagged = signalsClosed.filter((signal) => signal.signal);

        const flaggedHits = flagged.filter(
            (signal) => signal.status === HIT
        );

        const summary = {
            total: entries.length,
            expectancy: expectancy(signalsClosed),
            open: entries.length - closedAll.length,
            closed: closed.length,
            // Kapanmış ama henüz doğrulanmamış kayıtlar da
            // sayılır: toplam açıklanabilir kalmalı.
            resolved_all: closedAll.length,
            hits: hits.length,
            misses: closed.filter((entry) => entry.status === MISS).length,
            expired: closed.filter(
                (entry) => entry.status === EXPIRED
            ).length,
            hit_rate: closed.length
                ? (hits.length / closed.length) * 100
                : null,
            signals: {
                total: signals.length,
                // Açık = hiç kapanmamış. Doğrulanmayı
                // bekleyenler açık değildir.
                open: signals.length - signalsClosedAll.length,
                closed: signalsClosed.length,

                // Doğrulama kovaları: toplam sayım bu üçüyle
                // açıklanabilir olmalı.
                resolved_all: signalsClosedAll.length,
                pending: signalsPending.length,
                unproven_signals: signalsUnproven.length,
                hits: signalHits.length,
                misses: signalsClosed.filter(
                    (signal) => signal.status === MISS
                ).length,
                expired: signalsClosed.filter(
                    (signal) => signal.status === EXPIRED
                ).length,
                hit_rate: signalsClosed.length
                    ? (signalHits.length / signalsClosed.length) * 100
                    : null,

                // Oran beklemeden gösterilir; ne kadar güvenilir
                // olduğu yanında durur.
                hit_low: wilsonInterval(
                    signalHits.length,
                    signalsClosed.length
                )[0],
                hit_high: wilsonInterval(
                    signalHits.length,
                    signalsClosed.length
                )[1],
                entered: entered.length,
                entered_hits: enteredHits.length,
                entered_rate: entered.length
                    ? (enteredHits.length / entered.length) * 100
                    : null,

                // Botun "işte sinyal" dediği tahminler ayrı.
                flagged: flagged.length,
                flagged_hits: flaggedHits.length,
                flagged_rate: flagged.length
                    ? (flaggedHits.length / flagged.length) * 100
                    : null,
            },
            horizons: {},
            buckets: {},

            /* Sonucu eldeki mumlarla kanıtlanamayan ve eski
               ölçüm kuralıyla kapanmış kayıtlar ayrıca sayılır:
               ekran bunları "ölçüldü" diye göstermemeli. */
            unproven: closedAll.filter(
                (entry) => verificationOf(entry) === UNPROVEN
            ).length,
            legacy: closedAll.filter(
                (entry) => verificationOf(entry) === LEGACY
            ).length,

            /* Zaman şeridi **tam veri** üzerinden gruplanır,
               sonra kesilir. Tersi — önce kayıtları kesip sonra
               gruplamak — eksik üçlü gruplar üretiyordu: grubun
               üçüncü kaydı kırpılmanın dışında kalınca kalan
               ikisi kapalı sayılıyor ve henüz açık bir tahmin
               şeritte "tuttu" diye görünebiliyordu. Sıralama
               gerçek kronolojidir; açık kayıtlar sona taşınmaz. */
            timeline: signals
                .slice()
                .sort((a, b) => a.created_at - b.created_at)
                .slice(-root.SBConfig.journalTimeline),

            /* Kayıt listesi. Zaman şeridi artık buradan
               üretilmiyor. */
            recent: entries
                .slice()
                .sort((a, b) => b.created_at - a.created_at)
                .slice(0, root.SBConfig.journalRecent),
        };

        root.SBConfig.horizonOrder.forEach((key) => {
            const group = closed.filter(
                (entry) => entry.horizon === key
            );

            const groupHits = group.filter(
                (entry) => entry.status === HIT
            );

            summary.horizons[key] = {
                closed: group.length,
                hits: groupHits.length,
                hit_rate: group.length
                    ? (groupHits.length / group.length) * 100
                    : null,
            };
        });

        /* Kalibrasyon: botun dediği ile gerçekleşen aynı şey mi?

           İsabet oranı "kaçı tuttu" der; kalibrasyon "bot %76
           dediğinde gerçekten 100'de 76'sı mı tutuyor" der.
           İkisi ayrıdır: her tahmine %90 yazıp %60 tutturan bir
           bot iyi bir isabet oranı gösterebilir, ama ağzından
           çıkan sayı yalandır.

           Kova birimi kayıttır, çünkü olasılığı söyleyen
           kayıttır. Ama aralık kayıt sayısına göre hesaplanamaz;
           aynı anda üretilen kayıtlar bağımsız değildir ve
           aralığı olduğundan dar gösterir. Aralık, kovaya düşen
           farklı tahmin sayısıyla hesaplanır. */
        const bucketKeys = {};
        const bucketHitKeys = {};

        closed.forEach((entry) => {
            const bucket = bucketOf(entry.probability || 0);

            if (!summary.buckets[bucket]) {
                summary.buckets[bucket] = {
                    closed: 0,
                    hits: 0,
                    predicted_total: 0,
                };

                bucketKeys[bucket] = {};
                bucketHitKeys[bucket] = {};
            }

            const target = summary.buckets[bucket];

            target.closed += 1;
            target.predicted_total += entry.probability || 0;

            const groupKey = entry.symbol + ":" + entry.created_at;

            bucketKeys[bucket][groupKey] = true;

            if (entry.status === HIT) {
                target.hits += 1;
                bucketHitKeys[bucket][groupKey] = true;
            }
        });

        Object.keys(summary.buckets).forEach((key) => {
            const bucket = summary.buckets[key];

            bucket.realized = (bucket.hits / bucket.closed) * 100;
            bucket.predicted = bucket.predicted_total / bucket.closed;

            // Etkin örneklem: kaç ayrı tahmin bu kovaya düştü.
            const groups = Object.keys(bucketKeys[key]).length;
            const groupHits = Object.keys(bucketHitKeys[key]).length;

            const band = wilsonInterval(groupHits, groups);

            bucket.groups = groups;
            bucket.low = band[0];
            bucket.high = band[1];

            /* Kova hangi tarafa sapıyor? Aralık botun dediği
               yüzdeyi kapsıyorsa bir şey söylemek için erken. */
            if (
                band[0] <= bucket.predicted &&
                bucket.predicted <= band[1]
            ) {
                bucket.verdict = "belirsiz";
            } else if (bucket.realized < bucket.predicted) {
                bucket.verdict = "iddialı";
            } else {
                bucket.verdict = "mütevazı";
            }
        });

        return summary;
    }

    /**
     * Bir coinde botun geçmişi.
     *
     * Odak ekranı yeni bir iddia gösterir ama o iddiayı
     * söyleyenin aynı coindeki geçmişini göstermez. Aynı bot
     * burada son yedi tahminin dördünü tutturduysa yeni tahmin
     * bir anlam taşır, yedide birini tutturduysa başka bir anlam
     * taşır.
     *
     * Ölçü birimi yine tahmindir; coin başına kayıt azdır,
     * aralık geniş çıkar ve öyle de görünür.
     */
    function symbolRecord(entries, symbol) {
        const mine = (entries || []).filter(
            (entry) => entry.symbol === symbol
        );

        const signals = groupSignals(mine);

        const closed = signals
            .filter((signal) => signal.status !== OPEN)
            .sort((a, b) => a.created_at - b.created_at);

        const hits = closed.filter(
            (signal) => signal.status === HIT
        );

        const entered = closed.filter((signal) => signal.entered);

        const band = wilsonInterval(hits.length, closed.length);

        /* Ortalama tutulma süresi: kapanmış kayıtların açık
           kaldığı süre. Kullanıcı "bu coinde tahmin ne kadar
           sürüyor" diye sorar; vade süresi değil, gerçekleşen
           süre yanıt verir. */
        const held = mine
            .filter(
                (entry) =>
                    entry.status !== OPEN &&
                    entry.resolved_at &&
                    entry.resolved_at > entry.created_at
            )
            .map((entry) => entry.resolved_at - entry.created_at);

        return {
            symbol: symbol,
            total: signals.length,
            open: signals.length - closed.length,
            closed: closed.length,
            hits: hits.length,
            misses: closed.filter(
                (signal) => signal.status === MISS
            ).length,
            hit_rate: closed.length
                ? (hits.length / closed.length) * 100
                : null,
            hit_low: band[0],
            hit_high: band[1],
            entered: entered.length,
            entered_hits: entered.filter(
                (signal) => signal.status === HIT
            ).length,
            average_hold_ms: held.length
                ? Math.round(
                      held.reduce((total, value) => total + value, 0) /
                          held.length
                  )
                : 0,
            // Son üç tahminin sonucu, eskiden yeniye.
            last: closed.slice(-3).map((signal) => signal.status),
        };
    }

    // Haber verilmiş kayıtlar; aynı sinyal iki kez bildirilmez.
    const notified = new Set();

    function clear() {
        save([]);
        notified.clear();
    }

    // ----------------------------------------------------------
    // Seviye uyarıları
    // ----------------------------------------------------------

    /**
     * Açık kayıtların izlenecek seviyeleri.
     *
     * Arka plan tarayıcısı tam analiz çalıştırmaz; yalnızca bu
     * seviyelerle anlık fiyatı karşılaştırır.
     */
    function openLevels(list) {
        const entries = list || load();

        return entries
            .filter((entry) => entry.status === OPEN)
            .map((entry) => ({
                id: entry.id,
                symbol: entry.symbol,
                base_asset: entry.base_asset,
                horizon: entry.horizon,
                horizon_title: entry.horizon_title,
                direction: entry.direction,
                target: entry.target,
                invalidation: entry.invalidation,
                deadline: entry.deadline,
                notified_at: entry.notified_at || 0,
            }));
    }

    /* Coin başına **tek** açık tahmin: listede gösterilecek olan.

       openLevels bildirim içindir ve her kaydı ayrı verir; burada
       amaç farklı — kullanıcı listeye bakarken "bu coinin sinyali
       var mı, nereden girilir, nereye gider" sorusunun tek
       satırlık yanıtını istiyor. Bir coinde üç vade birden açık
       olabileceği için en kısa vadeli seçilir: en yakın, en somut
       olan odur. Eşitlikte en yeni kayıt kazanır. */
    /**
     * Fiyatı şu anda giriş bölgesinin içinde olan coinler.
     *
     * Karnedeki "girilebilirdi" ölçüsü geçmişe bakar; bu ise
     * **şu ana** bakar: hangi coine bu dakika girilebilir. Liste
     * canlı fiyatla değişir — bölgeye giren düşer, çıkan kalkar.
     *
     * Yeni analiz başlatmaz, ağa çıkmaz.
     */
    function enterableNow(signals, prices) {
        const found = [];

        Object.keys(signals || {}).forEach((symbol) => {
            const signal = signals[symbol];
            const price = Number((prices || {})[symbol] || 0);

            const low = Number(signal.entry_low || 0);
            const high = Number(signal.entry_high || 0);

            if (!(price > 0) || high <= low) return;
            if (price < low || price > high) return;

            const invalidation = Number(signal.invalidation || 0);
            const up = signal.direction === "up";

            // Senaryosu bozulmuş bir tahmine girilmez.
            if (invalidation > 0) {
                if (up && price <= invalidation) return;
                if (!up && price >= invalidation) return;
            }

            /* Fiyatın bölge içindeki yeri (0 = ucuz kenar).
               Yukarı senaryoda bölgenin altı ucuz taraftır;
               aşağıda tersi. */
            const position = up
                ? (price - low) / (high - low)
                : (high - price) / (high - low);

            found.push({
                symbol: symbol,
                base_asset: signal.base_asset || "",
                direction: signal.direction || "",
                horizon: signal.horizon || "",
                horizon_title: signal.horizon_title || "",
                price: price,
                entry_low: low,
                entry_high: high,
                target: Number(signal.target || 0),
                invalidation: invalidation,
                position: Math.round(position * 10000) / 10000,
                created_at: signal.created_at || 0,
            });
        });

        // Ucuz taraftakiler önce: oran orada iyidir.
        found.sort((a, b) => a.position - b.position);

        return found;
    }

    function openSignals(list) {
        const entries = list || load();
        const order = {};

        root.SBConfig.horizonOrder.forEach((key, index) => {
            order[key] = index;
        });

        const best = {};

        entries.forEach((entry) => {
            if (entry.status !== OPEN) return;

            const current = best[entry.symbol];

            if (current) {
                const rank = order[entry.horizon];
                const rankCurrent = order[current.horizon];

                const now = rank === undefined ? 99 : rank;
                const was = rankCurrent === undefined ? 99 : rankCurrent;

                if (now > was) return;

                if (
                    now === was &&
                    entry.created_at <= current.created_at
                ) {
                    return;
                }
            }

            best[entry.symbol] = entry;
        });

        const signals = {};

        Object.keys(best).forEach((symbol) => {
            const entry = best[symbol];

            signals[symbol] = {
                symbol: symbol,
                base_asset: entry.base_asset || "",
                horizon: entry.horizon,
                horizon_title: entry.horizon_title || "",
                direction: entry.direction,
                price: entry.price || 0,
                entry_low: entry.entry_low || 0,
                entry_high: entry.entry_high || 0,
                target: entry.target,
                invalidation: entry.invalidation,
                probability: entry.probability || 0,
                confidence: entry.confidence || 0,
                created_at: entry.created_at,
                deadline: entry.deadline,
            };
        });

        return signals;
    }

    /**
     * Hedefe ya da geçersizlemeye değen sinyalleri uyarıya çevirir.
     *
     * Saf fonksiyon: ağa çıkmaz.
     *
     * Aynı sinyal için ikinci kez bildirim gönderilmez. Bunun izi
     * kaydın kendisinde (`notified_at`) tutulur, böylece uygulama
     * yeniden açılsa da uyarı tekrarlanmaz. `seen` ek bir kimlik
     * kümesidir: uygulama kapalıyken Android tarafının gönderdiği
     * bildirimler buradan geçer.
     *
     * Süresi dolmuş kayıt uyarı üretmez: ölçümü `resolve` yapar,
     * burada yalnızca "şu an değdi" durumu bildirilir.
     */
    function levelAlerts(levels, prices, now, seen) {
        const already = seen || new Set();
        const alerts = [];

        (levels || []).forEach((level) => {
            if (already.has(level.id) || level.notified_at) return;

            if (level.deadline && now > level.deadline) return;

            const price = (prices || {})[level.symbol] || 0;

            if (!price || price <= 0) return;

            const up = level.direction === "up";

            const reachedTarget = up
                ? price >= level.target
                : price <= level.target;

            const brokeInvalidation = up
                ? price <= level.invalidation
                : price >= level.invalidation;

            const asset = level.base_asset || level.symbol;
            const title = level.horizon_title || "";

            // Geçersizleme önce bakılır: temkinli taraf.
            if (brokeInvalidation) {
                alerts.push({
                    type: "invalidation",
                    symbol: level.symbol,
                    base_asset: asset,
                    tone: "danger",
                    entry_id: level.id,
                    title: asset + " senaryo bozuldu",
                    message:
                        title +
                        " sinyalinin geçersizleme seviyesi " +
                        signalPrice(level.invalidation) +
                        " kırıldı; fiyat " +
                        signalPrice(price) +
                        ".",
                    value: roundTo(price, 8),
                    watched: true,
                });

                return;
            }

            if (reachedTarget) {
                alerts.push({
                    type: "target",
                    symbol: level.symbol,
                    base_asset: asset,
                    tone: "positive",
                    entry_id: level.id,
                    title: asset + " hedefe ulaştı",
                    message:
                        title +
                        " sinyalinin hedefi " +
                        signalPrice(level.target) +
                        " görüldü; fiyat " +
                        signalPrice(price) +
                        ".",
                    value: roundTo(price, 8),
                    watched: true,
                });
            }
        });

        return alerts;
    }

    /**
     * Defterdeki açık sinyaller için uyarı üretir ve işaretler.
     *
     * Haber verilen kayıt deftere işlenir; uygulama yeniden
     * açılsa da aynı uyarı ikinci kez üretilmez.
     */
    function alerts(prices, now) {
        const entries = load();

        const produced = levelAlerts(
            openLevels(entries),
            prices,
            now,
            nativeNotified()
        );

        if (!produced.length) return [];

        const stamped = {};

        produced.forEach((alert) => {
            stamped[alert.entry_id] = true;
        });

        entries.forEach((entry) => {
            if (stamped[entry.id]) entry.notified_at = now;
        });

        save(entries);

        return produced;
    }

    /**
     * Uygulama kapalıyken Android tarafının gönderdiği bildirimler.
     *
     * Arka plan taraması deftere yazamaz; hangi sinyalleri haber
     * verdiğini kendi deposunda tutar. Uygulama açıldığında o
     * liste okunur ve aynı uyarı tekrarlanmaz.
     */
    function nativeNotified() {
        const bridge = root.SignalBotNative;

        if (!bridge || !bridge.getNotifiedLevels) return notified;

        try {
            const raw = bridge.getNotifiedLevels() || "";

            raw.split("\n")
                .filter(Boolean)
                .forEach((id) => notified.add(id));
        } catch (error) {
            /* native köprü yoksa önemsiz */
        }

        return notified;
    }

    root.SBJournal = {
        OPEN: OPEN,
        HIT: HIT,
        MISS: MISS,
        EXPIRED: EXPIRED,
        record: record,
        evaluate: evaluate,
        resolve: resolve,
        stats: stats,
        clear: clear,
        openLevels: openLevels,
        openSignals: openSignals,
        enterableNow: enterableNow,
        levelAlerts: levelAlerts,
        alerts: alerts,
        entries: load,
        coversWindow: coversWindow,
        inWindow: inWindow,
        groupSignals: groupSignals,
        RULE_VERSION: RULE_VERSION,
        bucketOf: bucketOf,
        wasEnterable: wasEnterable,
        symbolRecord: symbolRecord,
        isSignal: isSignal,
        verificationOf: verificationOf,
        VERIFIED: VERIFIED,
        wilsonInterval: wilsonInterval,
        expectancy: expectancy,
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
