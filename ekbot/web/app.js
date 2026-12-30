/* Signal Bot — uygulama mantığı.
   Tek amaç: piyasayı izlemek, seçilen coine odaklanmak ve
   kısa / orta / uzun vade hedef bölgelerini göstermek. */

(() => {
    "use strict";

    /* Mum saati etiketinin kapladığı en az yer (piksel).

       "18:00" yaklaşık 30 piksel; iki katı boşluk bırakınca
       etiketler ne çakışır ne de gereksiz seyrek durur. */
    const TIME_LABEL_WIDTH = 64;

    const REFRESH = {
        market: 6000,
        /* Uyarı listesi tazeleme.

           Uygulama modunda bu okuma tamamen yereldir (motorun
           belleğindeki liste); sunucu modunda yerel bir istek.
           Yirmi saniye, üretilen uyarının ekrana düşmesini
           gereksiz geciktiriyordu. */
        alerts: 8000,
        focusLive: 5000,
        focusBook: 1000,

        /* Defter ölçümü.

           Ölçüm İsabet sekmesi açılınca yapılıyordu; kullanıcı
           o ekrana girmezse hiçbir tahmin kapanmıyor, karne
           "veri girmiyor" gibi duruyordu. Tur ucuzdur: vadesi
           gelmemiş kayıt atlanır, hiçbiri gelmemişse ağa hiç
           çıkılmaz. */
        journal: 60000,

        // Girilebilir listesi: yerel okuma, ağ maliyeti yok.
        enterable: 4000,
    };

    /* Yakınlaştırma kademeleri: görünen mum sayısı.

       Az mum = kalın gövde, mum hareketi ayrıntılı görünür.
       Çok mum = geniş bağlam. Kademe listesi sabittir ki
       yakınlaştırma her dokunuşta aynı miktarda değişsin. */
    const ZOOM_STEPS = [20, 30, 45, 70, 110, 160];
    const ZOOM_DEFAULT = 1;
    const ZOOM_KEY = "signalbot.zoom";

    function readZoom() {
        try {
            const stored = parseInt(localStorage.getItem(ZOOM_KEY), 10);

            if (stored >= 0 && stored < ZOOM_STEPS.length) return stored;
        } catch (error) {
            /* depolama kapalı olabilir */
        }

        return ZOOM_DEFAULT;
    }

    const NOTIFY_RULES_KEY = "signalbot.notifyRules";
    const NOTIFIED_AT_KEY = "signalbot.notifiedAt";

    function readNotifyRules() {
        const base = window.SBNotify
            ? window.SBNotify.defaults()
            : {};

        try {
            const stored = JSON.parse(
                localStorage.getItem(NOTIFY_RULES_KEY) || "null"
            );

            return Object.assign(base, stored || {});
        } catch (error) {
            return base;
        }
    }

    function writeNotifyRules() {
        try {
            localStorage.setItem(
                NOTIFY_RULES_KEY,
                JSON.stringify(state.notifyRules)
            );
        } catch (error) {
            /* depolama kapalı olabilir */
        }

        // Native tarama da aynı kısıtlara uymalı: uygulama
        // kapalıyken bildiren o.
        const native = window.SignalBotNative;

        if (native && typeof native.setNotifyRules === "function") {
            try {
                native.setNotifyRules(JSON.stringify(state.notifyRules));
            } catch (error) {
                /* köprü eski sürüm olabilir */
            }
        }
    }

    function readNotifiedAt() {
        try {
            return (
                JSON.parse(
                    localStorage.getItem(NOTIFIED_AT_KEY) || "null"
                ) || {}
            );
        } catch (error) {
            return {};
        }
    }

    function writeNotifiedAt() {
        try {
            localStorage.setItem(
                NOTIFIED_AT_KEY,
                JSON.stringify(state.notifiedAt)
            );
        } catch (error) {
            /* depolama kapalı olabilir */
        }
    }

    const SEEN_ALERT_KEY = "signalbot.seenAlert";

    function readSeenAlertId() {
        try {
            return parseInt(localStorage.getItem(SEEN_ALERT_KEY), 10) || 0;
        } catch (error) {
            return 0;
        }
    }

    function writeSeenAlertId(value) {
        try {
            localStorage.setItem(SEEN_ALERT_KEY, String(value));
        } catch (error) {
            /* depolama kapalı olabilir */
        }
    }

    const state = {
        mode: "unknown",
        view: "market",
        list: "gainers",
        market: null,
        favorites: new Set(
            JSON.parse(localStorage.getItem("signalbot.favorites") || "[]")
        ),
        focus: {
            symbol: null,
            interval: localStorage.getItem("signalbot.interval") || "5m",
            horizon: "short",
            data: null,
            lastPrice: 0,

            // Kapanmış tahminlerin izi; varsayılan kapalı.
            trace: false,

            /* Derin analizin açık sekmesi.

               Sekme yalnızca **görünümü** değiştirir: tahmin
               yeniden üretilmez, deftere kayıt yazılmaz, ağa
               istek gitmez. Veri zaten `state.focus.data`
               içinde duruyor. */
            tab: "ozet",

            /* Karşı senaryo grafikte görünsün mü?

               Varsayılan kapalı. Grafik seçili vadenin **tek**
               yönünü çizer: giriş, hedefler ve geçersizleme aynı
               senaryoya aittir. İki yönü birlikte çizmek, bir
               yönün girişiyle öbür yönün hedefini tek senaryo
               gibi okutuyordu. */
            counter: false,

            /* Uzak hedefleri de eksene sığdır.

               Varsayılan kapalı: mumlar eksenin en az yarısını
               kaplar. Açıkken bütün seviyeler görünür ama
               mumlar sıkışır — seçim kullanıcının. */
            allLevels: false,

            // Kaç mum görünsün. Yakınlaştırma yalnızca çizimi
            // etkiler; ağdan yeni veri istenmez.
            zoom: readZoom(),

            // Mum imlecinin durduğu mumun sırası; yoksa null.
            cursor: null,

            // Son çizilen analizin imzası; değişmediyse ekran
            // baştan kurulmaz.
            signature: "",
        },
        /* İsabet ekranının süzgeçleri.

           Süzgeç ekranın kendisinde değil burada durur: yenileme
           ya da arka plan ölçümü ekranı baştan çizdiğinde
           kullanıcının seçtiği kapsam kaybolmamalı. Diskten
           okunur, böylece uygulama kapanıp açılınca da durur. */
        score: Object.assign(readScoreFilters(), { snapshot: null }),

        // Açık tahminler: coin -> sinyal. Defterden okunur.
        signals: {},
        signalKey: null,

        alerts: [],

        /* "Nereye kadar bildirildi" işareti saklanır.

           Uyarılar artık uygulama kapansa da duruyor; bu işaret
           olmasaydı her açılışta dünkü uyarılar yeniden "yeni"
           sayılır, telefon aynı bildirimleri baştan çalardı.
           Liste yine dolu gelir, yalnızca sessiz gelir. */
        lastAlertId: readSeenAlertId(),
        alertsLoaded: false,
        unseenAlerts: 0,
        notifications:
            localStorage.getItem("signalbot.notify") === "1",

        // Bildirim kısıtları: sessiz saatler, coin başına bekleme,
        // yalnızca favoriler. Cihazda saklanır.
        notifyRules: readNotifyRules(),

        // Coin başına en son ne zaman bildirildi.
        notifiedAt: readNotifiedAt(),
        health: null,
        online: true,

        // Bot tavsiyesi ayrıntısı açık mı (oturum boyunca).
        picksOpen: false,

        // Sunucu modunda saat sapması: /api/health'ten okunur.
        // Uygulama modunda motorun kendi saati kullanılır.
        clockSkew: 0,
    };

    const timers = {};

    const $ = (id) => document.getElementById(id);

    // ----------------------------------------------------------
    // Tema
    // ----------------------------------------------------------

    const THEME_KEY = "signalbot.theme";

    /* Mürekkep teması (2026-12-20): Orion içinde açılınca
       Orion'un kâğıt ve mürekkep renkleri (`?tema=murekkep`).
       Renkler yine yalnızca CSS değişkenlerinden gelir. */
    function hostTheme() {
        try {
            return /[?&]tema=murekkep\b/.test(location.search) ? "ink" : null;
        } catch (error) {
            return null;
        }
    }

    function currentTheme() {
        try {
            const saved = localStorage.getItem(THEME_KEY);

            if (saved === "dark") return "dark";

            return hostTheme() || (saved === "ink" ? "ink" : "light");
        } catch (error) {
            return hostTheme() || "light";
        }
    }

    function applyTheme(theme) {
        document.documentElement.setAttribute("data-theme", theme);

        try {
            localStorage.setItem(THEME_KEY, theme);
        } catch (error) {
            /* depolama kapalı olabilir */
        }

        const meta = document.querySelector('meta[name="theme-color"]');

        if (meta) {
            meta.setAttribute(
                "content",
                theme === "dark" ? "#181a20" : theme === "ink" ? "#f5f2ed" : "#ffffff"
            );
        }

        themeColors.cache = {};

        if (state.focus.data) {
            drawChart();
        }
    }

    function toggleTheme() {
        applyTheme(currentTheme() === "dark" ? hostTheme() || "light" : "dark");
        renderAppSettings();
    }

    // Grafik tuvali CSS değişkenlerini okuyamaz; buradan alır.
    const themeColors = {
        cache: {},

        get(name, fallback) {
            if (this.cache[name] !== undefined) {
                return this.cache[name];
            }

            let value = "";

            try {
                value = getComputedStyle(document.documentElement)
                    .getPropertyValue(name)
                    .trim();
            } catch (error) {
                value = "";
            }

            this.cache[name] = value || fallback;

            return this.cache[name];
        },
    };

    // ----------------------------------------------------------
    // Biçimlendirme
    // ----------------------------------------------------------

    function decimalsFor(value) {
        const absolute = Math.abs(value);

        if (absolute >= 1000) return 2;
        if (absolute >= 100) return 3;
        if (absolute >= 1) return 4;
        if (absolute >= 0.01) return 5;
        if (absolute >= 0.0001) return 6;

        return 8;
    }

    /* Mum saati etiketi.

       Gün içi dilimlerde saat:dakika, günlük ve üstünde tarih.
       Zaman damgası mutlak (epoch ms) olduğu için cihazın saat
       diliminde biçimlenir — kullanıcı kendi duvar saatini görür;
       "mum kapandı mı" kararı yine borsa saatiyle verilir. */
    function candleTime(timestamp, interval) {
        const when = new Date(timestamp);

        if (!isFinite(when.getTime())) return "";

        const iki = (value) => String(value).padStart(2, "0");

        if (/[dwM]$/.test(interval || "")) {
            return `${iki(when.getDate())}.${iki(when.getMonth() + 1)}`;
        }

        return `${iki(when.getHours())}:${iki(when.getMinutes())}`;
    }

    /* Kayıt ne kadar açık kaldı: "42 dk", "3 sa", "2 gün".

       Adı `duration` değil: o ad ölçüm süreleri için (ms / sn)
       zaten kullanılıyor ve aynı kapsamda ikinci bir tanım
       birincisini sessizce eziyordu. */
    function heldFor(ms) {
        const minutes = Math.max(0, Math.round(ms / 60000));

        if (minutes < 60) return `${minutes} dk`;

        const hours = Math.round(minutes / 60);

        if (hours < 48) return `${hours} sa`;

        return `${Math.round(hours / 24)} gün`;
    }

    function price(value, precision) {
        if (value === null || value === undefined || !isFinite(value)) {
            return "—";
        }

        const digits =
            precision === undefined || precision === null
                ? decimalsFor(value)
                : Math.min(Math.max(precision, 0), 8);

        return Number(value).toLocaleString("tr-TR", {
            minimumFractionDigits: Math.min(digits, 8),
            maximumFractionDigits: Math.min(digits, 8),
        });
    }

    function percent(value, digits = 2) {
        if (!isFinite(value)) return "—";

        if (value == null) return "—";
        const sign = value > 0 ? "+" : value < 0 ? "−" : "";
        return sign + "%" + Math.abs(value).toFixed(digits).replace(".", ",");
    }

    function compact(value) {
        if (!isFinite(value)) return "—";

        const units = [
            [1e12, "T"],
            [1e9, "Mr"],
            [1e6, "M"],
            [1e3, "B"],
        ];

        for (const [size, suffix] of units) {
            if (Math.abs(value) >= size) {
                return (value / size).toFixed(2).replace(".", ",") + " " + suffix;
            }
        }

        return value.toFixed(0);
    }

    /**
     * Şimdiki zaman — borsa saatinde.
     *
     * Gösterilen zaman damgaları borsa saatindedir; yaşları
     * cihaz saatiyle ölçersek saat kaymış bir telefonda taze
     * veri "10 dk önce" görünür. Motor içerideyse saati ondan,
     * sunucu modundaysa /api/health'ten gelen sapmadan okuruz.
     */
    function nowMs() {
        const engine = window.SBClock;

        if (engine && engine.status().measured) return engine.nowMs();

        return Date.now() + (state.clockSkew || 0);
    }

    function timeAgo(timestamp) {
        if (!timestamp) return "";

        const seconds = Math.max(0, (nowMs() - timestamp) / 1000);

        if (seconds < 60) return "az önce";
        if (seconds < 3600) return `${Math.floor(seconds / 60)} dk önce`;
        if (seconds < 86400) return `${Math.floor(seconds / 3600)} saat önce`;

        return `${Math.floor(seconds / 86400)} gün önce`;
    }

    function duration(milliseconds) {
        if (!isFinite(milliseconds)) return "";

        return milliseconds < 1000
            ? `${Math.round(milliseconds)} ms`
            : `${(milliseconds / 1000).toFixed(1)} sn`;
    }

    function changeClass(value) {
        if (value > 0) return "up";
        if (value < 0) return "down";
        return "muted";
    }

    function escapeHtml(value) {
        return String(value === undefined || value === null ? "" : value)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");
    }

    function toast(message) {
        const node = $("toast");
        node.textContent = message;
        node.classList.add("show");

        clearTimeout(timers.toast);
        timers.toast = setTimeout(() => node.classList.remove("show"), 2600);
    }

    function vibrate(pattern) {
        if (navigator.vibrate) {
            try {
                navigator.vibrate(pattern);
            } catch (error) {
                /* önemsiz */
            }
        }
    }

    // Sunucu grafik mumlarını kısa alan adlarıyla gönderir
    // (t/o/h/l/c/v/e). Burada tek biçime çevrilir.
    function toCandle(raw) {
        if (raw.open_time !== undefined) {
            return raw;
        }

        return {
            open_time: raw.t,
            open: raw.o,
            high: raw.h,
            low: raw.l,
            close: raw.c,
            volume: raw.v,
            close_time: raw.e,
        };
    }

    function toCandles(list) {
        return (list || []).map(toCandle);
    }

    // ----------------------------------------------------------
    // Ağ
    // ----------------------------------------------------------

    // Uygulama iki modda çalışır:
    //   server — Python sunucusu arayüzü sunuyor
    //   local  — motor uygulamanın içinde, sunucu yok
    async function detectMode() {
        if (
            typeof location !== "undefined" &&
            location.hostname === "signalbot.local"
        ) {
            state.mode = "local";
            return state.mode;
        }

        try {
            const controller =
                typeof AbortController !== "undefined"
                    ? new AbortController()
                    : null;

            const timer = controller
                ? setTimeout(() => controller.abort(), 2000)
                : null;

            const response = await fetch("/api/health", {
                signal: controller ? controller.signal : undefined,
            });

            if (timer) clearTimeout(timer);

            state.mode = response.ok ? "server" : "local";

            if (response.ok) {
                readClockSkew(await response.clone().json());
            }
        } catch (error) {
            state.mode = "local";
        }

        if (state.mode === "local" && !window.SBApi) {
            state.mode = "server";
        }

        return state.mode;
    }

    /**
     * Sunucunun bildirdiği borsa saati sapmasını alır.
     *
     * Sunucu zaten borsayla senkron; tarayıcı onun saatini
     * kullanır ki gösterilen yaşlar tutarlı olsun.
     */
    function readClockSkew(health) {
        const clock = health && health.clock;

        if (clock && clock.measured) {
            state.clockSkew = clock.skew_ms || 0;
        }
    }

    function parsePath(path) {
        const [pathname, search] = path.split("?");
        const query = {};

        (search || "").split("&").forEach((pair) => {
            if (!pair) return;

            const [key, value] = pair.split("=");
            query[decodeURIComponent(key)] = decodeURIComponent(
                value || ""
            );
        });

        return { pathname: pathname, query: query };
    }

    async function localApi(path, options) {
        const { pathname, query } = parsePath(path);

        const body =
            options && options.body ? JSON.parse(options.body) : {};

        const symbolOf = (prefix) =>
            decodeURIComponent(pathname.slice(prefix.length)).toUpperCase();

        if (pathname === "/api/health") return SBApi.health();

        if (pathname === "/api/market") return SBApi.market();

        if (pathname === "/api/search") {
            return SBApi.search(query.q || "");
        }

        if (pathname === "/api/signals") {
            return SBApi.openSignals();
        }

        if (pathname === "/api/spark") {
            return SBApi.spark((query.symbols || "").split(","));
        }

        if (pathname === "/api/news") {
            return SBApi.news(query.symbol || null);
        }

        if (pathname === "/api/alerts") {
            return SBApi.alerts(Number(query.since || 0));
        }

        if (pathname === "/api/alerts/clear") {
            return SBApi.clearAlerts();
        }

        if (pathname === "/api/watchlist") {
            return SBApi.setWatchlist(body.symbols || []);
        }

        if (pathname.indexOf("/api/coin/") === 0) {
            return SBApi.coin(symbolOf("/api/coin/"), query.interval, {
                // Haber ekrandan kalktı (sahibin kararı 2026-12-22): analiz haber çekmez
                news: false,
                fast: query.fast === "1",
            });
        }

        if (pathname.indexOf("/api/live/") === 0) {
            return SBApi.live(symbolOf("/api/live/"), query.interval);
        }

        if (pathname.indexOf("/api/book/") === 0) {
            return SBApi.book(symbolOf("/api/book/"));
        }

        if (pathname.indexOf("/api/candles/") === 0) {
            return SBApi.candles(
                symbolOf("/api/candles/"),
                query.interval,
                Number(query.limit || 180)
            );
        }

        throw new Error("Bilinmeyen adres: " + pathname);
    }

    async function api(path, options) {
        if (state.mode === "unknown") {
            await detectMode();
        }

        if (state.mode === "local") {
            return localApi(path, options);
        }

        const response = await fetch(path, {
            headers: { Accept: "application/json" },
            ...options,
        });

        let payload = null;

        try {
            payload = await response.json();
        } catch (error) {
            payload = null;
        }

        if (!response.ok) {
            const message =
                (payload && payload.error) ||
                `Sunucu hatası (${response.status})`;

            const failure = new Error(message);
            failure.status = response.status;
            throw failure;
        }

        return payload;
    }

    function setConnection(ok, text) {
        state.online = ok;

        $("conn-dot").classList.toggle("bad", !ok);

        let suffix = "";

        if (state.mode === "local") {
            const status = window.SBApi ? SBApi.streamStatus() : null;

            suffix =
                status && status.market_open ? " • akış" : " • yerel";
        }

        $("conn-text").textContent = text + suffix;
    }

    // ----------------------------------------------------------
    // Görünüm yönetimi
    // ----------------------------------------------------------

    function showView(view) {
        if (state.focus.symbol) closeFocus();
        if (state.view === "alerts" && view !== "alerts") unread.clear();
        state.view = view;

        ["market", "alerts", "score", "settings"].forEach((name) => {
            $(`view-${name}`).hidden = name !== view;
        });

        document.querySelectorAll("#tabbar button, .view-link").forEach((button) => {
            button.classList.toggle(
                "active",
                button.dataset.view === view
            );
        });

        selectNav(view);
        if (view === "alerts") {
            state.unseenAlerts = 0;
            renderAlerts();
        }

        if (view === "score") {
            loadScore();
        }

        if (view === "settings") {
            renderSettings();
        }

        syncBackState();

        window.scrollTo({ top: 0, behavior: "smooth" });
    }

    /* Telefonun geri tuşu uygulamanın içinde gezinmeli.

       Tek sayfalık arayüzde WebView'in gezinme geçmişi hiç
       oluşmuyor; native taraf `canGoBack()` sorduğunda her zaman
       "hayır" alıyor ve geri tuşu doğrudan uygulamadan çıkıyordu
       — açık bir coin ekranı ya da Uyarı sekmesi varken bile.

       Arayüz nerede olduğunu biliyor: kapatacak bir şeyi varsa
       native tarafa bildirir, geri tuşuna basılınca onu kapatır.
       Piyasa sekmesindeyken bildirmez, o zaman geri tuşu
       uygulamadan çıkar — beklenen davranış budur. */
    function backTarget() {
        const peek = document.querySelector(".peek");

        if (peek) return "peek";

        const wrap = $("chart-wrap");

        if (wrap && wrap.classList.contains("fullscreen")) {
            return "fullscreen";
        }

        if ($("focus").classList.contains("open")) return "focus";

        if (state.view !== "market") return "view";

        return "";
    }

    function syncBackState() {
        const native = window.SignalBotNative;

        if (!native || typeof native.setCanGoBack !== "function") return;

        try {
            native.setCanGoBack(!!backTarget());
        } catch (error) {
            /* köprü eski sürüm olabilir */
        }
    }

    function goBack() {
        const target = backTarget();

        if (target === "peek") {
            closePeek();
        } else if (target === "fullscreen") {
            setFullscreen(false);
        } else if (target === "focus") {
            closeFocus();
        } else if (target === "view") {
            showView("market");
        }

        syncBackState();

        return !!target;
    }

    // Native taraf geri tuşunda bunu çağırır.
    window.SBGoBack = goBack;

    // ----------------------------------------------------------
    // Piyasa
    // ----------------------------------------------------------

    async function loadMarket() {
        try {
            const data = await api("/api/market");

            state.market = data;
            setConnection(
                !data.stale,
                data.stale ? "önbellek" : "canlı"
            );

            renderPulse();
            renderEnterable();
            renderMoneyFlow();
            renderPicks();
            renderMarketList();
        } catch (error) {
            setConnection(false, "bağlantı yok");

            if (!state.market) {
                $("market-list").innerHTML =
                    `<div class="error">${escapeHtml(error.message)}</div>`;
            }
        }
    }

    /* ----------------------------------------------------------
       Şu anda girilebilir coinler
       ----------------------------------------------------------

       Karnedeki "girilebilirdi" ölçüsü geçmişe bakar; bu liste
       şu ana bakar. Fiyat bir giriş bölgesinin içine girdiğinde
       coin listeye düşer, çıkınca kalkar.

       Bölgede ne kadar kaldığı bellekte tutulur: kayda yazılacak
       bir bilgi değil, ekranın kendi ölçümü. Uygulama kapanınca
       sıfırlanır ve bu dürüsttür — kapalıyken izlemedik. */
    const enterableSince = {};
    const enterableGone = [];

    function trackEnterable(coins) {
        const seen = {};

        coins.forEach((coin) => {
            seen[coin.symbol] = true;

            if (!enterableSince[coin.symbol]) {
                enterableSince[coin.symbol] = nowMs();
            }
        });

        Object.keys(enterableSince).forEach((symbol) => {
            if (seen[symbol]) return;

            delete enterableSince[symbol];

            // Kaybolan coinin nereye gittiği görünmeli; yoksa
            // liste güvenilmez olur.
            enterableGone.unshift({
                symbol: symbol,
                at: nowMs(),
            });
        });

        // Son üç ayrılan yeter.
        enterableGone.splice(3);
    }

    function enterableRow(coin, data) {
        const precision = decimalsFor(coin.price);

        const up = coin.direction === "up";

        const measure = SBForecast.riskReward(
            coin.price,
            coin.target,
            coin.invalidation
        );

        const since = enterableSince[coin.symbol] || nowMs();
        const held = nowMs() - since;

        // Yeni giren satır işaretlenir: liste değiştiğinde ne
        // değiştiği görünsün.
        const fresh = held < 120000;

        return `
            <div class="enter-row" data-symbol="${coin.symbol}">
                <div class="enter-top">
                    <span class="enter-logo">${coinLogo(
                        coin.base_asset,
                        26
                    )}</span>
                    <strong>${escapeHtml(
                        coin.base_asset || coin.symbol
                    )}</strong>
                    <span class="side ${up ? "up" : "down"}">${
            up ? "YUKARI" : "AŞAĞI"
        }</span>
                    ${fresh ? '<span class="fresh">YENİ</span>' : ""}
                    <span class="when">${
                        fresh ? "az önce" : heldFor(held) + " bölgede"
                    }</span>
                </div>

                <div class="zone">
                    <i class="now" style="left:${(
                        Math.max(0, Math.min(1, coin.position)) * 100
                    ).toFixed(1)}%"></i>
                </div>

                <div class="zone-edge">
                    <span>${price(
                        up ? coin.entry_low : coin.entry_high,
                        precision
                    )}</span>
                    <span>${price(
                        up ? coin.entry_high : coin.entry_low,
                        precision
                    )}</span>
                </div>

                <div class="enter-foot">
                    şu an <b>${price(coin.price, precision)}</b> ·
                    hedef <b>${price(coin.target, precision)}</b>
                    ${
                        measure.ratio === null
                            ? ""
                            : `<span class="rr ${
                                  measure.tone === "positive"
                                      ? "good"
                                      : "mid"
                              }">${measure.ratio.toFixed(1)} : 1</span>`
                    }
                </div>
            </div>
        `;
    }

    function renderEnterable() {
        const box = $("enterable");

        if (!box) return;

        if (state.mode !== "local" || !window.SBApi) {
            box.innerHTML = "";
            return;
        }

        let data;

        try {
            data = SBApi.enterableNow();
        } catch (error) {
            return;
        }

        const coins = data.coins || [];

        trackEnterable(coins);

        if (!coins.length) {
            /* Boş hâl **tek satır**.

               Dolu kartla aynı yeri kaplayan bir "şu an kimse
               yok" kartı, listeyi bir ekran aşağı itiyordu.
               Özellik duruyor: fiyat bir giriş bölgesine
               girdiğinde satır yerini kartla dolu listeye
               bırakır. Gerekçe başlığın title'ında. */
            box.innerHTML = `
                <p class="enter-empty"
                   title="Favorilerin ve bot tavsiyesi arka planda
                          taranıyor; fiyat bölgeye girdiğinde
                          burada belirir.">
                    <b>Giriş fırsatları</b>
                    <span>Aday yok · ${(data.pool || []).length} varlık izleniyor</span>
                </p>
            `;
            return;
        }

        box.innerHTML = `
            <div class="card enter-card">
                <div class="card-title">
                    <span><i class="live-dot"></i>Giriş fırsatları</span>
                    <span class="faint">${coins.length} coin · canlı</span>
                </div>

                ${coins.map((coin) => enterableRow(coin)).join("")}

                ${
                    enterableGone.length
                        ? `<div class="enter-gone">
                               <i>çıktı</i>
                               ${enterableGone
                                   .map((item) =>
                                       escapeHtml(
                                           item.symbol.replace(
                                               /USDT$/,
                                               ""
                                           )
                                       )
                                   )
                                   .join(" · ")}
                           </div>`
                        : ""
                }
            </div>
        `;

        box.querySelectorAll(".enter-row").forEach((row) => {
            row.addEventListener("click", () =>
                openFocus(row.dataset.symbol)
            );
        });
    }

    /* Kartın başındaki **kısa** durum.

       Motorun kendi etiketi cümle uzunluğunda ("PİYASA GENİŞ
       ÇAPLI YÜKSELİŞTE") ve tasarımdaki iri başlıkta üç satıra
       kırılıyor. Kısa karşılığı burada, arayüz tarafında
       türetilir; motorun etiketi değişmez ve ayrıntı panelinde
       olduğu gibi kullanılmaya devam eder. */
    const PULSE_SHORT = {
        "PİYASA GENİŞ ÇAPLI YÜKSELİŞTE": "Güçlü yükseliş",
        "PİYASA POZİTİF EĞİLİMLİ": "Pozitif",
        "PİYASA GENİŞ ÇAPLI DÜŞÜŞTE": "Güçlü düşüş",
        "PİYASA NEGATİF EĞİLİMLİ": "Negatif",
        "PİYASA KARARSIZ": "Dengeli",
    };

    function renderPulse() {
        const info = state.market.market;

        $("pulse-title").textContent =
            PULSE_SHORT[info.pulse_label] || info.pulse_label;

        $("pulse-title").title = info.pulse_label;

        /* Alt satır tasarımda kısa: BTC ve parite sayısı.
           Hacim ve ortalama değişim ayrıntı panelinde duruyor. */
        $("pulse-sub").innerHTML =
            `<b class="${
                info.btc_change >= 0 ? "up" : "down"
            }">BTC ${escapeHtml(percent(info.btc_change))}</b>` +
            ` · ${state.market.symbol_count} parite`;

        const title = $("pulse-title");

        title.className = "pulse-state " + (info.pulse_tone || "");

        /* Üç parçalı dağılım: yükselen / dengede / düşen.

           Toplam parite sayısından hesaplanır; "dengede" olan,
           ne yükselen ne düşen sayılan paritelerdir. Sayılar
           veriden gelir, sabit değildir. */
        const total = Math.max(1, state.market.symbol_count || 0);
        const rising = info.rising || 0;
        const falling = info.falling || 0;
        const flat = Math.max(0, total - rising - falling);

        const pct = (value) => Math.round((value / total) * 100);

        const up = $("bs-up");
        const mid = $("bs-flat");
        const down = $("bs-down");

        if (up) up.style.width = `${(rising / total) * 100}%`;
        if (mid) mid.style.width = `${(flat / total) * 100}%`;
        if (down) down.style.width = `${(falling / total) * 100}%`;

        $("stat-rising").textContent = `%${pct(rising)}`;
        $("stat-falling").textContent = `%${pct(falling)}`;

        const flatCell = $("stat-flat");

        if (flatCell) flatCell.textContent = `%${pct(flat)}`;

        // Ayrıntı panelindeki genişlik çubuğu değişmedi.
        $("breadth-fill").style.width =
            `${Math.max(2, Math.min(100, info.breadth_percent))}%`;

        const dot = $("pulse-dot");

        if (dot) dot.className = `pulse-dot ${info.pulse_tone}`;

        const btc = $("stat-btc");

        if (btc) {
            btc.textContent = `BTC ${percent(info.btc_change)}`;
            btc.className = `pill ${
                info.btc_change >= 0 ? "positive" : "danger"
            }`;
        }
    }

    /** Nabız ayrıntısı: para akışı ve genişlik çubuğu. */
    function togglePulseDetail() {
        const strip = $("pulse-strip");
        const detail = $("pulse-detail");

        const open = detail.hidden;

        detail.hidden = !open;
        strip.setAttribute("aria-expanded", String(open));

        localStorage.setItem("signalbot.pulse", open ? "1" : "0");
    }

    function restorePulseDetail() {
        if (localStorage.getItem("signalbot.pulse") === "0") return;

        $("pulse-detail").hidden = false;
        $("pulse-strip").setAttribute("aria-expanded", "true");
    }

    function renderMoneyFlow() {
        const holder = $("money-flow");
        const flow = state.market ? state.market.money_flow : null;

        if (!holder) return;

        if (!flow) {
            holder.innerHTML = "";
            return;
        }

        const leaders = flow.leaders
            .map(
                (item) =>
                    `${escapeHtml(item.base_asset)} ${percent(
                        item.change_percent
                    )}`
            )
            .join(" · ");

        const bleeders = flow.bleeders
            .map(
                (item) =>
                    `${escapeHtml(item.base_asset)} ${percent(
                        item.change_percent
                    )}`
            )
            .join(" · ");

        holder.innerHTML = `
            <div class="card">
                <div class="card-title">
                    <span>Para akışı</span>
                    <span class="pill ${flow.tone}">
                        ${escapeHtml(flow.label === "PARA DENGEDE" ? "Dengede" : flow.label)}
                    </span>
                </div>

                <div class="m-flow">
                    <span>Giren<b class="up">${compact(flow.inflow)} $</b></span>
                    <span>Çıkan<b class="down">${compact(flow.outflow)} $</b></span>
                    <span>Net yön<b class="${changeClass(flow.net_percent)}">${percent(flow.net_percent,0)}</b></span>
                    <span>BTC payı<b>%${flow.btc_share_percent.toFixed(0)}</b></span>
                </div>
                <div class="faint" style="margin-top:8px">
                    <div><b>Para giren</b><span>${leaders || "—"}</span></div>
                    <div><b>Para çıkan</b><span>${bleeders || "—"}</span></div>
                </div>
            </div>
        `;
    }

    function renderPicks() {
        const holder = $("bot-picks");
        const picks = state.market ? state.market.picks : null;

        if (!holder) return;

        if (!picks || (!picks.momentum && !picks.risky)) {
            holder.innerHTML = "";
            return;
        }

        // Tavsiye görünür kalmalı: iki aday da tek satır olarak
        // her zaman ekranda. Gerekçeler dokununca açılır, böylece
        // ne kaybolur ne de listeyi aşağı iter.
        const row = (pick) => {
            if (!pick) return "";

            return `
                <div class="pick-row">
                    <button class="pick-open" data-symbol="${pick.symbol}">
                        <span class="pill ${pick.tone}">
                            ${escapeHtml(pick.title)}
                        </span>
                        ${coinLogo(pick.base_asset, 30)}
                        <strong>${escapeHtml(pick.base_asset)}
                            <small>${escapeHtml(coinName(pick.base_asset))}</small>
                        </strong>
                        <span class="row-change ${changeClass(
                            pick.change_percent
                        )}">${percent(pick.change_percent)}</span>
                    </button>

                    <button class="pick-why"
                            data-symbol="${pick.symbol}"
                            aria-label="Gerekçe" aria-expanded="false">ⓘ</button>
                </div>

                <div class="pick-reasons"
                     data-for="${pick.symbol}" hidden>
                    ${pick.reasons
                        .map(
                            (reason) =>
                                `<span class="pick-reason">${escapeHtml(
                                    reason
                                )}</span>`
                        )
                        .join("")}
                    <span class="pick-warning">${escapeHtml(
                        pick.warning
                    )}</span>
                </div>
            `;
        };

        holder.innerHTML = `
            <section class="pick-card">
                <div class="section-title">
                    <span>EK BOT önerileri</span>
                    <span class="faint">Favoriler dışında</span>
                </div>

                ${row(picks.momentum)}
                ${row(picks.risky)}
            </section>
        `;

        holder.querySelectorAll(".pick-open").forEach((button) => {
            button.addEventListener("click", () =>
                openFocus(button.dataset.symbol)
            );
        });

        holder.querySelectorAll(".pick-why").forEach((button) => {
            button.addEventListener("click", () => {
                const panel = holder.querySelector(
                    `.pick-reasons[data-for="${button.dataset.symbol}"]`
                );

                if (panel) {
                    panel.hidden = !panel.hidden;
                    button.setAttribute("aria-expanded", String(!panel.hidden));
                }
            });
        });
    }

    function currentList() {
        /* Favori listesi motorda **tüm** künyelerden süzülür.

           Eskiden ilk 20 yükselen / düşen / hacim listelerinin
           birleşimi süzülüyordu: o üç listeye girmeyen bir coini
           favoriye eklemek sessizce etkisiz kalıyordu. Aramadan
           bulunan sakin bir coin yıldızlanıyor ama listede hiç
           görünmüyordu. */
        return state.market[state.list] || [];
    }

    /* Coin simgesi. Motor modülü yüklüyse çizer.

       Hiçbir görsel ağdan gelmez: simge SVG olarak yerinde
       üretilir, bu yüzden liste kayarken indirme olmaz ve
       kırık görsel oluşamaz. Tanınmayan coin baş harf
       rozetine düşer. */
    function coinLogo(asset, size) {
        if (!window.SBLogos) return "";

        return window.SBLogos.coinLogo(asset, size || 32);
    }

    /* Coin adı: kodun altında duran tam ad. Bilinmiyorsa
       kodun kendisi yazılır, uydurma ad üretilmez. */
    function coinName(asset) {
        if (!window.SBLogos) return asset || "";

        return window.SBLogos.coinName(asset);
    }

    function renderMarketList() {
        if (!state.market) return;

        /* Hızlı bakış kartı açıkken liste yeniden kurulmaz.

           Piyasa altı saniyede bir tazeleniyor; kart elin
           altındayken listeyi baştan çizmek onu ortadan
           kaldırırdı. Kart kapanınca ilk turda yerine gelir. */
        if (document.querySelector(".peek")) return;

        const items = currentList();
        const container = $("market-list");

        if (!items.length) {
            container.innerHTML =
                state.list === "favorites"
                    ? `<div class="empty">
                           Favori coin yok. Bir coini açıp yıldıza dokunun.
                       </div>`
                    : `<div class="empty">Kayıt bulunamadı.</div>`;
            return;
        }

        container.innerHTML = items
            .map((item, index) => {
                const favorite = state.favorites.has(item.symbol);
                const amount = price(item.price, item.price_precision);

                return `
                    <button class="row" data-symbol="${item.symbol}">
                        <span class="rank">${index + 1}</span>

                        <span class="row-logo">${coinLogo(
                            item.base_asset,
                            34
                        )}</span>

                        <span class="row-main">
                            <span class="row-symbol">
                                ${
                                    state.signals[item.symbol]
                                        ? '<i class="live" title="Bu coinde' +
                                          ' açık tahmin var"></i>'
                                        : ""
                                }
                                ${escapeHtml(item.base_asset)}
                                ${favorite ? '<span class="star on">★</span>' : ""}
                            </span>

                            <span class="row-name">${escapeHtml(
                                coinName(item.base_asset)
                            )}</span>

                            <span class="row-meta">${
                                    item.thin
                                        ? `<span class="pill thin"
                                                 title="Hacim sinyal eşiğinin altında;
                                                        hedef üretilmez">İNCE</span>`
                                        : ""
                                }${
                                    signalNote(item)
                                        ? `<span>${signalNote(item)}</span>`
                                        : ""
                                }</span>
                        </span>

                        <span class="row-spark"
                              data-spark="${item.symbol}"></span>

                        <span class="row-right">
                            <span class="row-price${amount.length > 10 ? " long-price" : ""}">
                                ${amount}
                            </span>
                            <span class="row-change ${changeClass(
                                item.change_percent
                            )}">
                                ${percent(item.change_percent)}
                            </span>
                        </span>
                    </button>
                `;
            })
            .join("");

        /* "Son güncelleme": listenin ne kadar taze olduğu.

           Saat **borsanın** değil cihazın yerel saatinden
           yazılır çünkü kullanıcıya "kaç dakika önce"yi anlatır;
           ölçüm saatleri borsadan okunmaya devam eder. */
        const stampCell = $("market-updated");

        if (stampCell) {
            stampCell.textContent =
                "Son güncelleme " +
                new Date().toLocaleTimeString("tr-TR", {
                    hour: "2-digit",
                    minute: "2-digit",
                });
        }

        container.querySelectorAll(".row").forEach((row) => {
            row.addEventListener("click", () => {
                // Basılı tutma kartı açtıysa dokunuş oraya aitti.
                if (row.dataset.peeked === "1") {
                    delete row.dataset.peeked;
                    return;
                }

                openFocus(row.dataset.symbol);
            });

            bindPeek(row);
        });

        drawSparks(items);
        loadSignals();
    }

    /* Açık tahmini olan coinin alt satırı hedefi söyler.

       Bot hangi coinlerde açık tahmini olduğunu yalnızca İsabet
       sekmesinde söylüyordu; listeye bakarken "bunun sinyali var
       mı" sorusunun yanıtı yoktu, tek tek açmak gerekiyordu. */
    /* Satırın altındaki not.

       Yalnızca **açık tahmini olan** coinde görünür: hedef
       fiyatı. Hacim her satırda tekrar edince kodun altındaki
       ad kayboluyordu; hacim zaten "Hacim" sekmesinin sıralama
       ölçüsü ve odak ekranının künyesinde yazılı. */
    function signalNote(item) {
        const signal = state.signals[item.symbol];

        if (!signal) return "";

        return `hedef ${escapeHtml(
            price(signal.target, item.price_precision)
        )}`;
    }

    /* Sinyal kümesi değişmediyse listeye dokunulmaz.

       renderMarketList bunu çağırıyor, bu da gerektiğinde
       renderMarketList'i çağırıyor: anahtar karşılaştırması
       olmasaydı iki fonksiyon birbirini durmadan tetiklerdi.
       Anahtar aynı çıktığında zincir ikinci turda kesilir. */
    async function loadSignals() {
        if (document.hidden) return;

        try {
            const data = await api("/api/signals");

            state.signals = data.signals || {};

            const key = Object.keys(state.signals).sort().join(",");

            if (key === state.signalKey) return;

            state.signalKey = key;

            if (state.view === "market") renderMarketList();
        } catch (error) {
            /* defter okunamazsa liste yine eksiksiz */
        }
    }

    /* Basılı tutunca hızlı bakış.

       Yirmi coini elemek için yirmi kez ekran açıp kapatmak
       gerekiyordu. Kart yalnızca **zaten üretilmiş** bir tahmini
       gösterir; basılı tutmak yeni analiz başlatmaz — o, listeyi
       yirmi tam analize çevirirdi. */
    const PEEK_MS = 350;

    function bindPeek(row) {
        let timer = 0;
        let origin = null;

        const cancel = () => {
            clearTimeout(timer);
            origin = null;
        };

        row.addEventListener("pointerdown", (event) => {
            if (!event.isPrimary) return;

            origin = { x: event.clientX, y: event.clientY };

            timer = setTimeout(() => {
                origin = null;
                row.dataset.peeked = "1";
                openPeek(row);
            }, PEEK_MS);
        });

        row.addEventListener("pointermove", (event) => {
            if (!origin) return;

            // Parmak kaydıysa niyet kaydırmaktı.
            if (
                Math.abs(event.clientX - origin.x) > 8 ||
                Math.abs(event.clientY - origin.y) > 8
            ) {
                cancel();
            }
        });

        ["pointerup", "pointercancel", "pointerleave"].forEach((name) =>
            row.addEventListener(name, cancel)
        );

        row.addEventListener("contextmenu", (event) =>
            event.preventDefault()
        );
    }

    function closePeek() {
        const open = document.querySelector(".peek");

        if (open) open.remove();

        syncBackState();
    }

    function openPeek(row) {
        closePeek();

        const symbol = row.dataset.symbol;
        const signal = state.signals[symbol];
        const card = document.createElement("div");

        card.className = "peek";

        if (!signal) {
            card.innerHTML = `
                <div class="peek-empty">
                    Bu coin için henüz tahmin yok.
                    <b>Açmak için dokunun.</b>
                </div>
            `;
        } else {
            const digits = null;

            const zone =
                signal.entry_low && signal.entry_high
                    ? `${price(signal.entry_low, digits)} – ` +
                      `${price(signal.entry_high, digits)}`
                    : price(signal.price, digits);

            const gap = (value) =>
                signal.price
                    ? percent(((value - signal.price) / signal.price) * 100)
                    : "";

            card.innerHTML = `
                <h4>
                    ${escapeHtml(signal.horizon_title || "")}
                    · tahmin %${Math.round(signal.probability || 0)}
                    · güven puanı ${Math.round(signal.confidence || 0)}
                </h4>

                <div class="peek-level">
                    <i style="background: var(--blue)"></i>
                    <em>Giriş</em>
                    <b>${escapeHtml(zone)}</b>
                </div>

                <div class="peek-level">
                    <i style="background: var(--${
                        signal.direction === "up" ? "green" : "red"
                    })"></i>
                    <em>Hedef</em>
                    <b>${escapeHtml(price(signal.target, digits))}</b>
                    <span>${gap(signal.target)}</span>
                </div>

                <div class="peek-level">
                    <i style="background: var(--amber)"></i>
                    <em>Geçersiz</em>
                    <b>${escapeHtml(price(signal.invalidation, digits))}</b>
                    <span>${gap(signal.invalidation)}</span>
                </div>

                <footer>
                    Açmak için dokunun ·
                    ${escapeHtml(timeAgo(signal.created_at))} üretildi
                </footer>
            `;
        }

        row.insertAdjacentElement("afterend", card);
        syncBackState();

        card.addEventListener("click", () => {
            closePeek();
            openFocus(symbol);
        });

        vibrate([8]);

        // Başka bir yere dokununca kapanır.
        setTimeout(() => {
            document.addEventListener("pointerdown", onceAway, {
                once: true,
            });
        }, 0);
    }

    function onceAway(event) {
        if (event.target.closest(".peek")) return;

        closePeek();
    }

    /* Liste satırındaki mini grafik.

       Yüzde rozeti aynı %9'u düz bir tırmanış ile sıçrayıp geri
       dönmüş bir hareket için aynı gösteriyor; 24 saatlik seyir
       bu farkı tek bakışta veriyor.

       Kural: listeyi bekletmez. Satırlar önce çizilir, mini
       grafikler arkadan gelir; veri gelmezse satır eksiksiz
       görünmeye devam eder. Uygulama arka plandayken istenmez. */
    const sparkCache = {};

    async function drawSparks(items) {
        if (document.hidden) return;

        const symbols = items
            .map((item) => item.symbol)
            .filter((symbol) => symbol);

        if (!symbols.length) return;

        const eksik = symbols.filter(
            (symbol) => sparkCache[symbol] === undefined
        );

        paintSparks();

        if (!eksik.length) return;

        try {
            const data = await api(
                `/api/spark?symbols=${encodeURIComponent(eksik.join(","))}`
            );

            Object.keys(data.series || {}).forEach((symbol) => {
                sparkCache[symbol] = data.series[symbol] || [];
            });

            paintSparks();
        } catch (error) {
            /* mini grafik yoksa liste yine eksiksiz */
        }
    }

    function paintSparks() {
        document
            .querySelectorAll("[data-spark]")
            .forEach((holder) => {
                const closes = sparkCache[holder.dataset.spark];

                if (!closes || closes.length < 3) return;

                holder.innerHTML = sparkSvg(closes);
            });
    }

    function sparkSvg(closes) {
        const width = 54;
        const height = 22;

        const high = Math.max(...closes);
        const low = Math.min(...closes);
        const span = high - low || high * 0.001 || 1;

        // Yön 24 saatlik seyre bakar: ilk kapanışla son kapanış.
        const rising = closes[closes.length - 1] >= closes[0];

        const points = closes
            .map((value, index) => {
                const x = (index / (closes.length - 1)) * width;
                const y = height - ((value - low) / span) * (height - 3) - 1.5;

                return `${x.toFixed(1)},${y.toFixed(1)}`;
            })
            .join(" ");

        return (
            `<svg viewBox="0 0 ${width} ${height}" width="${width}"` +
            ` height="${height}" aria-hidden="true">` +
            `<polyline points="${points}" fill="none" stroke-width="1.4"` +
            ` stroke-linejoin="round" stroke-linecap="round"` +
            ` stroke="var(${rising ? "--green" : "--red"})"/></svg>`
        );
    }

    // ----------------------------------------------------------
    // Favoriler / izleme listesi
    // ----------------------------------------------------------

    function saveFavorites() {
        localStorage.setItem(
            "signalbot.favorites",
            JSON.stringify([...state.favorites])
        );

        return api("/api/watchlist", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ symbols: [...state.favorites] }),
        }).catch(() => {});
    }

    function toggleFavorite(symbol) {
        if (state.favorites.has(symbol)) {
            state.favorites.delete(symbol);
            toast("Favorilerden çıkarıldı");
        } else {
            state.favorites.add(symbol);
            toast("Favorilere eklendi — tarayıcı öncelikli izler");
        }

        /* Liste motordaki izleme listesinden süzülüyor; yıldız
           oraya işlendikten sonra tazelenir. Altı saniyelik
           piyasa turunu beklemek, yıldıza dokunup listeye bakan
           kullanıcıya "eklenmedi" gibi görünür. */
        saveFavorites().then(() => loadMarket());

        updateFocusStar();
        vibrate(12);
    }

    function updateFocusStar() {
        const button = $("focus-star");
        const active = state.favorites.has(state.focus.symbol);

        button.textContent = active ? "★" : "☆";
        button.classList.toggle("on", active);
    }

    // ----------------------------------------------------------
    // Odak ekranı
    // ----------------------------------------------------------

    function findListRow(symbol) {
        if (!state.market) return null;

        const pools = [
            state.market.gainers,
            state.market.losers,
            state.market.volume_leaders,
        ];

        for (const pool of pools) {
            const found = (pool || []).find(
                (item) => item.symbol === symbol
            );

            if (found) return found;
        }

        return null;
    }

    function openFocus(symbol, trader = false) {
        traderMode = trader;
        $("focus").classList.toggle("trade-mode",trader);
        $("mode-name").textContent = trader ? "Trader" : "Analiz";
        selectNav(trader ? "trader" : "focus");
        document.body.classList.add("coin-open");
        $("focus-body").scrollTop = 0;
        $("trade-summary").textContent = "";
        if (trader) setTimeout(refreshTrades,0);
        state.focus.symbol = symbol;
        state.lastFocus = symbol;
        state.focus.data = null;
        state.focus.lastPrice = 0;

        /* Coin değişince önceki coinin izleri silinir.

           İmza sıfırlanmazsa yeni coinin analizi eskisiyle aynı
           imzayı üretirse ekran "değişmedi" sanıp eski gövdeyi
           bırakır. İmleç ve seviye şeridi de eski coine aitti;
           ikisi de yeni coinin verisiyle yeniden kurulmalı. */
        state.focus.signature = "";
        state.focus.cursor = null;
        state.focus.tab = "ozet";
        state.focus.counter = false;

        const levels = $("chart-levels");

        if (levels) {
            levels.innerHTML = "";
            levels.hidden = true;
        }

        const panel = $("focus");
        panel.classList.add("open");
        panel.setAttribute("aria-hidden", "false");
        syncBackState();

        $("focus-symbol").textContent = symbol.replace("USDT", " / USDT");

        // Liste verisi elimizde: fiyat ekranı beklemeden dolar,
        // derin analiz arkadan gelir.
        const seed = findListRow(symbol);

        $("focus-name").textContent = seed
            ? coinName(seed.base_asset)
            : "yükleniyor…";

        $("focus-content").innerHTML = `
            <div class="price-hero">
                ${coinLogo(seed?.base_asset || symbol.replace(/USDT$/, ""), 32)}
                <div>
                    <div class="price-value">
                        ${seed ? price(seed.price, seed.price_precision) : "—"}
                    </div>
                    <div class="faint">derin analiz hazırlanıyor…</div>
                </div>
                ${
                    seed
                        ? `<span class="pill ${
                              seed.change_percent >= 0 ? "positive" : "danger"
                          }">${percent(seed.change_percent)}</span>`
                        : ""
                }
            </div>
            <div class="skeleton" style="height:260px"></div>
            <div class="skeleton" style="height:120px"></div>
            <div class="skeleton" style="height:180px"></div>
        `;

        updateFocusStar();
        vibrate(8);

        loadFocus();

        startFocusStream(symbol);
        startFocusTimers();
    }

    /** Odak ekranının sorguları. Emir defteri saniyede bir yenilenir. */
    /* Tam analiz saate değil **mum kapanışına** bağlıdır.

       Analiz yalnızca kapanmış mumlarla yapılır; en kısa vade
       15 dakikalıksa tahmin ancak 15 dakikada bir değişebilir.
       Sabit 45 saniyelik tur, aynı sonucu bir mum boyunca yirmi
       kez indirip ekranı yirmi kez baştan kuruyordu — kullanıcının
       "aksıyor" dediği şey buydu. Defter zaten bu kurala uyuyordu,
       odak ekranı uymuyordu.

       Bir sonraki kapanıştan hemen sonrasına kurulur; pay bırakılır
       ki borsanın mumu yazması beklensin. */
    const CLOSE_MARGIN_MS = 3000;
    const MIN_ANALYSIS_GAP_MS = 20000;
    const MAX_ANALYSIS_GAP_MS = 15 * 60 * 1000;

    function intervalMs(interval) {
        const match = /^(\d+)([mhdw])$/.exec(interval || "");

        if (!match) return 15 * 60 * 1000;

        const size = parseInt(match[1], 10);

        const unit = {
            m: 60000,
            h: 3600000,
            d: 86400000,
            w: 604800000,
        }[match[2]];

        return size * unit;
    }

    function shortestForecastInterval() {
        const data = state.focus.data;
        const horizons = (data && data.forecast && data.forecast.horizons)
            ? data.forecast.horizons
            : null;

        if (!horizons) return "15m";

        let smallest = null;

        Object.keys(horizons).forEach((key) => {
            const step = intervalMs(horizons[key].interval);

            if (smallest === null || step < smallest.step) {
                smallest = { step: step, interval: horizons[key].interval };
            }
        });

        return smallest ? smallest.interval : "15m";
    }

    function nextAnalysisDelay() {
        const step = intervalMs(shortestForecastInterval());
        const now = nowMs();

        const until = step - (now % step) + CLOSE_MARGIN_MS;

        return Math.max(
            MIN_ANALYSIS_GAP_MS,
            Math.min(until, MAX_ANALYSIS_GAP_MS)
        );
    }

    function scheduleFullAnalysis() {
        clearTimeout(timers.focusFull);

        timers.focusFull = setTimeout(async () => {
            await loadFocus();

            // Odak hâlâ açıksa bir sonraki kapanışa kurulur.
            if (state.focus.symbol && timers.focusLive) {
                scheduleFullAnalysis();
            }
        }, nextAnalysisDelay());
    }

    function startFocusTimers() {
        stopFocusTimers();

        timers.focusLive = setInterval(loadFocusLive, REFRESH.focusLive);
        timers.focusBook = setInterval(loadBookLive, REFRESH.focusBook);

        scheduleFullAnalysis();
    }

    function stopFocusTimers() {
        clearInterval(timers.focusLive);
        clearInterval(timers.focusBook);
        clearTimeout(timers.focusFull);

        timers.focusLive = null;
        timers.focusBook = null;
        timers.focusFull = null;
    }

    function closeFocus() {
        traderMode = false;
        document.body.classList.remove("coin-open");
        selectNav(state.view);
        const panel = $("focus");
        panel.classList.remove("open");
        panel.setAttribute("aria-hidden", "true");
        syncBackState();

        state.focus.symbol = null;

        if (state.mode === "local" && window.SBApi) {
            SBApi.stopFocusStream();
        }

        stopFocusTimers();
    }

    // Canlı akış: fiyat, defter ve mum borsadan anında gelir.
    function startFocusStream(symbol) {
        if (state.mode !== "local" || !window.SBApi) return;

        const key = state.focus.interval;
        SBApi.startFocusStream(symbol, periods.source(key), (patch) => {
            if (key !== state.focus.interval) return;
            if (state.focus.symbol !== symbol) return;

            applyStreamPatch(patch);
        });
    }

    function streamIsLive() {
        if (state.mode !== "local" || !window.SBApi) return false;

        const status = SBApi.streamStatus();

        return Boolean(status && status.focus_open);
    }

    function applyStreamPatch(patch) {
        const data = state.focus.data;

        if (!data) return;

        if (patch.ticker) {
            data.ticker = patch.ticker;
            updatePriceHero(data);
        }

        if (patch.order_book) {
            data.order_book = patch.order_book;

            if (patch.tape) data.tape = patch.tape;

            updateOrderBook(data);
        }

        if (patch.trade_summary) {
            data.trade_summary = patch.trade_summary;
            data.trades = patch.trades || data.trades;
            updateOrderBook(data);
        }

        if (patch.candle) {
            periods.merge(data,state.focus.interval,[patch.candle]);
            drawChart();
        }
    }

    let focusRequest = 0;
    async function loadFocus() {
        const symbol = state.focus.symbol;

        if (!symbol) return;

        const request = ++focusRequest;
        const key = state.focus.interval;
        try {
            const data = {...await api(
                `/api/coin/${symbol}?interval=${periods.source(key)}`
            )};

            if (request !== focusRequest || state.focus.symbol !== symbol || key !== state.focus.interval) return;

            periods.merge(data,key,toCandles(data.candles),true);

            /* Değişmediyse ekrana dokunma.

               renderFocus tüm gövdeyi baştan kuruyor: tuval yeni
               bir eleman oluyor, grafik bir an boşalıyor, emir
               defteri sıçrıyor ve elde tutulan imleç kayboluyor.
               Aynı sonucu yeniden çizmek bunların hepsini bedava
               yapıyordu. Mumlar yine tazelenir — yalnızca yeniden
               çizilir, yeniden kurulmaz. */
            const signature = analysisSignature(data);
            const same =
                state.focus.data && signature === state.focus.signature;

            state.focus.data = data;
            state.focus.signature = signature;

            if (same) {
                drawChart();
                // gövde kurulmaz; yalnız fiyat şeridi ve defter tazelenir
                updatePriceHero(data);
                updateOrderBook(data);
                return;
            }

            renderFocus(data);
        } catch (error) {
            if (request !== focusRequest || state.focus.symbol !== symbol || key !== state.focus.interval) return;

            if (!state.focus.data) {
                $("focus-content").innerHTML =
                    `<div class="error">${escapeHtml(error.message)} <button id="focus-retry">Tekrar dene</button></div>` +
                    (traderMode ? '<div id="trades"></div>' : "");
                $("focus-retry").onclick = loadFocus;
                if (traderMode) { paintTrades(); refreshTrades(); }
            } else {
                toast(error.message);
            }
        }
    }

    async function loadFocusLive() {
        const symbol = state.focus.symbol;

        if (!symbol || !state.focus.data) return;

        // Akış açıkken veri zaten geliyor.
        if (streamIsLive()) return;

        try {
            const key = state.focus.interval;
            const live = await api(
                `/api/live/${symbol}?interval=${periods.source(key)}`
            );

            if (state.focus.symbol !== symbol) return;

            if (key === state.focus.interval) applyLive(live);
        } catch (error) {
            /* canlı güncelleme başarısızsa sessiz geç */
        }
    }

    /**
     * Defter saniyede bir yenilenir. Akış açıkken zaten anlık
     * geldiği için istek atılmaz; kapalıyken bu devreye girer.
     */
    async function loadBookLive() {
        const symbol = state.focus.symbol;

        if (!symbol || !state.focus.data) return;

        if (streamIsLive()) return;

        // Önceki istek dönmediyse üstüne yenisi atılmaz.
        if (state.focus.bookBusy) return;

        state.focus.bookBusy = true;

        try {
            const book = await api(`/api/book/${symbol}`);

            if (state.focus.symbol !== symbol) return;

            const data = state.focus.data;

            data.order_book = book.order_book;
            data.trades = book.trades;
            data.trade_summary = book.trade_summary;

            updateOrderBook(data);
        } catch (error) {
            /* defter yenilenemezse sessiz geç */
        } finally {
            state.focus.bookBusy = false;
        }
    }

    function applyLive(live) {
        const data = state.focus.data;

        data.ticker = live.ticker;
        data.order_book = live.order_book;
        data.trades = live.trades;
        data.trade_summary = live.trade_summary;

        // Son mumu güncelle, yeni mum açıldıysa ekle.
        periods.merge(data,state.focus.interval,toCandles(live.candles));
        updatePriceHero(data);
        drawChart();
        updateOrderBook(data);
    }

    function updatePriceHero(data) {
        const node = $("hero-price");

        if (!node) return;

        const value = data.ticker.price;
        const previous = state.focus.lastPrice;

        node.textContent = price(value, data.price_precision);

        if (previous && value !== previous) {
            node.classList.remove("flash-up", "flash-down");
            void node.offsetWidth;
            node.classList.add(value > previous ? "flash-up" : "flash-down");
        }

        state.focus.lastPrice = value;

        const change = $("hero-change");

        if (change) {
            change.textContent = percent(data.ticker.change_percent);
            change.className = `pill ${
                data.ticker.change_percent >= 0 ? "positive" : "danger"
            }`;
        }

        const marker = $("range-marker");

        if (marker) {
            marker.style.left = `${Math.max(
                0,
                Math.min(98, data.ticker.range_position * 100)
            )}%`;
        }
    }

    // ----------------------------------------------------------
    // Odak içeriği
    // ----------------------------------------------------------

    /* Orion içinde mi? Orion EK BOT'u aynı adreste (signalbot.local)
       açar ama EK BOT'un kendi köprüsünü (SignalBotNative) vermez.
       Trader sekmesi, karga, Orion kataloğu ve /__controls yalnız
       Orion'da vardır; tek başına EK BOT'ta ve tarayıcıda gizlenir
       (`.orion-only`). EK BOT kendisi emir göndermez. */
    const IN_ORION = location.hostname === "signalbot.local" && !window.SignalBotNative;
    document.documentElement.classList.toggle("in-orion", IN_ORION);

    const periods = window.EkChart;
    const INTERVALS = Object.keys(periods.intervals);
    if (!INTERVALS.includes(state.focus.interval)) state.focus.interval = "5m";
    const spanName = {short:"4 saat", medium:"2 gün", long:"10 gün"};
    const displayMoney = (n, digits=2) => Number.isFinite(n)
        ? n.toLocaleString("tr-TR", {maximumFractionDigits:digits, minimumFractionDigits:2}) : "—";
    const nativeView = async name => {
        const response = await fetch("/__" + name, {cache:"no-store", headers:{"X-Orion-View":"1"}});
        if (!response.ok) throw Error("Yerel veri alınamadı");
        return response.json();
    };

    let loadingCatalog = false;
    async function catalog(force = false) {
        if (loadingCatalog || !IN_ORION) return;
        loadingCatalog = true;
        const info = $("catalog-info");
        if (force) info.textContent = "Katalog yenileniyor…";
        try {
            const response = await nativeView(force ? "catalog-refresh" : "catalog");
            const entries = response.assets || response;
            const count = SBLogos.install(entries);
            const stateLabel = {
                updated: "Binance kataloğu yenilendi",
                saved: "Kayıtlı katalog",
                bundled: "Dahili katalog",
                stale: "Güncelleme başarısız · Son kayıt kullanılıyor",
                recent: "Son dakika içinde güncellendi"
            }[response.status] || "Yerel katalog";
            const stamp = response.updatedAt > 0
                ? " · " + new Date(response.updatedAt).toLocaleString("tr-TR", {
                    day:"2-digit", month:"2-digit", hour:"2-digit", minute:"2-digit"
                }) : "";
            info.textContent = count ? stateLabel + " · " + count + " varlık" + stamp
                                     : "Dahili simgeler kullanılıyor.";
            if (state.market) { renderMarketList(); renderPicks(); renderEnterable(); }
            const data = state.focus.data;
            if (data && state.focus.symbol) {
                $("focus-name").textContent = coinName(data.base_asset);
                const logo = document.querySelector("#focus-body .price-hero .coin-logo");
                if (logo) logo.outerHTML = coinLogo(data.base_asset, 32);
            }
        } catch (_) {
            $("catalog-info").textContent = "Güncelleme bekliyor. Yerel simgeler korunuyor.";
        } finally { loadingCatalog = false; }
    }

    let traderMode = false, tradeGroup = "open", tradeBook = "medium", snapshot = null;
    let refreshing = false, refreshAgain = false;
    const tradeLabels = {...spanName, main:"Binance Global", test:"Deneme ağı"};
    function selectNav(name) {
        document.querySelectorAll("#tabbar button").forEach(el => {
            const selected = name === el.dataset.view;
            el.classList.toggle("active", selected);
            if (selected) el.setAttribute("aria-current","page");
            else el.removeAttribute("aria-current");
        });
    }

    async function refreshTrades() {
        if (!IN_ORION || document.hidden) return;
        const inReport = state.view === "score" && !$("account-report").hidden;
        if (!inReport && state.view !== "settings" && !(traderMode && state.focus.symbol)) return;
        if (refreshing) { refreshAgain = true; return; }
        refreshing = true;
        try { snapshot = await nativeView("trader"); }
        catch (_) { snapshot = null; }
        finally { refreshing = false; }
        if (refreshAgain) { refreshAgain = false; return refreshTrades(); }
        if (state.view === "score" && !$("account-report").hidden) paintAccount();
        if (state.view === "settings") {
            const shadow = snapshot?.running === true && snapshot.simulationOnly === true;
            const ready = ["running","simulationOnly","needsControls","approved"].every(k => typeof snapshot?.[k] === "boolean");
            const blocked = !ready || snapshot.running || snapshot.needsControls || snapshot.approved;
            $("simulation-state").textContent = shadow ? "Çalışıyor" : !ready ? "Bilinmiyor" : blocked ? "Kilitli" : "Kapalı";
            $("simulation-control").dataset.mode = shadow ? "on" : blocked ? "locked" : "off";
            $("simulation-help").textContent = shadow ? "Sanal bakiye kullanılıyor. Durdurmak geçmişi silmez."
                : !ready ? "Hesap durumu doğrulanamadı. Başlatma kilitli."
                : snapshot.needsControls ? "Açık pozisyon veya sonuçlanmamış emir var. Önce borsa işlemlerini kontrol et."
                : snapshot.running ? "Borsa hizmeti açıkken sanal oturum başlatılamaz."
                : snapshot.approved ? "Önce Binance işlem izinlerinden kayıtlı işlem onayını geri al."
                : "Sanal bakiye ile canlı fiyatları izler. Borsaya emir göndermez.";
            $("simulation-options").hidden = !shadow;
            $("exchange-state").textContent = shadow ? "Sanal Trader çalışırken gerçek işlem kontrolleri kilitli."
                : !ready ? "Durumu Android ayarlarından kontrol et."
                : traderStatus(snapshot);
            const settings = $("exchange-settings");
            settings.hidden = shadow;
            if (shadow) settings.removeAttribute("href");
            else settings.setAttribute("href", "/__controls");
            $("simulation-command").innerHTML = simulationAction(snapshot);
            if ($("trade-retry")) $("trade-retry").onclick = refreshTrades;
        }
        paintTrades();
    }

    window.addEventListener("ek-trader-state", refreshTrades);

    function traderStatus(data) {
        if (typeof data?.serviceLabel === "string" && data.serviceLabel) return data.serviceLabel;
        return data?.running === false ? "Trader kapalı" : "Oturum doğrulanamadı";
    }

    function simulationAction(status) {
        if (status?.running === true && status.simulationOnly === true)
            return '<a class="sim-action stop" href="/__simulation/stop">Sanal Trader’ı durdur</a>';
        if (!["running","simulationOnly","needsControls","approved"].every(k => typeof status?.[k] === "boolean"))
            return '<button type="button" id="trade-retry">Tekrar dene</button>';
        if (status.running || status.simulationOnly || status.needsControls || status.approved)
            return '<button type="button" disabled>Başlatma kilitli</button>';
        return '<a class="sim-action" href="/__simulation/start">Sanal Trader’ı başlat</a>';
    }

    function paintTrades() {
        const holder = $("trades"), header = $("trade-summary");
        if (!header || !traderMode) return;
        const books = snapshot?.books || {};
        const book = books[tradeBook];
        const live = tradeBook === "main" || tradeBook === "test";
        const keys = Object.keys(tradeLabels).filter(k => spanName[k] || k === "main" || books[k] || k === tradeBook);
        header.innerHTML = `
            <div class="trade-head"><select aria-label="Görüntülenen hesap ve vade" id="trade-account">
                ${keys.map(k=>`<option value="${k}" ${tradeBook===k?"selected":""}>${spanName[k]?"Sanal · ":""}${tradeLabels[k]}</option>`).join("")}
            </select></div>
            <small>Hizmet · ${escapeHtml(traderStatus(snapshot))}</small>
            <div class="trade-head">
                <span>${live?"Kalan bütçe":"Sanal nakit"} <b>${displayMoney(book?.cash ?? (live ? null : snapshot?.startBalance))} USDT</b></span>
            </div>
            <div class="trade-head">
                <span>Bugün kapanan <b class="${book ? changeClass(book.day):""}">${displayMoney(book?.day)}</b></span>
                <span>Açık K/Z <b class="${Number.isFinite(book?.openPnl) ? changeClass(book.openPnl):""}">${displayMoney(book?.openPnl)}</b></span>
            </div>
            ${snapshot?.lastTick ? "<small>Son tur "+timeAgo(snapshot.lastTick)+"</small>" : ""}
            ${live ? '<small>Hesap görünümü · İşlem onayı Android ayarlarında</small>' : ""}`;
        $("trade-account").onchange = e => { tradeBook = e.target.value; paintTrades(); renderChartCaption(); };
        if (!holder) return;
        const rows = book?.rows || [];
        const groups = {open:"Pozisyonlar", pending:"Bekleyen", past:"Geçmiş"};
        holder.innerHTML = `<div class="m-tabs">${Object.keys(groups).map(k =>
            `<button data-group="${k}" class="${k===tradeGroup?"chosen":""}">${groups[k]} ${rows.filter(t=>t.group===k).length}</button>`).join("")}</div>
            ${rows.filter(t=>t.group===tradeGroup).map(t=>{
                const symbol = escapeHtml(t.symbol);
                return `<button class="trade-line" data-pair="${symbol}">
                    <strong class="trade-pair">${coinLogo(t.symbol.replace(/USDT$/, ""),24)}${symbol}</strong>
                    ${t.uncertain?"Durum belirsiz":t.time?escapeHtml(timeAgo(t.time))+" · "+displayMoney(t.pnl)+" USDT":""}
                    <span>${spanName[t.horizon] || "—"} · Giriş ${t.entry ? displayMoney(t.entry,8):"—"} · Hedef ${displayMoney(t.target,8)} · Stop ${displayMoney(t.stop,8)}</span>
                </button>`;
            }).join("") || '<p class="m-hint">Bu bölümde kayıt yok.</p>'}
            <a class="m-route" href="/__controls">${snapshot?.simulationOnly ? "İzleme sıklığı ve sonuçlar" : "Performans, sınırlar ve elle alım"} <span>›</span></a>`;
        holder.querySelectorAll("[data-group]").forEach(el=>el.onclick=()=>{tradeGroup=el.dataset.group;paintTrades();});
        holder.querySelectorAll("[data-pair]").forEach(el=>el.onclick=()=>openFocus(el.dataset.pair,true));
    }

    function indicatorLines(data) {
        const xs = data.candles.filter(c=>c.close_time < Date.now());
        if (xs.length < 51 || !window.SBIndicators) return "";
        const prices = xs.map(x=>x.close), I = window.SBIndicators;
        const rows = [
            ["RSI (14)",I.rsiSeries(prices,14),"#9954db"],
            ["EMA 20",I.emaSeries(prices,20),"#ed9700"],
            ["EMA 50",I.emaSeries(prices,50),"#4384d9"],
            ["ATR (14)",xs.slice(-24).map((_,i)=>I.atr(xs.slice(0,xs.length-23+i),14)),"var(--text)"]
        ];
        return '<div class="card"><b>Teknik göstergeler · '+ periods.intervals[data.interval]+'</b>'+rows.map(([label,line,color])=>{
            const vals = line.filter(Number.isFinite).slice(-24);
            const min = Math.min(...vals), range = Math.max(...vals)-min || 1;
            const points = vals.map((v,i)=>i*4+","+(22-(v-min)/range*20)).join(" ");
            return `<div class="m-ind"><span>${label}</span><svg viewBox="0 0 94 24"><polyline points="${points}" fill="none" stroke="${color}" stroke-width="1.6"/></svg><b>${displayMoney(vals[vals.length-1],label.startsWith("RSI")?2:data.price_precision)}</b></div>`;
        }).join("")+'</div>';
    }

    const unread = new Set();
    let onlyNew = false;
    function mobileEvents() {
        $("orion-home").onclick=()=>{if(state.focus.symbol)closeFocus();showView("market");};
        $("catalog-retry").onclick=()=>catalog(true);
        catalog();
        setInterval(()=>{if(!document.hidden)catalog();},3600000);
        if (IN_ORION) setInterval(refreshTrades,15000);
        document.addEventListener("visibilitychange",()=>{if(!document.hidden)refreshTrades();});
        const palette = $("palette");
        const media = matchMedia("(prefers-color-scheme: dark)");
        function colors(mode) {
            localStorage.setItem("ek.themeMode",mode);
            applyTheme(mode==="system" ? (media.matches?"dark":"light") : mode);
            palette.querySelectorAll("button").forEach(b=>b.classList.toggle("chosen",b.dataset.color===mode));
        }
        palette.onclick=e=>{if(e.target.dataset.color) colors(e.target.dataset.color);};
        media.addEventListener?.("change",()=>{if(localStorage.getItem("ek.themeMode")==="system")colors("system");});
        const saved=localStorage.getItem("ek.themeMode");
        colors(["light","dark","system"].includes(saved)?saved:currentTheme());
        $("ledger").onclick=e=>{
            if(!e.target.dataset.ledger)return;
            $("view-score").classList.toggle("stats",e.target.dataset.ledger==="stats");
            $("ledger").querySelectorAll("button").forEach(b=>b.classList.toggle("chosen",b===e.target));
            switchReport("signals");
        };
        $("report-tabs").onclick=e=>{
            if (e.target.dataset.account) switchReport(e.target.dataset.account);
        };
        $("report-term").innerHTML=Object.keys(spanName).map(k=>`<option value="${k}">${spanName[k]}</option>`).join("");
        $("report-term").value="medium";
        $("report-term").onchange=paintAccount;
        $("alert-filter").onclick=e=>{
            if(!e.target.dataset.alert)return;
            onlyNew=e.target.dataset.alert==="new";
            $("alert-filter").querySelectorAll("button").forEach(b=>b.classList.toggle("chosen",b===e.target));
            renderAlerts();
        };
    }

    /* Ekranın yeniden kurulmasını gerektiren her şey.

       Fiyat ve emir defteri buraya girmez: onlar zaten akıştan
       yerinde güncelleniyor. Buraya giren şey "tahminin kendisi
       değişti mi" sorusunun yanıtı. */
    function analysisSignature(data) {
        try {
            return JSON.stringify([
                data.symbol,
                data.forecast,
                data.rules,
                data.futures && data.futures.label,
                data.quotes && data.quotes.label,
                data.timeframes && data.timeframes.label,
                data.data_quality && data.data_quality.confidence,
                data.interval,
            ]);
        } catch (error) {
            // İmza üretilemiyorsa her turda yeniden çiz.
            return String(Math.random());
        }
    }

    /* Özet: yön ile kural kararı **ayrı** iki satır.

       Ekranda "GÜÇLÜ YUKARI" ile "UZAK DUR" iki ayrı kartta,
       birbirinden habersiz duruyordu. İkisi farklı sorunun
       cevabı: yön "fiyat nereye gidiyor", kural kararı "bu
       coine kural kararı". Bir coin yukarı gidiyor olabilir ve
       yine de aşırı uzamış, ince ya da veri kalitesi düşük
       olduğu için girilmemesi gerekebilir. Yan yana konunca
       çelişki gibi görünen şey, aslında iki bilgidir — ve
       yukarı yön beklentisi bir giriş onayı değildir.

       Engelin gerçek nedeni motorun kendi çıktısından okunur
       (engelleyen kuralın adı ve metni); burada yeni bir
       gerekçe üretilmez. */
    function summaryCards(data) {
        const forecast = data.forecast;
        const consensus = forecast.consensus;
        const report = data.rules;

        const blockers = report
            ? report.rules.filter((item) => item.status === "block")
            : [];

        const verdict = report ? report.verdict : null;

        /* En önemli riskler: seçili vadenin riskleri. Vade
           seçimi Senaryo sekmesinde; özet onu izler. */
        const horizon = activeHorizon();
        const risks = horizon && !horizon.error ? horizon.risks : [];
        const entry = horizon?.entry_zone, target = horizon?.primary_targets?.[0];
        const fmt = n => Number.isFinite(n) ? price(n, data.price_precision) : "—";
        const levels = horizon && !horizon.error ? `
            <div class="signal-levels">
                <small>${spanName[state.focus.horizon]} · Tahmin seviyeleri</small>
                <div>Giriş bölgesi <b>${entry ? fmt(entry.low)+" – "+fmt(entry.high) : "—"}</b></div>
                <div>İlk hedef <b>${target?.zone_low != null && target.zone_high != null ? fmt(target.zone_low)+" – "+fmt(target.zone_high) : fmt(target?.price)}</b></div>
                <div>Geçersizleme <b>${fmt(horizon.invalidation?.price)}</b></div>
            </div>` : "";

        return `
            <div class="card">
                <div class="card-title">
                    <span>Özet</span>
                    <span class="faint">${escapeHtml(
                        data.base_asset
                    )}</span>
                </div>

                <div class="verdict-split">
                    <div class="vs-cell">
                        <small>Yön</small>
                        <span class="pill ${consensus.tone}">
                            ${escapeHtml(consensus.label)}
                        </span>
                        <em class="faint">fiyat beklentisi</em>
                    </div>

                    <div class="vs-cell">
                        <small>Sinyal durumu</small>
                        <span class="pill ${
                            verdict ? verdict.tone : "neutral"
                        }">
                            ${escapeHtml(verdict ? verdict.action : "—")}
                        </span>
                        <em class="faint">kural kararı</em>
                    </div>
                </div>

                ${levels}
                <p class="faint vs-note">
                    Bu ikisi ayrı sorudur. <b>Yön</b> fiyatın
                    nereye gittiğini, <b>kural kararı</b> bu coine
                    girilip girilmeyeceğini söyler. Yukarı yön
                    beklentisi <b>giriş onayı değildir</b>.
                </p>

                ${
                    blockers.length
                        ? `<div class="note danger vs-block">
                               <b>Engelin nedeni:</b>
                               ${blockers
                                   .map(
                                       (item) =>
                                           escapeHtml(item.title) +
                                           " — " +
                                           escapeHtml(item.detail || item.text || "")
                                   )
                                   .join("<br>")}
                           </div>`
                        : ""
                }

                <div class="note ${consensus.tone}">
                    ${escapeHtml(consensus.text)}
                    ${
                        data.analysis && data.analysis.summary
                            ? " " + escapeHtml(data.analysis.summary)
                            : ""
                    }
                </div>
            </div>

            ${renderRuleSummary(data)}

            <div id="rules-panel" hidden>${renderRules(data)}</div>

            ${
                risks.length
                    ? `<div class="card">
                           <div class="card-title">
                               <span>En önemli riskler</span>
                               <span class="faint">${escapeHtml(
                                   horizon.title
                               )}</span>
                           </div>
                           ${risks
                               .slice(0, 3)
                               .map(
                                   (risk) =>
                                       `<div class="note warning" style="margin-bottom:6px">${escapeHtml(
                                           risk
                                       )}</div>`
                               )
                               .join("")}
                       </div>`
                    : ""
            }

            ${renderHorizonSpread(forecast)}

            ${pastLinkCard(data)}
        `;
    }

    /* "Geçmiş tahminler": İsabet ekranında bu coinin kayıtları.

       Eski başlık "bot karnesi"ydi; karne kelimesi bir not
       veriyormuş gibi okunuyordu. Bağlantı yeni bir analiz
       başlatmaz, yalnızca zaten yazılmış kayıtları açar. */
    function pastLinkCard(data) {
        const record =
            SBApi && SBApi.symbolRecord
                ? SBApi.symbolRecord(data.symbol)
                : null;

        const closed = record ? record.closed : 0;
        const open = record ? record.open : 0;

        return `
            <button type="button" class="past-link" id="past-link">
                <span>
                    <strong>Geçmiş tahminler</strong>
                    <em class="faint">${escapeHtml(
                        data.base_asset
                    )} · ${closed} sonuçlanmış${
            open ? " · " + open + " açık" : ""
        }</em>
                </span>
                <span class="faint">aç ›</span>
            </button>
        `;
    }

    function bindPastLink(data) {
        const button = $("past-link");

        if (!button) return;

        button.addEventListener("click", () => {
            /* İsabet ekranı bu coine süzülmüş açılır. Süzgeç
               defterin kendisine dokunmaz: yalnızca gösterilen
               kümeyi daraltır. */
            updateScore({ symbol: data.symbol });

            closeFocus();
            showView("score");
        });
    }

    const DEEP_TABS = [
        ["ozet", "Sinyal"],
        ["senaryo", "Tahmin"],
        ["teknik", "Detay"],
    ];

    /* Sekme gövdesi.

       Dördü de `state.focus.data` üzerinden çizilir: sekme
       değiştirmek analiz çalıştırmaz, defterе kayıt yazmaz ve
       ağa istek atmaz. Seçili vade (`state.focus.horizon`)
       sekmeler arasında korunur — Senaryo sekmesinden çıkıp
       dönmek vadeyi sıfırlamaz. */
    function renderDeepPanel() {
        const panel = $("deep-panel");
        const data = state.focus.data;

        if (!panel || !data) return;

        const tab = state.focus.tab;
        $("focus").dataset.section = tab;
        if (traderMode) { paintTrades(); return; }

        if (tab === "senaryo") {
            panel.innerHTML = `
                <div class="picker-row">
                    <span class="picker-label">Tahmin vadesi</span>

                    <div class="chips" id="horizon-chips">
                        ${["short", "medium", "long"]
                            .map((key) => {
                                const horizon =
                                    data.forecast.horizons[key];

                                return `
                                    <button class="chip ${
                                        key === state.focus.horizon
                                            ? "active"
                                            : ""
                                    }" data-horizon="${key}">${escapeHtml(
                                    spanName[key] || (horizon ? horizon.title : key)
                                )}</button>
                                `;
                            })
                            .join("")}
                    </div>
                </div>

                <div id="horizon-panel"></div>
            `;

            bindHorizonChips();
            renderHorizon();
        } else if (tab === "teknik") {
            panel.innerHTML = `
                ${indicatorLines(data)}
                ${technicalCards()}

                <div class="card">
                    <div class="card-title"><span>Göstergeler</span></div>
                    <div id="indicator-panel"></div>
                </div>

                ${renderTimeframes(data)}
                ${renderMarketLink(data)}
                ${renderFutures(data)}
                ${renderQuotes(data)}

                <div class="card">
                    <div class="card-title"><span>Kaynaklar</span></div>
                    <div class="grid-3">
                        <a class="stat" href="${
                            data.links.binance
                        }" target="_blank" rel="noopener">
                            <small>Ana kaynak</small>
                            <strong>Binance</strong>
                        </a>
                        <a class="stat" href="${
                            data.links.tradingview
                        }" target="_blank" rel="noopener">
                            <small>Grafik</small>
                            <strong>TradingView</strong>
                        </a>
                        <a class="stat" href="${
                            data.links.coinmarketcap
                        }" target="_blank" rel="noopener">
                            <small>Veri</small>
                            <strong>CMC</strong>
                        </a>
                    </div>
                </div>
            `;
            renderIndicators(data);
            bindIndicatorHelp();
        } else {
            panel.innerHTML = summaryCards(data);
            bindRuleSummary();
            bindPastLink(data);
        }
    }

    function bindHorizonChips() {
        const chips = $("horizon-chips");

        if (!chips) return;

        pressFeedback(chips);

        chips.querySelectorAll(".chip").forEach((chip) => {
            chip.addEventListener("click", () => {
                state.focus.horizon = chip.dataset.horizon;

                chips
                    .querySelectorAll(".chip")
                    .forEach((item) =>
                        item.classList.toggle(
                            "active",
                            item === chip
                        )
                    );

                // Vade değişti: grafik de o vadenin senaryosunu
                // çizmeli. Ağdan yeni mum istenmez.
                renderHorizon();
                renderChartCaption();
                drawChart();
            });
        });
    }

    function bindDeepTabs() {
        const bar = $("deep-tabs");

        if (!bar) return;

        pressFeedback(bar);

        bar.querySelectorAll(".deep-tab").forEach((button) => {
            button.addEventListener("click", () => {
                if (state.focus.tab === button.dataset.tab) return;

                state.focus.tab = button.dataset.tab;

                bar.querySelectorAll(".deep-tab").forEach((item) => {
                    const on = item === button;

                    item.classList.toggle("on", on);
                    item.setAttribute("aria-selected", on ? "true" : "false");
                });

                renderDeepPanel();

                $("focus-body").scrollTop = 0;
                drawChart();
            });
        });
    }

    function renderFocus(data) {
        const timing = data.timing || {};

        $("focus-name").textContent = coinName(data.base_asset);

        /* Dilim, hacim ve analiz süresi künyeden kalkmadı:
           grafiğin üstündeki şeride taşındı (bkz. chart-cap). */
        state.focus.caption =
            `${periods.intervals[data.interval]} mum • hacim ` +
            `${compact(data.ticker.quote_volume)} $` +
            (timing.total_ms ? ` • analiz ${duration(timing.total_ms)}` : "");

        const forecast = data.forecast;
        const consensus = forecast.consensus;

        $("focus-content").innerHTML = `
            <div class="price-hero">
                ${coinLogo(data.base_asset, 32)}
                <div>
                    <div class="price-value" id="hero-price">
                        ${price(data.ticker.price, data.price_precision)}
                    </div>
                    <div class="faint">
                        24 sa · ${price(data.ticker.low, data.price_precision)}
                        – ${price(data.ticker.high, data.price_precision)}
                    </div>
                </div>

                <span class="pill ${
                    data.ticker.change_percent >= 0 ? "positive" : "danger"
                }" id="hero-change">
                    ${percent(data.ticker.change_percent)}
                </span>
            </div>

            <div class="range-bar">
                <i id="range-marker" style="left: ${Math.max(
                    0,
                    Math.min(98, data.ticker.range_position * 100)
                )}%"></i>
            </div>

            <!-- Mum aralığı ile analiz vadesi ayrı etiketlenir.

                 İkisi de "vade" gibi okunuyordu: kullanıcı
                 grafikte 1m seçince kısa vade tahmininin de
                 1m'ye döndüğünü sanıyordu. Oysa vade tahminleri
                 kendi dilimlerini kullanır; buradaki seçim
                 yalnızca mumları indirir. -->
            <div class="picker-row">
                <div class="chips" id="interval-chips"
                     aria-label="Mum aralığı">
                    ${INTERVALS.map(
                        (item) => `
                            <button class="chip ${
                                item === data.interval ? "active" : ""
                            }" data-interval="${item}">${periods.intervals[item]}</button>
                        `
                    ).join("")}
                </div>
            </div>

            <!-- Grafik künyesi: hangi mum, hangi vade.

                 Tasarımda grafiğin üstünde tek satır künye ve
                 sağ köşede büyüt düğmesi. Dilim / hacim / analiz
                 süresi bilgisi başlıktan buraya taşındı. -->
            <div class="chart-cap">
                <span class="chart-cap-main" id="chart-cap">—</span>

                <button type="button" class="chart-icon" id="chart-expand"
                    aria-label="Grafiği büyüt">⛶</button>
            </div>

            <div class="chart-wrap" id="chart-wrap">
                <div class="chart-readout" id="chart-readout" hidden></div>

                <canvas id="chart"></canvas>

                <!-- Tam ekran kapatma düğmesi tuvalin **içinde**
                     kalır: araç satırı tam ekranda örtülür ve
                     kapatma düğmesinden başka çıkış olmaması
                     sıkışma yaratır. Yalnızca tam ekranda
                     görünür. -->
                <button type="button" class="chart-close"
                    id="chart-close"
                    aria-label="Tam ekrandan çık">✕</button>

                <!-- Tam ekranda dilim seçici.

                     Seçici grafiğin dışında duruyordu; tam ekran
                     sayfayı örtünce 1m–4h tamamen erişilemez
                     oluyordu. Yatayda grafiğe bakarken dilim
                     değiştirmek asıl istenen şeydir. -->
                <div class="chips chart-intervals" id="chart-intervals">
                    ${INTERVALS.map(
                        (item) => `
                            <button class="chip ${
                                item === data.interval ? "active" : ""
                            }" data-interval="${item}">${periods.intervals[item]}</button>
                        `
                    ).join("")}
                </div>

            </div>

            <!-- Seviye künyesi: tuvalin değil, grafiğin altında. -->
            <div class="chart-levels" id="chart-levels" hidden></div>

            <!-- Grafik denetimleri.

                 Yatay kayan bir satırda sondaki düğmeler ekran
                 dışında kalıyor ve bulunamıyordu. Artık sürekli
                 kullanılan mum sayısı solda duruyor; üç katman
                 düğmesi "Katmanlar" menüsünde ve menü açıkken
                 hepsi tam genişlikte, adıyla görünüyor. -->
            <div class="chart-tools">
                <div class="chart-zoom" id="chart-zoom">
                    <button type="button" data-zoom="out"
                        aria-label="Daha az mum">−</button>
                    <span id="chart-zoom-label">70 mum</span>
                    <button type="button" data-zoom="in"
                        aria-label="Daha çok mum">+</button>
                </div>

                <details class="chart-menu" id="chart-menu">
                    <summary>
                        <span>Katmanlar</span>
                        <em id="chart-menu-count"></em>
                    </summary>

                    <div class="chart-menu-body">
                        <button type="button" class="chart-tool"
                            id="chart-trace" aria-pressed="false">
                            Geçmiş tahminlerin izi
                        </button>

                        <button type="button" class="chart-tool"
                            id="chart-counter" aria-pressed="false">
                            Karşı yön senaryosu
                        </button>

                        <button type="button" class="chart-tool"
                            id="chart-all" aria-pressed="false">
                            Tüm seviyeleri sığdır
                        </button>
                    </div>
                </details>
            </div>

            <div class="card">
                <div class="card-title">
                    <span>Emir defteri</span>
                    <span class="pill neutral" id="book-live">—</span>
                </div>
                <div id="book-panel"></div>
            </div>

            <!-- Derin analiz sekmeleri.

                 Emir defterinin altındaki içerik on bir kartlık
                 tek bir sütundu: bir bilgiyi bulmak için ekranı
                 defalarca kaydırmak gerekiyordu. Aynı kartlar
                 dört başlıkta toplandı. Sekme yalnızca
                 **görünümü** değiştirir: veri zaten indirilmiş,
                 tahmin yeniden üretilmez, deftere kayıt yazılmaz,
                 ağa istek gitmez.

                 Emir defteri bilerek sekmelerin dışında: fiyat,
                 grafik ve defter üstte sabit bir sıra. -->
            <div class="deep-tabs" id="deep-tabs" role="tablist">
                ${DEEP_TABS.map(
                    ([key, label]) => `
                        <button type="button"
                                class="deep-tab${
                                    key === state.focus.tab ? " on" : ""
                                }"
                                role="tab"
                                data-tab="${key}"
                                aria-selected="${key === state.focus.tab}">
                            ${escapeHtml(label)}
                        </button>
                    `
                ).join("")}
            </div>

            <div id="deep-panel"></div>

            <p class="disclaimer">
                Tahminler olasılık hesabıdır; kesin fiyat vaadi
                değildir. Kendi riskinizi yönetin.
            </p>
        `;

        const body = $("focus-body");
        body.querySelector(".price-hero").before($("deep-tabs"));
        const book = $("book-panel").parentElement;
        const toggle = document.createElement("button");
        toggle.className = "book-toggle";
        toggle.textContent = "Kademeler";
        toggle.onclick = () => {
            const full = book.classList.toggle("expanded");
            toggle.textContent = full ? "Özet" : "Kademeler";
            toggle.setAttribute("aria-expanded", String(full));
        };
        book.querySelector(".card-title").appendChild(toggle);
        toggle.setAttribute("aria-controls", "book-panel");
        toggle.setAttribute("aria-expanded", "false");
        book.classList.add("order-panel");
        if (traderMode) {
            book.insertAdjacentHTML("afterend",'<div id="trades"></div>');
        } else {
            book.before($("deep-panel"));
        }
        renderChartCaption();

        bindZoom();
        bindCursor();
        bindFullscreen();
        bindTrace();
        bindCounter();
        bindAllLevels();
        renderLayerCount();

        bindIntervals();
        bindDeepTabs();

        state.focus.lastPrice = data.ticker.price;

        renderOrderBook(data);

        // Sekme gövdesi: seçili sekme neyse o çizilir. Analiz
        // yeniden çalışmaz, defter yazılmaz, ağa istek gitmez.
        renderDeepPanel();

        drawChart();
    }

    function renderRuleSummary(data) {
        const report = data.rules;

        if (!report) return "";

        const blocked = report.rules.filter(
            (item) => item.status === "block"
        ).length;

        const failed = report.failed.length;

        return `
            <button class="rule-summary" id="rule-summary">
                <span class="pill ${report.verdict.tone}">
                    ${escapeHtml(report.verdict.action)}
                </span>
                <span class="faint">
                    kural ${report.score.toFixed(0)}/${report.threshold.toFixed(
            0
        )} ·
                    ${report.passed.length} geçti ·
                    ${failed} zayıf${blocked ? " · " + blocked + " engel" : ""}
                </span>
                <span class="faint" id="rule-summary-toggle">ayrıntı ›</span>
            </button>
        `;
    }

    function bindRuleSummary() {
        const button = $("rule-summary");
        const panel = $("rules-panel");
        const toggle = $("rule-summary-toggle");

        if (!button || !panel) return;

        button.addEventListener("click", () => {
            panel.hidden = !panel.hidden;

            if (toggle) {
                toggle.textContent = panel.hidden
                    ? "ayrıntı ›"
                    : "gizle ‹";
            }
        });
    }

    // ----------------------------------------------------------
    // Borsa fiyatları — tek kaynak değil
    // ----------------------------------------------------------

    // Logolar uygulamanın içinde çizilir; dışarıdan görsel
    // indirilmez, böylece APK tek başına çalışır.
    const EXCHANGE_BADGES = {
        binance: { color: "#f0b90b", mark: "B", ink: "#1e2329" },
        okx: { color: "#1f2937", mark: "O", ink: "#ffffff" },
        bybit: { color: "#f7a600", mark: "Y", ink: "#1e2329" },
        kucoin: { color: "#24ae8f", mark: "K", ink: "#ffffff" },
        mexc: { color: "#1972f5", mark: "M", ink: "#ffffff" },
        gate: { color: "#2354e6", mark: "G", ink: "#ffffff" },
    };

    function exchangeBadge(key, name) {
        const badge = EXCHANGE_BADGES[key] || {
            color: "#8c8f95",
            mark: (name || key || "?").charAt(0).toUpperCase(),
            ink: "#ffffff",
        };

        return `
            <svg class="ex-logo" viewBox="0 0 24 24"
                 role="img" aria-label="${escapeHtml(name || key)}">
                <rect width="24" height="24" rx="7"
                      fill="${badge.color}"></rect>
                <text x="12" y="16.5" text-anchor="middle"
                      font-size="12" font-weight="700"
                      fill="${badge.ink}"
                      font-family="inherit">${escapeHtml(
                          badge.mark
                      )}</text>
            </svg>
        `;
    }

    /**
     * Piyasa lokomotifi satırı.
     *
     * Bir altcoinin kendi grafiği ne söylerse söylesin, BTC sert
     * hareket ettiğinde çoğu parite onu takip eder. Bağ zayıfsa
     * bu da söylenir: o coin kendi grafiğiyle hareket ediyordur
     * ve BTC'nin yönü onun için bilgi taşımaz.
     */
    function renderMarketLink(data) {
        const link = data.market_link;

        if (!link) return "";

        const tone =
            link.direction > 0
                ? "positive"
                : link.direction < 0
                ? "danger"
                : "neutral";

        const label =
            link.direction > 0
                ? "YUKARI ÇEKİYOR"
                : link.direction < 0
                ? "AŞAĞI ÇEKİYOR"
                : "YÖN DAYATMIYOR";

        return `
            <div class="card">
                <div class="card-title">
                    <span>Piyasa lokomotifi · BTC</span>
                    <span class="pill ${tone}">${label}</span>
                </div>

                <div class="grid-3">
                    <div class="stat">
                        <small>BTC hareketi</small>
                        <strong class="${changeClass(
                            link.reference_change
                        )}">${
            link.reference_change >= 0 ? "+" : ""
        }${link.reference_change.toFixed(2)}%</strong>
                    </div>
                    <div class="stat">
                        <small>Korelasyon</small>
                        <strong>${link.correlation.toFixed(2)}</strong>
                    </div>
                    <div class="stat">
                        <small>Beta</small>
                        <strong>${link.beta.toFixed(2)}</strong>
                    </div>
                </div>

                <div class="note ${tone}">${escapeHtml(link.text)}</div>
            </div>
        `;
    }

    function renderQuotes(data) {
        const quotes = data.quotes;

        if (!quotes) return "";

        if (!quotes.available) {
            return `
                <div class="card">
                    <div class="card-title">
                        <span>Borsa fiyatları</span>
                        <span class="pill neutral">tek kaynak</span>
                    </div>
                    <div class="faint">
                        ${escapeHtml(
                            quotes.reason ||
                                "Karşılaştırma yapılamadı."
                        )}
                    </div>
                </div>
            `;
        }

        const precision = data.price_precision;

        const rows = quotes.quotes
            .map((row) => {
                const diff = row.is_reference
                    ? "referans"
                    : percent(row.diff_percent, 2);

                const tone = row.is_reference
                    ? "neutral"
                    : row.diff_percent >= 0
                    ? "positive"
                    : "danger";

                return `
                    <div class="ex-row${
                        row.is_reference ? " reference" : ""
                    }">
                        ${exchangeBadge(row.exchange, row.name)}
                        <span class="ex-name">${escapeHtml(
                            row.name
                        )}</span>
                        <span class="ex-price">${price(
                            row.price,
                            precision
                        )}</span>
                        <span class="pill ${tone}">${escapeHtml(
                            diff
                        )}</span>
                    </div>
                `;
            })
            .join("");

        return `
            <div class="card">
                <div class="card-title">
                    <span>Borsa fiyatları</span>
                    <span class="pill ${quotes.tone}">${escapeHtml(
                        quotes.label
                    )}</span>
                </div>

                <div class="ex-list">${rows}</div>

                ${quotes.notes
                    .map(
                        (note) =>
                            `<div class="faint" style="margin-top:6px">${escapeHtml(
                                note
                            )}</div>`
                    )
                    .join("")}

                <div class="faint" style="margin-top:6px">
                    Analiz Binance Global verisiyle yapılır; diğer
                    borsalar yalnızca fiyatın sağlamasıdır.
                </div>
            </div>
        `;
    }

    function renderTimeframes(data) {
        const frames = data.timeframes;

        if (!frames || !frames.available) return "";

        /* Ok yerine çubuk.

           Üç ok "hangi dilim ne kadar ters bakıyor" sorusunu
           yanıtlamıyordu; hepsi aynı büyüklükte görünüyor ve
           ayrımı yalnızca renk taşıyordu. Çubuk ortadan başlar:
           sağa taşan yükseliş, sola taşan düşüş, uzunluk trendin
           gücü. On beş dakikada alım işareti varken gün
           grafiğinin hâlâ düşüşte olduğunu görmek o sinyali
           bambaşka okutur. */
        const cells = frames.frames
            .map((frame) => {
                const strength = Math.max(
                    0.04,
                    Math.min(1, Math.abs(frame.strength || 0))
                );

                const width = strength * 50;

                const color =
                    frame.direction === "up"
                        ? "var(--green)"
                        : frame.direction === "down"
                        ? "var(--red)"
                        : "var(--muted)";

                const left =
                    frame.direction === "down" ? 50 - width : 50;

                const separation = frame.separation_percent || 0;

                return `
                    <div class="tf-bar-row">
                        <em>${escapeHtml(frame.interval)}</em>

                        <span class="tf-track">
                            <i class="tf-mid"></i>
                            <i class="tf-fill" style="
                                left: ${left.toFixed(1)}%;
                                width: ${width.toFixed(1)}%;
                                background: ${color}"></i>
                        </span>

                        <b style="color: ${color}">${
                            separation >= 0 ? "+" : "−"
                        }${Math.abs(separation).toFixed(2)}</b>
                    </div>
                `;
            })
            .join("");

        const tone =
            frames.dominant === "up"
                ? "positive"
                : frames.dominant === "down"
                ? "danger"
                : "neutral";

        return `
            <div class="card">
                <div class="card-title">
                    <span>Zaman dilimi uyumu</span>
                    <span class="pill ${tone}">${escapeHtml(
                        frames.label
                    )}</span>
                </div>

                <div class="tf-bars">${cells}</div>

                ${frames.notes
                    .map(
                        (note) =>
                            `<div class="faint" style="margin-top:6px">${escapeHtml(
                                note
                            )}</div>`
                    )
                    .join("")}
            </div>
        `;
    }

    function renderFutures(data) {
        const context = data.futures;

        if (!context) return "";

        if (!context.available) {
            return `
                <div class="card">
                    <div class="card-title">
                        <span>Vadeli piyasa</span>
                        <span class="pill neutral">yok</span>
                    </div>
                    <div class="faint">
                        ${escapeHtml(
                            context.reason ||
                                "Bu parite için vadeli veri yok."
                        )}
                    </div>
                </div>
            `;
        }

        const stats = [
            [
                "Fonlama",
                `${context.funding_percent.toFixed(3)}%`,
                context.funding_percent >= 0 ? "down" : "up",
            ],
            [
                "Yıllık karşılığı",
                `${context.funding_annual_percent.toFixed(1)}%`,
                "",
            ],
            [
                "Açık pozisyon",
                percent(context.open_interest_change_percent, 1),
                context.open_interest_change_percent >= 0 ? "up" : "down",
            ],
            [
                "Long / Short",
                context.long_short_ratio
                    ? context.long_short_ratio.toFixed(2)
                    : "—",
                "",
            ],
        ];

        return `
            <div class="card">
                <div class="card-title">
                    <span>Vadeli piyasa</span>
                    <span class="pill ${context.tone}">
                        ${escapeHtml(context.label)}
                    </span>
                </div>

                <div class="grid-2">
                    ${stats
                        .map(
                            ([label, value, tone]) => `
                                <div class="stat">
                                    <small>${escapeHtml(label)}</small>
                                    <strong class="${tone}">
                                        ${escapeHtml(value)}
                                    </strong>
                                </div>
                            `
                        )
                        .join("")}
                </div>

                <div style="margin-top: 10px">
                    ${context.notes
                        .map(
                            (note) =>
                                `<div class="driver">
                                     <span class="pill ${context.tone}">•</span>
                                     <span>${escapeHtml(note)}</span>
                                 </div>`
                        )
                        .join("")}
                </div>

                <div class="faint" style="margin-top: 8px">
                    Kaldıraçlı tarafın konumlanması spot fiyat için
                    öncü göstergedir; burada vadeli işlem yapılmaz.
                </div>
            </div>
        `;
    }

    const RULE_ICONS = {
        pass: "✓",
        fail: "✕",
        block: "⛔",
        info: "ℹ",
    };

    const RULE_TONES = {
        pass: "positive",
        fail: "neutral",
        block: "danger",
        info: "neutral",
    };

    /* Veri güveninin olasılığa koyduğu tavan.

       analysis/quality.py ve web/engine/quality.js ile aynı
       eşikler; burada yalnızca kullanıcıya gösterilir. Motor
       kararı zaten kendi tarafında veriyor, bu bir kopya
       hesaplama değil, aynı eşiklerin okunması. */
    function probabilityCeiling(score) {
        if (window.SBQuality && window.SBQuality.probabilityCeiling) {
            return window.SBQuality.probabilityCeiling(score);
        }

        // Motor yoksa aynı formül: 50 + 45 × güven.
        const trust = Math.max(0, Math.min(100, score)) / 100;

        return 50 + 45 * trust;
    }

    function renderRules(data) {
        const report = data.rules;

        if (!report) return "";

        const quality = data.data_quality || {};

        const freshness = (quality.reports || [])
            .map(
                (item) =>
                    `${item.interval}: ${item.closed_count} kapalı mum` +
                    (item.gaps ? `, ${item.gaps} boşluk` : "") +
                    (item.outliers && item.outliers.count
                        ? `, ${item.outliers.count} aykırı baskı`
                        : "")
            )
            .join(" • ");

        const trust = quality.confidence;

        // Veri güveni: tahminin güveni bunu aşamaz. Puan tek
        // başına bir şey anlatmaz, neden düştüğü anlatır.
        /* Gerekçeler kaç puan götürdüğüyle birlikte listelenir.

           Puan hesaplanıyor, gerekçeler üretiliyor ve tahminin
           güvenini gerçekten kısıyordu — ama ekranda tek bir sayı
           olarak duruyordu. "Neden 72" sorusunun yanıtı kodun
           içinde kalıyordu. */
        const trustBlock = trust
            ? `
                <div class="rule-score">
                    <span class="faint">
                        Veri güveni ${escapeHtml(trust.level)}
                        (${trust.score} / 100)
                    </span>
                    <span class="meter">
                        <i class="${
                            trust.score >= 70 ? "up" : "down"
                        }" style="width: ${Math.min(
                  100,
                  Math.max(2, trust.score)
              )}%"></i>
                    </span>
                </div>

                ${
                    trust.reasons && trust.reasons.length
                        ? trust.reasons
                              .map(
                                  (item) => `
                            <div class="trust-why">
                                <span>${escapeHtml(item.text)}</span>
                                <b>−${Math.round(item.penalty)}</b>
                            </div>
                        `
                              )
                              .join("")
                        : `<div class="trust-why ok">
                               <span>Tazelik, delik, aykırı baskı,
                               saat ve borsa farkı: hepsi temiz.</span>
                               <b>tam</b>
                           </div>`
                }

                ${
                    trust.score < 100
                        ? `<div class="trust-cap">
                               Bu puan yüzünden hedef olasılığı
                               en çok
                               <b>%${Math.round(
                                   probabilityCeiling(trust.score)
                               )}</b>
                               olabilir.
                           </div>`
                        : ""
                }
            `
            : "";

        const repairs = quality.repairs || [];

        const repairNote = repairs.length
            ? `Aykırı baskı onarıldı: ${escapeHtml(
                  repairs
                      .map(
                          (item) =>
                              `${item.interval} (${item.count} mum)`
                      )
                      .join(", ")
              )}. Yalnızca fitil sınırlandı; açılış ve kapanış
              değişmedi, grafik ham veriyi gösterir.`
            : "";

        const clock = quality.clock || {};

        const clockNote =
            clock.measured && Math.abs(clock.skew_ms || 0) >= 5000
                ? `Cihaz saati borsadan ${Math.round(
                      Math.abs(clock.skew_ms) / 1000
                  )} sn sapıyor; mum kapanışı borsa saatine göre
                  okunuyor.`
                : "";

        return `
            <div class="card">
                <div class="card-title">
                    <span>Bot kuralları</span>
                    <span class="pill ${report.verdict.tone}">
                        ${escapeHtml(report.verdict.action)}
                    </span>
                </div>

                <div class="note ${report.verdict.tone}">
                    ${escapeHtml(report.verdict.summary)}
                </div>

                ${trustBlock}

                <div class="rule-score">
                    <span class="faint">
                        Kural puanı ${report.score.toFixed(0)} /
                        eşik ${report.threshold.toFixed(0)}
                    </span>
                    <span class="meter">
                        <i class="${
                            report.score >= report.threshold ? "up" : "down"
                        }" style="width: ${Math.min(
            100,
            Math.max(2, report.score)
        )}%"></i>
                    </span>
                </div>

                <div class="rule-list">
                    ${report.rules
                        .map(
                            (item) => `
                                <div class="rule ${item.status}">
                                    <span class="pill ${
                                        RULE_TONES[item.status]
                                    }">${RULE_ICONS[item.status] || "•"}</span>
                                    <span>
                                        <strong>${escapeHtml(
                                            item.code
                                        )} · ${escapeHtml(item.title)}</strong>
                                        <span class="faint"> — ${escapeHtml(
                                            item.detail
                                        )}</span>
                                    </span>
                                </div>
                            `
                        )
                        .join("")}
                </div>

                <div class="faint" style="margin-top: 8px">
                    Analiz yalnızca kapanmış mumlarla yapılır.
                    ${escapeHtml(freshness)}
                    ${repairNote ? `<br>${repairNote}` : ""}
                    ${clockNote ? `<br>${clockNote}` : ""}
                </div>
            </div>
        `;
    }

    function activeHorizon() {
        const data = state.focus.data;

        if (!data) return null;

        return data.forecast.horizons[state.focus.horizon] || null;
    }

    /* Senaryo şeridi: "şu an neredeyim".

       Grafikteki seviyeler doğru ama fiyatın onlara göre nerede
       durduğunu ancak mumları takip ederek anlıyorsunuz. Bu şerit
       fiyatı giriş, hedef ve geçersizleme arasına tek boyutta
       yerleştirir — bildirim gelip telefonu cebinizden
       çıkardığınızda bakılacak tek yer burasıdır. */
    function scenarioLadder(horizon, data) {
        const price_now = data.ticker.price;
        const digits = data.price_precision;

        const invalidation = horizon.invalidation
            ? horizon.invalidation.price
            : 0;

        const targets = (horizon.primary_targets || []).slice(0, 2);
        const zone = horizon.entry_zone;

        if (!price_now || !invalidation || !targets.length) return "";

        // Ölçek: tüm seviyeleri ve fiyatı kapsayan aralık, iki
        // ucunda pay ile — çizgiler kenara yapışmasın.
        const values = [price_now, invalidation].concat(
            targets.map((target) => target.price)
        );

        if (zone && zone.low && zone.high) {
            values.push(zone.low, zone.high);
        }

        const high = Math.max(...values);
        const low = Math.min(...values);
        const span = high - low || high * 0.01 || 1;

        const pad = span * 0.12;
        const top = high + pad;
        const bottom = low - pad;

        const place = (value) =>
            ((top - value) / (top - bottom)) * 100;

        const gap = (value) =>
            price_now ? ((value - price_now) / price_now) * 100 : 0;

        const rows = [];

        targets.forEach((target, index) => {
            rows.push({
                at: place(target.price),
                rank: 1 - index * 0.1,
                color: horizon.primary_direction === "up"
                    ? "var(--green)"
                    : "var(--red)",
                text: price(target.price, digits),
            });
        });

        if (zone && zone.high > zone.low) {
            rows.push({
                at: place((zone.low + zone.high) / 2),
                rank: 3,
                color: "var(--blue)",
                text: "GİRİŞ",
            });
        }

        rows.push({
            at: place(invalidation),
            rank: 4,
            color: "var(--amber)",
            text: price(invalidation, digits),
        });

        /* Etiketler çakışırsa önem sırasına göre elenir.

           Fiyat senaryodan uzaklaşınca seviyeler bir noktada
           toplanıyor ve etiketler üst üste biniyor; hiçbiri
           okunmuyor. Grafikteki kuralın aynısı: geçersizleme ve
           giriş kalır, hedef elenir — çizgi yine çizilir. */
        const MIN_CAP_GAP = 11;

        rows.sort((left, right) => right.rank - left.rank);

        /* Fiyat etiketi her zaman kazanır: şeridin varlık sebebi
           o. Diğerleri onun etrafından elenir — giriş bölgesi
           fiyata çok yakınsa iki etiket üst üste binerdi. */
        const placed = [place(price_now)];

        rows.forEach((row) => {
            row.showCap = !placed.some(
                (other) => Math.abs(other - row.at) < MIN_CAP_GAP
            );

            if (row.showCap) placed.push(row.at);
        });

        // Fiyat çizgisi her zaman etiketli: en önemlisi o.
        const nearest = targets[0];

        return `
            <div class="card ladder-card">
                <div class="ladder-top">
                    <b>${price(price_now, digits)}</b>
                    <span>${escapeHtml(horizon.title)}</span>
                </div>

                <div class="ladder-track">
                    ${
                        zone && zone.high > zone.low
                            ? `<i class="ladder-zone" style="
                                   top: ${place(zone.high).toFixed(1)}%;
                                   height: ${(
                                       place(zone.low) - place(zone.high)
                                   ).toFixed(1)}%"></i>`
                            : ""
                    }

                    ${rows
                        .map(
                            (row) => `
                        <i class="ladder-line" style="
                            top: ${row.at.toFixed(1)}%;
                            border-color: ${row.color}"></i>
                        ${
                            row.showCap
                                ? `<span class="ladder-cap" style="
                                       top: ${row.at.toFixed(1)}%;
                                       background: ${row.color}"
                                   >${escapeHtml(row.text)}</span>`
                                : ""
                        }
                    `
                        )
                        .join("")}

                    <i class="ladder-now" style="
                        top: ${place(price_now).toFixed(1)}%"></i>
                    <span class="ladder-now-cap" style="
                        top: ${place(price_now).toFixed(1)}%"
                    >${price(price_now, digits)}</span>
                </div>

                <div class="ladder-legend">
                    <span>hedefe ${percent(gap(nearest.price))}</span>
                    <span>geçersizlemeye ${percent(gap(invalidation))}</span>
                </div>
            </div>
        `;
    }

    function renderHorizon() {
        const panel = $("horizon-panel");
        const horizon = activeHorizon();
        const data = state.focus.data;

        if (!panel || !horizon) return;

        if (horizon.error) {
            panel.innerHTML = `
                <div class="card">
                    <div class="error">${escapeHtml(horizon.error)}</div>
                </div>
            `;
            return;
        }

        const precision = data.price_precision;

        /* Kadran tek bir şeyi gösterir: **güven puanı**. Bu bir
           olasılık değildir, ölçülmez ve kalibrasyona girmez; o yüzden
           yüzde işareti taşımaz ve adı "puan"dır (sahibin onayı
           2026-12-30). K9 eşiği aynen kalır.

           Eskiden halkanın dolgusu `probability_up`, ortasındaki
           sayı ise `confidence`'tı — aynı kadranda birbiriyle
           ilgisiz iki büyüklük. Üstelik dolgunun kaynağı olan
           yüzde hiçbir yerde ölçülmüyordu. Yön zaten sağdaki
           rozette yazılı; halka onun rengini alır. */
        const trust = clampPercent(horizon.confidence);
        const arc = (trust / 100) * 360;

        const dialColor =
            horizon.tone === "positive"
                ? "var(--green)"
                : horizon.tone === "danger"
                ? "var(--red)"
                : "var(--muted)";

        /* Yön ortadan başlayan bir çubukla gösterilir: sağa
           taşan yukarı, sola taşan aşağı, uzunluk gücü.

           Eskiden burada "↑ %76 / %24 ↓" yazan bir olasılık
           çubuğu vardı. O yüzde `50 + eğilim × 0,42` idi —
           eğilim puanının kılık değiştirmiş hâli, hiçbir yerde
           ölçülmeyen bir iddia. Puan puan olarak yazılıyor. */
        const score = Math.max(
            -100,
            Math.min(100, horizon.direction_score || 0)
        );

        const biasWidth = Math.max(1, (Math.abs(score) / 100) * 50);
        const biasLeft = score >= 0 ? 50 : 50 - biasWidth;

        panel.innerHTML = `
            ${scenarioLadder(horizon, data)}

            ${riskRewardStrip(horizon, data)}

            <div class="card">
                <div class="card-title">
                    <span>${escapeHtml(horizon.title)} • ${escapeHtml(
            horizon.duration_text
        )}</span>
                    <span class="pill ${horizon.tone}">
                        ${escapeHtml(horizon.direction_label)}
                    </span>
                </div>

                <div class="verdict">
                    <div class="gauge" title="Güven puanı: 0–100 arası bir puan; ölçülmüş bir olasılık değildir." style="background: conic-gradient(
                        ${dialColor} 0deg ${arc}deg,
                        var(--line) ${arc}deg 360deg
                    )">
                        <div class="gauge-value">
                            <b>${Math.round(horizon.confidence)}</b>
                            <span>${
                                horizon.raw_confidence >
                                horizon.confidence
                                    ? "güven puanı ⓘ"
                                    : "güven puanı"
                            }</span>
                        </div>
                    </div>

                    <div style="flex: 1">
                        ${
                            horizon.raw_confidence > horizon.confidence
                                ? `<div class="faint" style="margin-bottom:6px">
                                       Veri güveni %${horizon.data_trust};
                                       güven puanı ${Math.round(
                                           horizon.raw_confidence
                                       )} yerine ${Math.round(
                                      horizon.confidence
                                  )} gösteriliyor.
                                   </div>`
                                : ""
                        }
                        <div class="tf-bar-row">
                            <em>eğilim</em>
                            <span class="tf-track">
                                <i class="tf-mid"></i>
                                <i class="tf-fill" style="
                                    left: ${biasLeft.toFixed(1)}%;
                                    width: ${biasWidth.toFixed(1)}%;
                                    background: ${dialColor}"></i>
                            </span>
                            <b style="color: ${dialColor}">${
                                score >= 0 ? "+" : "−"
                            }${Math.abs(score).toFixed(0)}</b>
                        </div>

                        <div class="faint" style="margin-top:6px">
                            Eğilim bir <b>puandır</b>, olasılık değil.
                            Ölçülen tek olasılık hedefin kendisininkidir
                            — hedefe geçersizlemeden önce varma.
                        </div>

                        <div class="faint" style="margin-top: 8px">
                            Beklenen aralık
                            ${price(horizon.expected_range.low, precision)}
                            – ${price(horizon.expected_range.high, precision)}
                            (±${horizon.expected_range.move_percent.toFixed(2)}%)
                        </div>
                    </div>
                </div>

                <div class="note ${horizon.tone}">
                    ${escapeHtml(horizon.summary)}
                </div>
            </div>

            ${
                horizon.entry_zone &&
                horizon.entry_zone.high > horizon.entry_zone.low
                    ? `
                <div class="card">
                    <div class="card-title">
                        <span>Giriş bölgesi</span>
                        <span class="faint">
                            genişlik %${horizon.entry_zone.width_percent.toFixed(
                                2
                            )}
                        </span>
                    </div>

                    <div class="zone-range">
                        <span class="zone-edge">${price(
                            horizon.entry_zone.low,
                            precision
                        )}</span>
                        <span class="zone-bar"></span>
                        <span class="zone-edge">${price(
                            horizon.entry_zone.high,
                            precision
                        )}</span>
                    </div>

                    <div class="faint">
                        ${escapeHtml(horizon.entry_zone.text)}
                    </div>
                </div>`
                    : ""
            }

            <!-- Hedefler **tek yön**: seçili senaryonun yönü.

                 Eskiden yukarı ve aşağı hedefler iki ayrı kart
                 olarak yan yana duruyordu; hangisinin bu
                 senaryoya ait olduğu yazmıyordu. Karşı yön
                 aşağıda, kapalı bir bölümde ve "karşı senaryo"
                 diye adlandırılmış olarak duruyor. -->
            <div class="card">
                <div class="card-title">
                    <span>${
                        horizon.primary_direction === "up"
                            ? "Yukarı hedef bölgeleri"
                            : "Aşağı hedef bölgeleri"
                    }</span>
                    <span class="faint">sınırdan önce varma</span>
                </div>

                ${renderTargets(
                    horizon.primary_direction === "up"
                        ? horizon.up_targets
                        : horizon.down_targets,
                    horizon.primary_direction,
                    precision
                )}

                <p class="faint target-note">
                    Yüzde, <b>hedefe geçersizlemeden önce varma</b>
                    olasılığıdır — fiyatın oraya bir gün uğrama
                    ihtimali değil. Aşağıdaki <b>veri güveni</b> ve
                    <b>eğilim puanı</b> bundan ayrı iki ölçüdür.
                </p>
            </div>

            <div class="card">
                <div class="card-title"><span>Senaryo sınırı</span></div>

                <div class="note ${
                    horizon.primary_direction === "up" ? "danger" : "positive"
                }">
                    <strong>${price(
                        horizon.invalidation.price,
                        precision
                    )}</strong>
                    (${percent(horizon.invalidation.distance_percent)}) —
                    ${escapeHtml(horizon.invalidation.text)}
                </div>
            </div>

            <details class="card score-more">
                <summary>
                    <span>Karşı senaryo</span>
                    <em class="sum-value">${escapeHtml(
                        horizon.primary_direction === "up"
                            ? "aşağı"
                            : "yukarı"
                    )}</em>
                </summary>

                <div class="score-more-body">
                    <p>
                        Fiyat beklenenin tersine giderse hangi
                        bölgeler devreye girer. Bu <b>ikinci bir
                        tahmin değildir</b>: botun tahmini
                        yukarıdaki senaryodur, deftere yazılan da
                        odur.
                    </p>

                    ${renderTargets(
                        horizon.counter_targets ||
                            (horizon.primary_direction === "up"
                                ? horizon.down_targets
                                : horizon.up_targets),
                        horizon.primary_direction === "up" ? "down" : "up",
                        precision
                    )}

                    ${
                        counterInvalidation(horizon)
                            ? `<div class="note neutral" style="margin-top:8px">
                                   <b>Karşı senaryonun sınırı:</b>
                                   ${price(
                                       counterInvalidation(horizon).price,
                                       precision
                                   )}
                                   (${percent(
                                       counterInvalidation(horizon)
                                           .distance_percent
                                   )})
                               </div>`
                            : `<div class="note warning" style="margin-top:8px">
                                   Motor bu analiz için karşı yönün
                                   geçersizlemesini üretmedi; sınır
                                   <b>gösterilmiyor</b>. Uydurulmuş
                                   bir fiyat yazmaktansa eksikliği
                                   söylemek doğrudur.
                               </div>`
                    }
                </div>
            </details>
        `;
    }

    /* Teknik sekmesi: tahmini belirleyen etkenler + formasyonlar.

       Göstergeler ve zaman dilimi uyumu panelden ayrı çizilir;
       ikisi de veriye değil görünüme ait. */
    function technicalCards() {
        const horizon = activeHorizon();

        if (!horizon || horizon.error) {
            return `
                <div class="card">
                    <div class="faint">
                        Bu vade için teknik ayrıntı üretilemedi.
                    </div>
                </div>
            `;
        }

        return `
            <div class="card">
                <div class="card-title">
                    <span>Tahmini neler belirliyor</span>
                    <span class="faint">${escapeHtml(horizon.title)}</span>
                </div>
                ${horizon.drivers
                    .map((driver) => {
                        const positive = driver.impact >= 0;

                        return `
                            <div class="driver">
                                <span class="sign ${
                                    positive ? "pill positive" : "pill danger"
                                }">${positive ? "+" : "−"}</span>
                                <span>
                                    <strong>${escapeHtml(driver.name)}</strong>
                                    <span class="faint"> — ${escapeHtml(
                                        driver.note
                                    )}</span>
                                </span>
                            </div>
                        `;
                    })
                    .join("")}
                ${renderFactorList(horizon)}
            </div>

            ${renderPatterns(horizon)}
        `;
    }

    /* Kararın bütün gerekçeleri: ilk beşin dışında kalan etkenler de
       gerçek katkılarıyla açılır. Katkısı sıfır olan "etkisiz" yazılır;
       hesaplanan hiçbir etken gizli kalmaz. */
    function renderFactorList(horizon) {
        const list = horizon.factor_list || [];
        const rest = list.slice((horizon.drivers || []).length);

        if (!rest.length) return "";

        return `
            <details class="factor-list">
                <summary>Bütün etkenler (${list.length})</summary>
                ${rest
                    .map((factor) => {
                        const value = Number(factor.impact) || 0;
                        const mark = Math.abs(value) < 0.005
                            ? "etkisiz"
                            : (value > 0 ? "+" : "−") +
                              Math.abs(value).toFixed(2);

                        return `
                            <div class="driver">
                                <span class="faint">${mark}</span>
                                <span>
                                    <strong>${escapeHtml(factor.name)}</strong>
                                    <span class="faint"> — ${escapeHtml(
                                        factor.note
                                    )}</span>
                                </span>
                            </div>
                        `;
                    })
                    .join("")}
            </details>
        `;
    }

    /* Göstergeye dokununca ne olduğu ve o anki değeri açılır.

       "Stok. RSI 44" bir sayıdır; ne ölçtüğünü bilmeyen için
       hiçbir şey anlatmaz. Açıklama kartın içinde açılır,
       başka ekrana gitmez. */
    const INDICATOR_HELP = {
        RSI:
            "Göreli güç. 0–100 arası; 70 üstü alım tarafının " +
            "yorulduğuna, 30 altı satış tarafının yorulduğuna " +
            "işaret sayılır. Tek başına yön kararı vermez.",
        "Stok. RSI":
            "RSI'ın kendi aralığındaki yeri. RSI'dan daha hızlı " +
            "tepki verir, bu yüzden daha çok yanlış sinyal üretir.",
        ADX:
            "Eğilimin gücü — yönü değil. 25 üstü belirgin bir " +
            "eğilim, 20 altı yatay piyasa sayılır.",
        EMA20:
            "Son 20 mumun üstel ortalaması. Fiyatın kısa vadeli " +
            "dengesi; fiyat üstündeyse kısa vadeli alıcı hâkim.",
        EMA50:
            "Son 50 mumun üstel ortalaması. EMA20 ile dizilimi " +
            "eğilimin yönünü verir.",
        VWAP:
            "Hacimle ağırlıklı ortalama fiyat. Gün içinde işlem " +
            "yapanların ortalama maliyeti sayılır.",
        ATR:
            "Ortalama gerçek aralık: mumun tipik boyu. Hedef ve " +
            "geçersizleme mesafeleri buradan ölçeklenir.",
        "Hacim oranı":
            "Son hacmin kendi ortalamasına oranı. 1'in belirgin " +
            "üstü, hareketin hacimle desteklendiğini gösterir.",
        "Agresif alıcı":
            "Gerçekleşen işlemlerde piyasa emriyle alanların payı. " +
            "%50 üstü alıcının daha sabırsız olduğunu gösterir.",
        "OBV eğilimi":
            "Hacmin yönlü birikimi. Fiyat yükselirken OBV " +
            "yükselmiyorsa yükseliş hacimle doğrulanmıyor demektir.",
        "Defter dengesi":
            "Emir defterindeki alış ve satış derinliğinin farkı. " +
            "Anlık bir görüntüdür; tek başına delil sayılmaz.",
        Sıkışma:
            "Oynaklığın daralması. Düşük değer, ani ve iki yönlü " +
            "bir hareketin yaklaştığına işaret eder.",
    };

    function bindIndicatorHelp() {
        const panel = $("indicator-panel");

        if (!panel) return;

        panel.querySelectorAll(".stat").forEach((cell) => {
            const name = (
                cell.querySelector("small")
                    ? cell.querySelector("small").textContent
                    : ""
            ).trim();

            const help = INDICATOR_HELP[name];

            if (!help) return;

            cell.classList.add("has-help");
            cell.setAttribute("role", "button");
            cell.setAttribute("tabindex", "0");

            const open = () => {
                const existing = cell.querySelector(".stat-help");

                if (existing) {
                    existing.remove();
                    cell.classList.remove("open");
                    return;
                }

                panel
                    .querySelectorAll(".stat-help")
                    .forEach((node) => {
                        node.parentElement.classList.remove("open");
                        node.remove();
                    });

                const note = document.createElement("div");

                note.className = "stat-help";
                note.textContent = help;

                cell.appendChild(note);
                cell.classList.add("open");
            };

            cell.addEventListener("click", open);

            cell.addEventListener("keydown", (event) => {
                if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault();
                    open();
                }
            });
        });
    }

    function renderPatterns(horizon) {
        const formations =
            horizon.indicators && horizon.indicators.patterns;

        if (!formations || !formations.patterns.length) return "";

        const icons = { up: "▲", down: "▼", neutral: "◆" };

        return `
            <div class="card">
                <div class="card-title">
                    <span>Mum formasyonları</span>
                    <span class="pill ${
                        formations.bias > 0.15
                            ? "positive"
                            : formations.bias < -0.15
                            ? "danger"
                            : "neutral"
                    }">${escapeHtml(horizon.interval)}</span>
                </div>

                ${formations.patterns
                    .map(
                        (item) => `
                            <div class="driver">
                                <span class="pill ${
                                    item.direction === "up"
                                        ? "positive"
                                        : item.direction === "down"
                                        ? "danger"
                                        : "neutral"
                                }">${icons[item.direction] || "◆"}</span>
                                <span>
                                    <strong>${escapeHtml(
                                        item.name
                                    )}</strong>
                                    <span class="faint"> — ${escapeHtml(
                                        item.note
                                    )}${
                            item.age
                                ? " (" + item.age + " mum önce)"
                                : ""
                        }</span>
                                </span>
                            </div>
                        `
                    )
                    .join("")}
            </div>
        `;
    }

    function renderTargets(targets, direction, precision) {
        const sign = direction === "down" ? -1 : 1;

        if (!targets || !targets.length) {
            return '<div class="empty">Bu vadede anlamlı hedef bulunamadı.</div>';
        }

        return targets
            .map(
                (target) => `
                    <div class="target">
                        <span class="target-rank ${direction}">
                            ${escapeHtml(target.label)}
                        </span>

                        <span>
                            <span class="target-zone">
                                ${price(target.zone_low, precision)}
                                – ${price(target.zone_high, precision)}
                            </span>
                            <span class="target-source">
                                ${escapeHtml(
                                    target.sources.slice(0, 2).join(" • ")
                                )}
                            </span>
                        </span>

                        <span class="target-prob ${
                            direction === "up" ? "up" : "down"
                        }">
                            ${target.probability.toFixed(0)}%
                            <span class="meter">
                                <i style="width: ${target.probability}%"></i>
                            </span>
                            <span class="faint">
                                ${percent(sign * target.distance_percent)}
                            </span>
                        </span>
                    </div>
                `
            )
            .join("");
    }

    // ----------------------------------------------------------
    // Emir defteri — saniyelik güncellenir
    // ----------------------------------------------------------

    const BOOK_ROWS = 8;

    function mountOrderBook(data) {
        const panel = $("book-panel");

        if (!panel) return;

        const row = (side, index) => `
            <div class="book-line ${side}" data-side="${side}"
                 data-index="${index}">
                <i></i>
                <span class="book-price"></span>
                <span class="book-size"></span>
                <span class="book-total"></span>
            </div>
        `;

        const asks = [];
        const bids = [];

        for (let index = BOOK_ROWS - 1; index >= 0; index -= 1) {
            asks.push(row("ask", index));
        }

        for (let index = 0; index < BOOK_ROWS; index += 1) {
            bids.push(row("bid", index));
        }

        panel.innerHTML = `
            <div class="depth" id="book-depth">
                <div class="prob-up" id="book-bid-share"></div>
                <div class="prob-down" id="book-ask-share"></div>
            </div>

            <div id="best-levels"></div>
            <div class="book-head">
                <span>Fiyat</span>
                <span>Miktar</span>
                <span>Toplam</span>
            </div>

            <div class="book-stack">
                ${asks.join("")}

                <div class="book-mid">
                    <strong id="book-mid-price">—</strong>
                    <span class="faint" id="book-spread">—</span>
                </div>

                ${bids.join("")}
            </div>

            <div class="book-foot">
                <span class="faint">Son işlemlerde alıcı</span>
                <strong id="book-pressure">—</strong>
            </div>

            <div id="book-walls" class="faint"></div>

            <div id="tape-reading"></div>
        `;

        state.focus.book = {
            depthBid: $("book-bid-share"),
            depthAsk: $("book-ask-share"),
            mid: $("book-mid-price"),
            spread: $("book-spread"),
            pressure: $("book-pressure"),
            walls: $("book-walls"),
            rows: {},
            prices: {},
        };

        panel.querySelectorAll(".book-line").forEach((line) => {
            const key = line.dataset.side + line.dataset.index;

            state.focus.book.rows[key] = {
                line: line,
                bar: line.querySelector("i"),
                price: line.querySelector(".book-price"),
                size: line.querySelector(".book-size"),
                total: line.querySelector(".book-total"),
            };
        });
    }

    function updateOrderBook(data) {
        const refs = state.focus.book;
        const book = data.order_book;

        if (!refs || !book || !refs.mid || !refs.mid.isConnected) {
            mountOrderBook(data);
        }

        const view = state.focus.book;

        if (!view || !book) return;

        const precision = data.price_precision;

        // Derinlik oranı çubuğu
        view.depthBid.style.width = book.bid_percent + "%";
        view.depthBid.textContent =
            "ALIŞ " + book.bid_percent.toFixed(0) + "%";

        view.depthAsk.style.width = book.ask_percent + "%";
        view.depthAsk.textContent =
            book.ask_percent.toFixed(0) + "% SATIŞ";

        const fill = (side, levels) => {
            let cumulative = 0;

            const totals = levels.slice(0, BOOK_ROWS).map((level) => {
                cumulative += level.quantity;
                return cumulative;
            });

            const maxTotal = totals[totals.length - 1] || 1;

            for (let index = 0; index < BOOK_ROWS; index += 1) {
                const cell = view.rows[side + index];

                if (!cell) continue;

                const level = levels[index];

                if (!level) {
                    cell.line.style.visibility = "hidden";
                    continue;
                }

                cell.line.style.visibility = "visible";

                const text = price(level.price, precision);
                const key = side + index;

                // Değişen fiyatı bir an vurgula.
                if (view.prices[key] !== undefined
                    && view.prices[key] !== text) {

                    cell.line.classList.remove("flash");
                    void cell.line.offsetWidth;
                    cell.line.classList.add("flash");
                }

                view.prices[key] = text;

                cell.price.textContent = text;
                cell.size.textContent = compact(level.quantity);
                cell.total.textContent = compact(totals[index]);

                cell.bar.style.width =
                    Math.max(2, (totals[index] / maxTotal) * 100) + "%";
            }
        };

        const preview = $("best-levels");
        if (preview) {
            const bids = (book.bids || []).slice(0,3), asks = (book.asks || []).slice(0,3);
            const max = Math.max(1e-12,...bids.concat(asks).map(x=>x.quantity));
            const cell = (v,side) => {
                if (!v) return "<span>—</span><span>—</span>";
                const size = '<span>'+displayMoney(v.quantity,5)+'</span>';
                const quote = `<b class="${side}" style="--depth:${Math.round(100*v.quantity/max)}%">${price(v.price,precision)}</b>`;
                return side==="up" ? size+quote : quote+size;
            };
            preview.innerHTML = '<small>Miktar</small><small>Alış</small><small>Satış</small><small>Miktar</small>'+
                [0,1,2].map(i=>cell(bids[i],"up")+cell(asks[i],"down")).join("");
        }
        fill("bid", book.bids || []);
        fill("ask", book.asks || []);

        const mid =
            book.best_bid && book.best_ask
                ? (book.best_bid + book.best_ask) / 2
                : data.ticker.price;

        view.mid.textContent = price(mid, precision);

        view.mid.className =
            data.ticker.change_percent >= 0 ? "up" : "down";

        view.spread.textContent =
            "makas %" + book.spread_percent.toFixed(3);

        const summary = data.trade_summary || { buy_percent: 50 };

        view.pressure.textContent =
            summary.buy_percent.toFixed(0) + "%";

        view.pressure.className =
            summary.buy_percent >= 50 ? "up" : "down";

        const walls = [];

        (book.ask_walls || []).slice(0, 2).forEach((wall) => {
            walls.push(
                "satış duvarı " +
                    price(wall.price, precision) +
                    " (" + compact(wall.value) + "$)"
            );
        });

        (book.bid_walls || []).slice(0, 2).forEach((wall) => {
            walls.push(
                "alış duvarı " +
                    price(wall.price, precision) +
                    " (" + compact(wall.value) + "$)"
            );
        });

        view.walls.textContent = walls.join(" • ");

        renderTape(data);

        const live = $("book-live");

        if (live) {
            const streaming = streamIsLive();

            live.textContent = streaming ? "canlı" : "1 sn";
            live.className = "pill " + (streaming ? "positive" : "neutral");
        }
    }

    /**
     * Akış okuması: görünen defter ile gerçekleşen işlem
     * ayrışıyorsa burada yazar.
     */
    function renderTape(data) {
        const holder = $("tape-reading");

        if (!holder) return;

        // Canlı okuma varsa o kullanılır; yoksa analizle gelen.
        const live =
            state.mode === "local" && window.SBApi
                ? SBApi.tapeSummary()
                : null;

        const reading =
            live && live.available ? live : data.tape || live;

        if (!reading) {
            holder.innerHTML = "";
            return;
        }

        if (!reading.available) {
            holder.innerHTML = `
                <div class="tape-head">
                    <span>Akış okuması</span>
                    <span class="pill neutral">${escapeHtml(
                        reading.label || "bekleniyor"
                    )}</span>
                </div>
                <div class="faint">${escapeHtml(
                    reading.reason || ""
                )}</div>
            `;
            return;
        }

        holder.innerHTML = `
            <div class="tape-head">
                <span>Akış okuması</span>
                <span class="pill ${reading.tone}">
                    ${escapeHtml(reading.label)}
                </span>
            </div>

            <div class="grid-3">
                <div class="stat">
                    <small>Agresif denge</small>
                    <strong class="${
                        reading.cvd_percent >= 0 ? "up" : "down"
                    }">${percent(reading.cvd_percent, 0)}</strong>
                </div>
                <div class="stat">
                    <small>Fiyat tepkisi</small>
                    <strong class="${
                        reading.price_change_percent >= 0 ? "up" : "down"
                    }">${percent(
            reading.price_change_percent,
            2
        )}</strong>
                </div>
                <div class="stat">
                    <small>Pasif alım</small>
                    <strong>${reading.passive_buy_percent.toFixed(
                        0
                    )}%</strong>
                </div>
            </div>

            ${reading.notes
                .map(
                    (note) =>
                        `<div class="tape-note">${escapeHtml(note)}</div>`
                )
                .join("")}
        `;
    }

    function renderOrderBook(data) {
        mountOrderBook(data);
        updateOrderBook(data);
    }

    function renderIndicators(data) {
        const panel = $("indicator-panel");
        const horizon = activeHorizon();

        if (!panel || !horizon || horizon.error) return;

        const indicators = horizon.indicators;
        const precision = data.price_precision;

        const rows = [
            ["RSI", indicators.rsi.toFixed(1)],
            ["Stok. RSI", indicators.stoch_rsi.toFixed(0)],
            ["ADX", indicators.adx.toFixed(1)],
            ["EMA20", price(indicators.ema20, precision)],
            ["EMA50", price(indicators.ema50, precision)],
            ["VWAP", price(indicators.vwap, precision)],
            ["ATR", `${((indicators.atr / data.ticker.price) * 100).toFixed(2)}%`],
            ["Hacim oranı", `${indicators.volume_ratio.toFixed(2)}x`],
            [
                "Agresif alıcı",
                `${(indicators.taker_buy_ratio * 100).toFixed(0)}%`,
            ],
            ["OBV eğilimi", indicators.obv_trend.toFixed(2)],
            [
                "Defter dengesi",
                `${(indicators.orderbook_imbalance * 100).toFixed(0)}%`,
            ],
            ["Sıkışma", indicators.squeeze_ratio.toFixed(2)],
        ];

        panel.innerHTML = `
            <div class="grid-3">
                ${rows
                    .map(
                        ([label, value]) => `
                            <div class="stat">
                                <small>${escapeHtml(label)}</small>
                                <strong>${escapeHtml(value)}</strong>
                            </div>
                        `
                    )
                    .join("")}
            </div>
        `;
    }

    // ----------------------------------------------------------
    // Grafik
    // ----------------------------------------------------------

    function emaSeries(values, period) {
        if (!values.length) return [];

        const multiplier = 2 / (period + 1);
        const result = [values[0]];

        for (let index = 1; index < values.length; index += 1) {
            result.push(
                (values[index] - result[index - 1]) * multiplier +
                    result[index - 1]
            );
        }

        return result;
    }

    /**
     * Grafiği yeni dilimle tazeler.
     *
     * Tam analiz yeniden çalıştırılmaz: vade tahminleri kendi
     * dilimlerini kullanır, grafikteki seçim onları değiştirmez.
     * Tek küçük istek yapılır, dokunuş anında yanıt verir.
     */
    async function loadChartCandles() {
        const symbol = state.focus.symbol;
        const interval = state.focus.interval;

        if (!symbol) return;

        const chart = $("chart");

        if (chart) chart.classList.add("loading");

        try {
            const data = await api(
                `/api/candles/${symbol}?interval=${periods.source(interval)}&limit=${periods.source(interval)===interval?180:362}`
            );

            // Kullanıcı bu sırada başka dilime ya da coine geçmiş
            // olabilir; geç gelen yanıt ekranı geri almasın.
            if (
                state.focus.symbol !== symbol ||
                state.focus.interval !== interval
            ) {
                return;
            }

            if (!data.candles?.length) throw Error("Mum yok");
            if (state.focus.data) {
                periods.merge(state.focus.data,interval,toCandles(data.candles),true);
                renderChartCaption();
                if (state.focus.tab === "teknik") renderDeepPanel();

                drawChart();
            }
        } catch (error) {
            if (symbol === state.focus.symbol && interval === state.focus.interval && state.focus.data) {
                applyInterval(state.focus.data.interval);
                toast("Mumlar alınamadı. Önceki aralığa dönüldü.");
            }
        } finally {
            if (chart) chart.classList.remove("loading");
        }
    }

    /* Yakınlaştırma.

       Üç yol da aynı yere çıkar: düğme, tekerlek ve iki parmak.
       Hiçbiri ağa çıkmaz — elimizdeki mumların yalnızca son
       parçası çizilir, gövde genişliği kendiliğinden kalınlaşır. */
    function setZoom(index) {
        const clamped = Math.max(
            0,
            Math.min(ZOOM_STEPS.length - 1, index)
        );

        if (clamped === state.focus.zoom) return;

        state.focus.zoom = clamped;

        try {
            localStorage.setItem(ZOOM_KEY, String(clamped));
        } catch (error) {
            /* depolama kapalı olabilir */
        }

        const label = $("chart-zoom-label");

        if (label) {
            label.textContent = ZOOM_STEPS[clamped] + " mum";
        }

        drawChart();
    }

    /* Tam ekran.

       Grafik sayfa akışından çıkıp ekranı kaplar; mum kalınlığı ve
       seviyeler arasındaki mesafe böyle görünür olur. Ölçü CSS'ten
       gelir, çizim yalnızca yeniden yapılır — ağdan bir şey
       istenmez, yakınlaştırma kademesi korunur. */
    function setFullscreen(on) {
        const wrap = $("chart-wrap");

        if (!wrap) return;

        wrap.classList.toggle("fullscreen", on);
        document.body.classList.toggle("chart-open", on);

        const button = $("chart-expand");

        if (button) {
            button.textContent = on ? "✕" : "⛶";
            button.setAttribute(
                "aria-label",
                on ? "Grafiği küçült" : "Grafiği büyüt"
            );
        }

        setLandscape(on);
        syncBackState();

        // Yeni ölçü yerleşene kadar bir kare beklenir.
        requestAnimationFrame(drawChart);
    }

    /* Tam ekran yatay olmalı.

       Mum grafiği yataya doğru okunur: aynı ekranda daha çok mum,
       daha geniş gövde. Uygulama dikey kilitli olduğu için ekranı
       çevirmeyi native taraf yapar; tarayıcıda standart yol
       denenir, ikisi de yoksa grafik dikey açılır — bu bir hata
       değil, o ortamda çevirmeye izin yok demektir. */
    function setLandscape(on) {
        const native = window.SignalBotNative;

        if (native && typeof native.setLandscape === "function") {
            try {
                native.setLandscape(on);
                return;
            } catch (error) {
                /* köprü eski sürüm olabilir */
            }
        }

        const orientation = screen && screen.orientation;

        if (!orientation) return;

        try {
            if (on) {
                const locked = orientation.lock("landscape");

                if (locked && locked.catch) locked.catch(() => {});
            } else if (orientation.unlock) {
                orientation.unlock();
            }
        } catch (error) {
            /* tarayıcı izin vermiyorsa dikey kalır */
        }
    }

    /**
     * Geçmiş iz düğmesi.
     *
     * Varsayılan kapalı: açık senaryonun seviyeleri grafiğin
     * asıl işidir. Yalnızca çizimi etkiler — ağdan yeni mum
     * istenmez, analiz yeniden çalışmaz.
     */
    /**
     * Dilim seçicileri.
     *
     * İki şerit var: biri grafiğin üstünde (sayfa akışında),
     * biri grafiğin içinde (yalnızca tam ekranda görünür). Tam
     * ekran sayfayı örttüğü için ikincisi olmadan yatayda dilim
     * değiştirilemiyordu. İkisi tek karar noktasından yönetilir
     * ki seçim ayrışmasın.
     */
    /* Dilim seçiminin tek karar noktası.

       Hem şeritteki dokunuş hem "mumlar alınamadı, önceki
       aralığa dön" aynı yoldan geçer; iki ayrı yazım seçimi
       birinde değiştirip diğerinde bırakırdı. */
    function applyInterval(value) {
        state.focus.interval = value;
        state.focus.cursor = null;

        document
            .querySelectorAll("#interval-chips .chip, #chart-intervals .chip")
            .forEach((chip) =>
                chip.classList.toggle("active", chip.dataset.interval === value)
            );

        try {
            localStorage.setItem("signalbot.interval", value);
        } catch (error) {
            /* depolama kapalı olabilir */
        }

        if (state.focus.symbol) {
            startFocusStream(state.focus.symbol);
        }
    }

    function bindIntervals() {
        const rows = [$("interval-chips"), $("chart-intervals")].filter(
            Boolean
        );

        const paint = (value) => {
            rows.forEach((row) => {
                row.querySelectorAll(".chip").forEach((chip) =>
                    chip.classList.toggle(
                        "active",
                        chip.dataset.interval === value
                    )
                );
            });
        };

        const choose = (value) => {
            if (value === state.focus.interval) return;

            // Seçim anında görünsün: ağ beklenmez.
            applyInterval(value);
            paint(value);

            /* Grafik dilimi vade tahminlerini değiştirmez; tam
               analizi yeniden çalıştırmak boşuna altı istek
               demekti. Yalnızca mumlar indirilir. */
            if (state.focus.data) loadChartCandles(); else loadFocus();
        };

        rows.forEach((row) => {
            pressFeedback(row);

            row.querySelectorAll(".chip").forEach((chip) => {
                chip.addEventListener("click", () =>
                    choose(chip.dataset.interval)
                );
            });
        });
    }

    function bindTrace() {
        const button = $("chart-trace");

        if (!button) return;

        const apply = () => {
            button.classList.toggle("on", state.focus.trace);
            button.setAttribute(
                "aria-pressed",
                state.focus.trace ? "true" : "false"
            );
        };

        apply();

        // Dokunuş anında uygular; dokunmatikte "click" beklenmez.
        const toggle = (event) => {
            event.preventDefault();

            state.focus.trace = !state.focus.trace;

            apply();
            renderLayerCount();
            drawChart();
        };

        button.addEventListener("pointerdown", toggle);
    }

    /* Karşı senaryo düğmesi.

       Grafik varsayılan olarak tek yön çizer. Bu düğme karşı
       yönün hedeflerini ve sınırını soluk olarak ekler; iki
       senaryo ayrı renkte olduğu için tek senaryo gibi
       okunamaz. Motor karşı yön için sınır üretmediyse düğme
       yine çalışır ama sınır çizilmez — uydurulmaz. */
    function bindCounter() {
        const button = $("chart-counter");

        if (!button) return;

        const apply = () => {
            button.classList.toggle("on", state.focus.counter);
            button.setAttribute(
                "aria-pressed",
                state.focus.counter ? "true" : "false"
            );
        };

        apply();

        const toggle = (event) => {
            event.preventDefault();

            state.focus.counter = !state.focus.counter;

            apply();
            renderLayerCount();
            drawChart();
            renderHorizon();
        };

        button.addEventListener("pointerdown", toggle);
    }

    /* "Tüm seviyeler": uzak hedefleri de eksene sığdırır.

       Varsayılan görünüm mumlara öncelik verir; uzak bir hedef
       eksenin dışında kalır. Bu düğme onu geri getirir —
       mumların sıkışması pahasına. */
    /* Menü başlığındaki sayaç.

       Katmanlar kapalı bir menüde durduğu için hangilerinin
       açık olduğu dışarıdan görünmeli; yoksa kullanıcı menüyü
       açmadan grafiğin neden farklı göründüğünü anlamaz. */
    function renderLayerCount() {
        const cell = $("chart-menu-count");

        if (!cell) return;

        const on = [
            state.focus.trace,
            state.focus.counter,
            state.focus.allLevels,
        ].filter(Boolean).length;

        cell.textContent = on ? String(on) : "";
        cell.hidden = !on;
    }

    function bindAllLevels() {
        const button = $("chart-all");

        if (!button) return;

        const apply = () => {
            button.classList.toggle("on", state.focus.allLevels);
            button.setAttribute(
                "aria-pressed",
                state.focus.allLevels ? "true" : "false"
            );
        };

        apply();

        button.addEventListener("pointerdown", (event) => {
            event.preventDefault();

            state.focus.allLevels = !state.focus.allLevels;

            apply();
            renderLayerCount();
            drawChart();
        });
    }

    function bindFullscreen() {
        const button = $("chart-expand");
        const wrap = $("chart-wrap");

        if (!button || !wrap) return;

        pressFeedback(wrap);

        button.addEventListener("click", () =>
            setFullscreen(!wrap.classList.contains("fullscreen"))
        );

        const close = $("chart-close");

        if (close) {
            close.addEventListener("click", () => setFullscreen(false));
        }

        bindWindowOnce();
    }

    /* Belge ve pencere dinleyicileri bir kez bağlanır.

       Bunlar önce her odak çiziminde bağlanıyordu: dört coin açıp
       kapatmak dört keydown ve dört resize dinleyicisi bırakıyordu
       ve hiçbiri kaldırılmıyordu. Uzun bir oturumda ekran her
       çevrildiğinde onlarca çizim tetiklenirdi. Düğme her çizimde
       yeniden bağlanmalı (yeni bir eleman), bunlar bağlanmamalı. */
    let windowBound = false;

    function bindWindowOnce() {
        if (windowBound) return;

        windowBound = true;

        // Ekran çevrilince tuval yeniden ölçülmeli; yerleşim
        // değişimi bir kare sürüyor, hemen çizersek eski
        // genişlikle çizmiş oluruz.
        let redraw = 0;

        const onResize = () => {
            clearTimeout(redraw);
            redraw = setTimeout(drawChart, 120);
        };

        window.addEventListener("resize", onResize);
        window.addEventListener("orientationchange", onResize);

        // Geri tuşu ve Esc de kapatsın: tam ekranda kapatma
        // düğmesinden başka çıkış olmaması sıkışma yaratır.
        document.addEventListener("keydown", (event) => {
            const wrap = $("chart-wrap");

            if (
                event.key === "Escape" &&
                wrap &&
                wrap.classList.contains("fullscreen")
            ) {
                setFullscreen(false);
            }
        });
    }

    /* Mum imlecini süren dokunuş.

       Tuval dikey kaydırmaya açık (touch-action: pan-y): parmağı
       aşağı sürüklemek sayfayı kaydırmalı, yana sürüklemek imleci
       taşımalı. Bu yüzden yön anlaşılana kadar hiçbir şey
       yapılmaz; yatay hareket baskın çıkarsa imleç açılır ve
       kaydırma engellenir. Eşik olmazsa grafiğe her dokunuşta
       sayfa kilitlenirdi. */
    function bindCursor() {
        const canvas = $("chart");
        const readout = $("chart-readout");

        if (!canvas || !readout) return;

        let origin = null;
        let active = false;

        const indexAt = (clientX) => {
            const rect = canvas.getBoundingClientRect();
            const data = state.focus.data;

            if (!rect.width || !data || !data.candles.length) return null;

            const visible = ZOOM_STEPS[state.focus.zoom] || 70;
            const count = Math.min(visible, data.candles.length);

            // drawChart ile aynı ölçüler.
            const left = 8;
            const plotWidth = rect.width - left - 62;

            if (plotWidth <= 0) return null;

            const ratio = (clientX - rect.left - left) / plotWidth;

            return Math.max(
                0,
                Math.min(count - 1, Math.floor(ratio * count))
            );
        };

        const show = (clientX) => {
            const index = indexAt(clientX);

            if (index === null) return;

            state.focus.cursor = index;
            renderReadout(index);
            drawChart();
        };

        const hide = () => {
            if (!active && state.focus.cursor === null) return;

            active = false;
            origin = null;
            state.focus.cursor = null;
            readout.hidden = true;
            drawChart();
        };

        canvas.addEventListener("pointerdown", (event) => {
            if (!event.isPrimary) return;

            origin = { x: event.clientX, y: event.clientY, id: event.pointerId };
        });

        canvas.addEventListener(
            "pointermove",
            (event) => {
                if (!origin || event.pointerId !== origin.id) return;

                if (!active) {
                    const dx = Math.abs(event.clientX - origin.x);
                    const dy = Math.abs(event.clientY - origin.y);

                    // Dikey niyet: sayfa kaysın, imleç açılmasın.
                    if (dy > dx) {
                        origin = null;
                        return;
                    }

                    if (dx < 8) return;

                    active = true;

                    try {
                        canvas.setPointerCapture(event.pointerId);
                    } catch (error) {
                        /* yakalama desteklenmiyorsa sorun değil */
                    }
                }

                if (event.cancelable) event.preventDefault();

                show(event.clientX);
            },
            { passive: false }
        );

        ["pointerup", "pointercancel", "pointerleave"].forEach((name) =>
            canvas.addEventListener(name, hide)
        );

        // Fare için: tuvalden çıkınca da kapansın.
        canvas.addEventListener("mouseleave", hide);
    }

    function renderReadout(index) {
        const readout = $("chart-readout");
        const data = state.focus.data;

        if (!readout || !data) return;

        const visible = ZOOM_STEPS[state.focus.zoom] || 70;
        const candles = data.candles.slice(-visible);
        const candle = candles[index];

        if (!candle) return;

        const digits = data.price_precision;
        const horizon = activeHorizon();

        const parts = [
            `<span>${escapeHtml(
                candleTime(candle.open_time, data.interval)
            )}</span>`,
            `<span>A <b>${price(candle.open, digits)}</b></span>`,
            `<span>Y <b class="up">${price(candle.high, digits)}</b></span>`,
            `<span>D <b class="down">${price(candle.low, digits)}</b></span>`,
            `<span>K <b>${price(candle.close, digits)}</b></span>`,
        ];

        // Hedefe kalan yol: imlecin asıl işi bu soruyu yanıtlamak.
        const target =
            horizon && !horizon.error
                ? (horizon.primary_targets || [])[0]
                : null;

        if (target && candle.close) {
            const gap =
                ((target.price - candle.close) / candle.close) * 100;

            parts.push(
                `<span>hedefe <b>${percent(gap)}</b></span>`
            );
        }

        readout.innerHTML = parts.join("");
        readout.hidden = false;
    }

    function bindZoom() {
        const controls = $("chart-zoom");
        const canvas = $("chart");

        if (!controls || !canvas) return;

        const label = $("chart-zoom-label");

        if (label) {
            label.textContent = ZOOM_STEPS[state.focus.zoom] + " mum";
        }

        pressFeedback(controls);

        /* Dokunuş anında çizsin.

           "click" olayı dokunmatik ekranda parmak kalkana kadar
           beklenir; kaydırılabilir bir alanın içinde tarayıcı bunu
           daha da geciktirir. Yakınlaştırma parmak değdiği anda
           uygulanır, "click" yalnızca fare ve klavye için kalır. */
        controls.querySelectorAll("button").forEach((button) => {
            // Küçük indis = az mum = yakın.
            const step = button.dataset.zoom === "in" ? -1 : 1;

            /* Aynı dokunuş hem pointerdown hem click üretir.

               Bunu süreyle ayıklamak yanlıştı: 400 ms'lik bir
               kilit, art arda dokunan kullanıcının dokunuşlarını
               da yutuyordu — üç hızlı dokunuşun ikisi kayboluyor,
               düğme "geç algılıyor" gibi hissettiriyordu. Artık
               süre değil işaret kullanılıyor: pointerdown işler,
               peşinden gelen click yalnızca bir kez yutulur. */
            let fromPointer = false;

            const apply = (event) => {
                if (event.cancelable) event.preventDefault();

                setZoom(state.focus.zoom + step);
            };

            button.addEventListener("pointerdown", (event) => {
                fromPointer = true;
                apply(event);
            });

            button.addEventListener("click", (event) => {
                if (fromPointer) {
                    fromPointer = false;
                    return;
                }

                // Klavye ve erişilebilirlik yolları buradan gelir.
                apply(event);
            });

            // Parmak düğmeden kayarsa click hiç gelmez; işaret
            // asılı kalmasın diye burada temizlenir.
            ["pointercancel", "pointerleave"].forEach((name) =>
                button.addEventListener(name, () => {
                    fromPointer = false;
                })
            );
        });

        canvas.addEventListener(
            "wheel",
            (event) => {
                event.preventDefault();

                setZoom(
                    state.focus.zoom + (event.deltaY > 0 ? 1 : -1)
                );
            },
            { passive: false }
        );

        // İki parmak: parmak arası mesafenin oranı kademeye
        // çevrilir. Eşik geniş tutulur ki grafik titremesin.
        let pinchStart = 0;
        let pinchZoom = 0;

        const distance = (touches) =>
            Math.hypot(
                touches[0].clientX - touches[1].clientX,
                touches[0].clientY - touches[1].clientY
            );

        canvas.addEventListener(
            "touchstart",
            (event) => {
                if (event.touches.length !== 2) return;

                pinchStart = distance(event.touches);
                pinchZoom = state.focus.zoom;
            },
            { passive: true }
        );

        canvas.addEventListener(
            "touchmove",
            (event) => {
                if (event.touches.length !== 2 || !pinchStart) return;

                event.preventDefault();

                const ratio = distance(event.touches) / pinchStart;

                if (ratio <= 0) return;

                /* Hassasiyet: parmakların yaklaşık dörtte bir
                   açılması bir kademe. Önceki katsayı bir kademe
                   için parmak arasının %41 değişmesini istiyordu;
                   küçük ekranda bu kadar yer yok, hareket
                   karşılıksız kalıyordu. */
                const shift = Math.round(
                    -Math.log2(ratio) / Math.log2(1.25)
                );

                setZoom(pinchZoom + shift);
            },
            { passive: false }
        );

        canvas.addEventListener(
            "touchend",
            (event) => {
                if (event.touches.length < 2) pinchStart = 0;
            },
            { passive: true }
        );
    }

    /* Çizim isteği kareye sıkıştırılır.

       Mum akışı her işlemde bir güncelleme yolluyor; her biri
       tuvali baştan çizdiriyordu. Saniyede birkaç kez tam çizim,
       telefonda gözle görülür bir takılma demek. Aynı kare içinde
       kaç istek gelirse gelsin tek çizim yapılır. */
    /* Karşı senaryonun geçersizlemesi.

       Motor bunu hesaplıyor ve `counter_invalidation` olarak
       veriyor. Eski bir analiz gövdesinde alan yoksa **fiyat
       uydurulmaz**: null döner ve ekran "karşı senaryo için
       sınır üretilmedi" der. Bir sınırı tahmin etmek, olmayan
       bir senaryoyu varmış gibi göstermek olurdu. */
    function counterInvalidation(horizon) {
        if (!horizon || horizon.error) return null;

        const stop = horizon.counter_invalidation;

        return stop && stop.price > 0 ? stop : null;
    }

    /* Mumların eksende kaplaması gereken en az pay.

       0,5 = mumlar dikey alanın en az yarısını alır. Bunun
       altına inince mum gövdeleri okunmaz hâle geliyor. */
    const CANDLE_MIN_SHARE = 0.5;

    let chartFrame = 0;

    function drawChart() {
        if (chartFrame) return;

        chartFrame = requestAnimationFrame(() => {
            chartFrame = 0;
            paintChart();
        });
    }

    function paintChart() {
        const canvas = $("chart");
        const data = state.focus.data;

        if (!canvas || !data || !data.candles.length) return;

        const horizon = traderMode && !state.focus.allLevels ? null : activeHorizon();
        const rect = canvas.getBoundingClientRect();

        if (!rect.width) return;

        const ratio = window.devicePixelRatio || 1;

        canvas.width = Math.floor(rect.width * ratio);
        canvas.height = Math.floor(rect.height * ratio);

        const context = canvas.getContext("2d");
        context.setTransform(ratio, 0, 0, ratio, 0, 0);
        context.clearRect(0, 0, rect.width, rect.height);

        const visible = ZOOM_STEPS[state.focus.zoom] || 70;
        const candles = data.candles.slice(-visible);
        // Üstteki 15 piksel mum saatleri şeridi.
        const padding = { top: 29, right: 62, bottom: 10, left: 8 };

        /* Hacim şeridi.

           Hacmi her mumla birlikte zaten indiriyorduk ama hiçbir
           yerde göstermiyorduk. Oysa hacimsiz bir yükseliş ile
           hacimli bir yükseliş aynı şey değildir; ilki çoğu zaman
           geri verilir. Şerit mum alanının beşte biri kadar yer
           kaplar, aralarında ince bir boşluk bırakılır. */
        const volumeRatio = 0.18;
        const volumeGap = 6;

        const prices = [];

        candles.forEach((candle) => {
            prices.push(candle.high, candle.low);
        });

        // Hedef bölgeleri ölçeği aşırı bozmuyorsa grafiğe dahil et.
        const overlays = [];

        if (horizon && !horizon.error) {
            const span =
                Math.max(...prices) - Math.min(...prices) || data.ticker.price;

            const limitHigh = Math.max(...prices) + span * 0.55;
            const limitLow = Math.min(...prices) - span * 0.55;

            const collect = (targets, color, lineColor, counter) => {
                (targets || []).slice(0, 2).forEach((target) => {
                    if (
                        target.zone_high <= limitHigh &&
                        target.zone_low >= limitLow
                    ) {
                        overlays.push({
                            low: target.zone_low,
                            high: target.zone_high,
                            price: target.price,
                            color,
                            line: lineColor,
                            label: target.label,
                            counter: !!counter,
                        });

                        prices.push(target.zone_low, target.zone_high);
                    }
                });
            };

            /* Grafik **tek senaryo** çizer.

               Eskiden yukarı ve aşağı hedeflerin ikisi birden
               toplanıyor, sonra yalnızca tuvale sığanlar
               çiziliyordu. Yukarı senaryoda uzaktaki yukarı hedef
               eleniyor, yakındaki aşağı hedef kalıyordu: ekranda
               yukarı senaryonun girişi ve geçersizlemesi ile
               aşağı senaryonun hedefi yan yana duruyor ve tek
               senaryo gibi okunuyordu. Artık seçili vadenin kendi
               yönü çizilir; karşı yön ayrı denetimle açılır ve
               açıldığında soluk çizilir. */
            const up = horizon.primary_direction === "up";

            const primaryTargets = up
                ? horizon.up_targets
                : horizon.down_targets;

            collect(
                primaryTargets,
                up
                    ? themeColors.get("--green-soft", "rgba(14,203,129,.14)")
                    : themeColors.get("--red-soft", "rgba(246,70,93,.12)"),
                up
                    ? themeColors.get("--green", "#0ecb81")
                    : themeColors.get("--red", "#f6465d")
            );

            if (state.focus.counter) {
                const counterTargets =
                    horizon.counter_targets ||
                    (up ? horizon.down_targets : horizon.up_targets);

                collect(
                    counterTargets,
                    themeColors.get("--chart-counter", "rgba(112,122,138,.10)"),
                    themeColors.get("--muted", "#707a8a"),
                    true
                );
            }

            if (
                horizon.invalidation.price <= limitHigh &&
                horizon.invalidation.price >= limitLow
            ) {
                prices.push(horizon.invalidation.price);
            }

            const counterStop = counterInvalidation(horizon);

            if (
                state.focus.counter &&
                counterStop &&
                counterStop.price <= limitHigh &&
                counterStop.price >= limitLow
            ) {
                prices.push(counterStop.price);
            }

            const entry = horizon.entry_zone;

            if (
                entry &&
                entry.high > entry.low &&
                entry.high <= limitHigh &&
                entry.low >= limitLow
            ) {
                prices.push(entry.low, entry.high);
            }
        }

        let maximum = Math.max(...prices);
        let minimum = Math.min(...prices);

        /* Mumlar eksenin yarısından azını kaplayamaz.

           Uzak bir hedef ekseni kendine göre geriyordu: ONE
           gibi günde iki katına çıkan bir coinde hedef bölgesi
           mumların üç katı uzaktaydı ve mumlar tuvalin altında
           birkaç piksellik bir şeride sıkışıyordu. Grafiğin
           asıl işi fiyat hareketini göstermek; uzak hedef
           eksenin dışında kalır, seviye şeridinde yazılı durur
           ve "tüm seviyeler" düğmesiyle istenirse gösterilir. */
        const candleHigh = Math.max(...candles.map((c) => c.high));
        const candleLow = Math.min(...candles.map((c) => c.low));
        const candleSpan = candleHigh - candleLow || candleHigh * 0.01 || 1;

        if (!state.focus.allLevels) {
            const allowed = candleSpan / CANDLE_MIN_SHARE;
            const centre = (candleHigh + candleLow) / 2;

            maximum = Math.min(maximum, centre + allowed / 2);
            minimum = Math.max(minimum, centre - allowed / 2);

            // Mumlar her hâlükârda tam görünür kalmalı.
            maximum = Math.max(maximum, candleHigh);
            minimum = Math.min(minimum, candleLow);
        }

        const range = maximum - minimum || maximum * 0.01 || 1;

        maximum += range * 0.05;
        minimum -= range * 0.05;

        const totalHeight = rect.height - padding.top - padding.bottom;
        const volumeHeight = Math.max(
            14,
            Math.round(totalHeight * volumeRatio)
        );

        const plotHeight = totalHeight - volumeHeight - volumeGap;
        const volumeTop = padding.top + plotHeight + volumeGap;
        const plotWidth = rect.width - padding.left - padding.right;
        const scale = maximum - minimum;

        const toY = (value) =>
            padding.top + ((maximum - value) / scale) * plotHeight;

        const step = plotWidth / candles.length;
        const bodyWidth = Math.max(1.5, step * 0.76);

        /* Seviyeler ileriye bakar, geriye değil.

           Bantlar ve çizgiler tuvalin tamamına çizilince mumların
           üstünü örtüyor, EMA'larla karışıyordu. Artık yalnızca
           sağ bölümde — fiyatın gideceği yerde — dolu çiziliyor;
           sol bölümde aynı fiyata ince noktalı bir iz kalıyor ki
           geçmiş mumların seviyeye göre nerede durduğu görülsün. */
        const projectionX = padding.left + plotWidth * 0.56;
        const projectionWidth = padding.left + plotWidth - projectionX;

        const trail = (value, color) => {
            const y = toY(value);

            context.save();
            context.strokeStyle = color;
            context.globalAlpha = 0.35;
            context.lineWidth = 1;
            context.setLineDash([1, 4]);

            context.beginPath();
            context.moveTo(padding.left, y);
            context.lineTo(projectionX, y);
            context.stroke();
            context.restore();
        };

        context.lineWidth = 1;
        context.font = "10px -apple-system, sans-serif";
        context.textBaseline = "middle";

        /* Mum saatleri — üst şerit.

           Hangi mumun hangi saate denk geldiği görünmeden grafik
           yalnızca bir şekil; "bu hareket ne zaman oldu" sorusu
           yanıtsız kalıyordu. Şerit üstte duruyor ki mumların
           altındaki alan boş kalmasın ve tam ekranda da ilk
           bakılan yerde olsun.

           Etiket sayısı genişliğe göre ölçülür: dar ekranda üç,
           yatay tam ekranda daha çok. Aralarında en az bir etiket
           genişliği bırakılır, yoksa saatler birbirine girer. */
        /* Etiket sayısı genişliğe göre ölçülür.

           Sabit sekiz etiketle yatay tam ekran dikey ekranla
           aynı sayıda saat gösteriyordu: ekran iki kat genişken
           etiketler arası boşluk iki katına çıkıyor ve saatler
           "gitmiş" gibi duruyordu. Ölçü etiketin kendi genişliği
           olmalı — yanına en az bir etiket boşluğu bırakılır ki
           saatler birbirine girmesin. Üst sınır mum sayısıdır:
           her muma bir etiket yeter. */
        const timeSlots = Math.max(
            2,
            Math.min(
                Math.floor(plotWidth / TIME_LABEL_WIDTH),
                candles.length
            )
        );

        const timeStep = Math.max(
            1,
            Math.round(candles.length / timeSlots)
        );

        context.fillStyle = themeColors.get(
            "--chart-axis",
            "rgba(112,122,138,.95)"
        );
        context.textAlign = "center";

        for (
            let index = timeStep;
            index < candles.length;
            index += timeStep
        ) {
            const x = padding.left + step * index + step / 2;

            if (x > padding.left + plotWidth - 18) break;

            context.fillText(
                candleTime(candles[index].open_time, data.interval),
                x,
                10
            );

            // İnce dikey iz: etiketin hangi muma ait olduğu
            // belli olsun.
            context.strokeStyle = themeColors.get(
                "--chart-grid",
                "rgba(0,0,0,.07)"
            );

            context.beginPath();
            context.moveTo(x, padding.top - 4);
            context.lineTo(x, volumeTop + volumeHeight);
            context.stroke();
        }

        context.textAlign = "left";

        // yatay ızgara
        context.strokeStyle = themeColors.get(
            "--chart-grid",
            "rgba(0,0,0,.07)"
        );

        for (let index = 0; index <= 4; index += 1) {
            const value = maximum - (scale / 4) * index;
            const y = toY(value);

            context.beginPath();
            context.moveTo(padding.left, y);
            context.lineTo(padding.left + plotWidth, y);
            context.stroke();

            context.fillStyle = themeColors.get(
                "--chart-axis",
                "rgba(112,122,138,.95)"
            );
            context.fillText(
                price(value, data.price_precision),
                padding.left + plotWidth + 6,
                y
            );
        }

        /* Sağ eksen etiketleri.

           Etiketler önce toplanır, sonra çizilir: seviyeler
           birbirine yakınsa etiketler üst üste biner ve hiçbiri
           okunmaz. Önem sırası korunur — sığmayan atlanır,
           çizgisi yine de görünür. */
        const tags = [];

        const axisTag = (value, text, background, ink) => {
            tags.push({ value, text, background, ink });
        };

        /* Sol üst künye.

           Seviye adları eskiden bandın içine yazılıyordu; bantlar
           birbirine yakınsa yazılar mumların üstüne biniyordu.
           Artık hepsi tek bir kutuda toplanır: "nereden girilir",
           "nereye kadar gider", "nerede senaryo bozulur" tek
           bakışta okunur. Sıra önemlidir — rank küçükten büyüğe. */
        const legendRows = [];

        const legend = (rank, color, name, text) => {
            legendRows.push({ rank, color, name, text });
        };

        const span = (low, high) =>
            `${price(low, data.price_precision)} – ` +
            `${price(high, data.price_precision)}`;

        const drawTags = () => {
            const height = 16;
            const gap = 2;
            const placed = [];

            tags.forEach((tag) => {
                let y = toY(tag.value);

                const collides = placed.some(
                    (other) => Math.abs(other - y) < height + gap
                );

                if (collides) return;

                y = Math.max(
                    padding.top + height / 2,
                    Math.min(y, padding.top + plotHeight - height / 2)
                );

                placed.push(y);

                context.fillStyle = tag.background;
                context.fillRect(
                    padding.left + plotWidth + 2,
                    y - height / 2,
                    padding.right - 4,
                    height
                );

                context.fillStyle = tag.ink;
                context.textAlign = "left";
                context.fillText(
                    tag.text,
                    padding.left + plotWidth + 6,
                    y
                );
            });
        };

        /* Yatay çizgi. Hedefler düz, geçersizleme kesikli. */
        const level = (value, color, dashed, withTrail) => {
            const y = toY(value);

            /* İz yalnızca giriş ve geçersizleme için çizilir.
               Hedefler için de çizilince sol bölüm noktalı çizgi
               yığınına dönüşüyor, kazanılan sadelik geri gidiyordu:
               hedefin geçmişte nerede durduğu zaten mumlardan
               okunmaz, önemli olan senaryonun sınırıdır. */
            if (withTrail) trail(value, color);

            context.save();
            context.strokeStyle = color;
            context.lineWidth = dashed ? 1.2 : 1.6;

            if (dashed) context.setLineDash([5, 4]);

            context.beginPath();
            context.moveTo(projectionX, y);
            context.lineTo(padding.left + plotWidth, y);
            context.stroke();
            context.restore();
        };

        // Geçersizleme önce: sığmayan etiket varsa hedef değil
        // bu kalmalı — senaryonun bozulduğu yer.
        if (
            horizon &&
            !horizon.error &&
            horizon.invalidation.price <= maximum &&
            horizon.invalidation.price >= minimum
        ) {
            const amber = themeColors.get("--amber", "#f0b90b");

            level(horizon.invalidation.price, amber, true, true);

            axisTag(
                horizon.invalidation.price,
                "GEÇERSİZ",
                amber,
                themeColors.get("--brand-ink", "#1e2329")
            );

            legend(
                90,
                amber,
                "GEÇERSİZ",
                price(horizon.invalidation.price, data.price_precision)
            );
        }

        /* Karşı senaryonun sınırı. Açıkken soluk gri: asıl
           senaryonun kehribar sınırıyla karışmamalı. */
        const counterStop = state.focus.counter
            ? counterInvalidation(horizon)
            : null;

        if (
            counterStop &&
            counterStop.price <= maximum &&
            counterStop.price >= minimum
        ) {
            const grey = themeColors.get("--muted", "#707a8a");

            level(counterStop.price, grey, true, true);

            axisTag(
                counterStop.price,
                "KARŞI SINIR",
                grey,
                themeColors.get("--bg", "#ffffff")
            );

            legend(
                91,
                grey,
                "KARŞI SINIR",
                price(counterStop.price, data.price_precision)
            );
        }

        // Giriş bölgesi: "nereden girilir". Hedef bandından
        // ayırt edilsin diye kesikli çerçeveli, dolgusuz çizilir —
        // hedef bölgeleri dolgulu, bu boş.
        const entry = horizon && !horizon.error ? horizon.entry_zone : null;

        if (
            entry &&
            entry.high > entry.low &&
            entry.low <= maximum &&
            entry.high >= minimum
        ) {
            const top = toY(Math.min(entry.high, maximum));
            const bottom = toY(Math.max(entry.low, minimum));

            const blue = themeColors.get("--blue", "#1e6fe0");

            trail(entry.low, blue);
            trail(entry.high, blue);

            context.save();
            context.fillStyle = themeColors.get(
                "--blue-soft",
                "rgba(30,111,224,.1)"
            );
            context.fillRect(
                projectionX,
                top,
                projectionWidth,
                Math.max(2, bottom - top)
            );

            context.strokeStyle = blue;
            context.lineWidth = 1;
            context.setLineDash([4, 3]);
            context.strokeRect(
                projectionX + 0.5,
                top + 0.5,
                projectionWidth - 1,
                Math.max(2, bottom - top) - 1
            );
            context.restore();

            legend(0, blue, "GİRİŞ", span(entry.low, entry.high));

            axisTag(
                (entry.low + entry.high) / 2,
                "GİRİŞ",
                blue,
                themeColors.get("--bg", "#ffffff")
            );
        }

        // Hedef bölgeleri: soluk bant + hedefin tam üstünde çizgi.
        // Bant "nereye kadar", çizgi "tam olarak nereye" der.
        overlays.forEach((overlay) => {
            const top = toY(overlay.high);
            const bottom = toY(overlay.low);

            context.fillStyle = overlay.color;
            context.fillRect(
                projectionX,
                top,
                projectionWidth,
                Math.max(2, bottom - top)
            );

            if (overlay.price <= maximum && overlay.price >= minimum) {
                level(overlay.price, overlay.line, false, false);

                axisTag(
                    overlay.price,
                    price(overlay.price, data.price_precision),
                    overlay.line,
                    themeColors.get("--bg", "#ffffff")
                );
            }

            legend(
                10 + overlays.indexOf(overlay),
                overlay.line,
                overlay.label,
                span(overlay.low, overlay.high)
            );
        });

        drawTags();

        /* Hacim ölçeği.

           Tepe hacme göre ölçeklenir; ortalamanın belirgin
           üstündeki çubuklar koyu çizilir. Ayırt edici olan
           mutlak büyüklük değil, o serideki olağandışılıktır. */
        const volumes = candles.map((candle) => candle.volume || 0);
        const peakVolume = Math.max(...volumes, 0);

        const averageVolume =
            volumes.reduce((sum, value) => sum + value, 0) /
            (volumes.length || 1);

        // mumlar ve hacim
        candles.forEach((candle, index) => {
            const x = padding.left + step * index + step / 2;
            const rising = candle.close >= candle.open;

            const candleColor = rising
                ? themeColors.get("--green", "#0ecb81")
                : themeColors.get("--red", "#f6465d");

            context.strokeStyle = candleColor;
            context.fillStyle = candleColor;
            context.lineWidth = 1;

            context.beginPath();
            context.moveTo(x, toY(candle.high));
            context.lineTo(x, toY(candle.low));
            context.stroke();

            const top = toY(Math.max(candle.open, candle.close));
            const bottom = toY(Math.min(candle.open, candle.close));

            context.fillRect(
                x - bodyWidth / 2,
                top,
                bodyWidth,
                Math.max(1, bottom - top)
            );

            if (peakVolume > 0) {
                const barHeight = Math.max(
                    1,
                    ((candle.volume || 0) / peakVolume) * volumeHeight
                );

                context.globalAlpha =
                    (candle.volume || 0) > averageVolume * 1.45
                        ? 0.9
                        : 0.32;

                context.fillRect(
                    x - bodyWidth / 2,
                    volumeTop + volumeHeight - barHeight,
                    bodyWidth,
                    barHeight
                );

                context.globalAlpha = 1;
            }
        });

        /* Kapanmış tahminlerin izi.

           Defter kuralı diyor ki kayıt tek başına doğrulanabilir
           olmalı: kullanıcı borsanın grafiğinde hangi aralığa
           bakacağını bilmeli. Bunu yapmak için sayıları elle
           okuyup başka bir grafikte aramak gerekiyordu — oysa
           grafik zaten önümüzde.

           Katman varsayılan kapalıdır: açık senaryonun
           seviyeleri grafiğin asıl işidir, geçmiş iz onları
           bastırmamalı. */
        if (state.focus.trace) {
            drawTrace({
                context: context,
                candles: candles,
                toY: toY,
                step: step,
                left: padding.left,
                width: plotWidth,
                top: padding.top,
                height: plotHeight,
                projection: projectionX,
            });
        }

        // Hacim şeridinin taban çizgisi.
        context.strokeStyle = themeColors.get(
            "--chart-grid",
            "rgba(0,0,0,.07)"
        );
        context.beginPath();
        context.moveTo(padding.left, volumeTop + volumeHeight + 0.5);
        context.lineTo(
            padding.left + plotWidth,
            volumeTop + volumeHeight + 0.5
        );
        context.stroke();

        context.fillStyle = themeColors.get(
            "--chart-axis",
            "rgba(112,122,138,.95)"
        );
        context.textAlign = "left";
        context.fillText("HACİM", padding.left + 2, volumeTop + 6);

        // EMA çizgileri
        const closes = data.candles.map((candle) => candle.close);

        [
            [20, themeColors.get("--chart-ema-fast", "#1e6fe0")],
            [50, themeColors.get("--chart-ema-slow", "#f0b90b")],
        ].forEach(([period, color]) => {
            const series = emaSeries(closes, period).slice(-candles.length);

            context.strokeStyle = color;
            context.lineWidth = 1.1;
            context.beginPath();

            series.forEach((value, index) => {
                const x = padding.left + step * index + step / 2;
                const y = toY(value);

                if (index === 0) {
                    context.moveTo(x, y);
                } else {
                    context.lineTo(x, y);
                }
            });

            context.stroke();
        });

        // güncel fiyat
        const current = data.ticker.price;

        if (current <= maximum && current >= minimum) {
            const y = toY(current);

            context.strokeStyle = themeColors.get(
                "--chart-cursor",
                "rgba(30,35,41,.35)"
            );
            context.setLineDash([2, 3]);
            context.beginPath();
            context.moveTo(padding.left, y);
            context.lineTo(padding.left + plotWidth, y);
            context.stroke();
            context.setLineDash([]);

            context.fillStyle = themeColors.get(
                "--chart-tag-bg",
                "#1e2329"
            );

            context.fillRect(padding.left + plotWidth + 2, y - 8, 58, 16);

            context.fillStyle = themeColors.get(
                "--chart-tag-ink",
                "#ffffff"
            );
            context.fillText(
                price(current, data.price_precision),
                padding.left + plotWidth + 6,
                y
            );
        }

        /* Mum imleci.

           Grafikte tek bir mumun değerini okumanın yolu yoktu.
           Parmak sürüklenince o mumun saati ve dört fiyatı üstteki
           şeritte belirir; burada yalnızca nişan çizilir.

           İmleç açıkken künye çizilmez: ikisi aynı köşede
           birbirinin üstüne biner ve hiçbiri okunmaz. Parmak
           kalkınca künye geri gelir. */
        const cursor =
            state.focus.cursor === null
                ? null
                : Math.max(
                      0,
                      Math.min(candles.length - 1, state.focus.cursor)
                  );

        if (cursor !== null) {
            const candle = candles[cursor];
            const cx = padding.left + step * cursor + step / 2;
            const cy = toY(candle.close);

            const ink = themeColors.get(
                "--chart-cursor",
                "rgba(30,35,41,.55)"
            );

            context.save();
            context.strokeStyle = ink;
            context.lineWidth = 1;
            context.setLineDash([3, 3]);

            context.beginPath();
            context.moveTo(cx, padding.top);
            context.lineTo(cx, volumeTop + volumeHeight);
            context.stroke();

            context.beginPath();
            context.moveTo(padding.left, cy);
            context.lineTo(padding.left + plotWidth, cy);
            context.stroke();
            context.restore();

            context.beginPath();
            context.arc(cx, cy, 3, 0, Math.PI * 2);
            context.fillStyle = themeColors.get("--chart-bg", "#fafafa");
            context.fill();
            context.strokeStyle = themeColors.get(
                "--chart-tag-bg",
                "#1e2329"
            );
            context.lineWidth = 1.4;
            context.stroke();

            // Sağ eksende imlecin kapanış fiyatı.
            context.fillStyle = themeColors.get(
                "--chart-tag-bg",
                "#1e2329"
            );
            context.fillRect(
                padding.left + plotWidth + 2,
                cy - 8,
                padding.right - 4,
                16
            );

            context.fillStyle = themeColors.get(
                "--chart-tag-ink",
                "#ffffff"
            );
            context.textAlign = "left";
            context.fillText(
                price(candle.close, data.price_precision),
                padding.left + plotWidth + 6,
                cy
            );
        }

        /* Seviye künyesi **tuvalin dışına** taşındı.

           Künye sol üstte yarı saydam bir kutuydu ve telefonda
           mumların en az dörtte birini örtüyordu: grafiğin asıl
           işi olan fiyat hareketi, fiyatı anlatan yazının
           altında kalıyordu. Aynı bilgi artık grafiğin altında,
           kaydırılabilir tek satırlık kompakt bir özet olarak
           duruyor — elenme kuralına da gerek kalmadı, hepsi
           gösteriliyor. */
        renderChartLevels(legendRows, data);
    }

    /* Grafik altındaki kompakt seviye özeti.

       Tuvale değil DOM'a çizilir: metin seçilebilir, tema
       renkleri doğrudan gelir ve mumların üstünü örtmez. */
    /* Grafik künyesi: hangi mum aralığı, hangi analiz vadesi.

       İkisi ayrı şeydir ve künye ikisini birlikte yazar:
       kullanıcı grafikteki 15 dakikalık mumun kısa vade
       tahminiyle aynı şey olmadığını burada görür. */
    function renderChartCaption() {
        const cell = $("chart-cap");
        const data = state.focus.data;

        if (!cell || !data) return;

        const horizon = activeHorizon();

        const vade = spanName[state.focus.horizon] || horizon?.title || "—";
        const label = traderMode
            ? (spanName[tradeBook] ? "Sanal · " : "") + tradeLabels[tradeBook]
            : "Tahmin · " + vade;
        cell.textContent = `${periods.intervals[data.interval]} mum  ·  ${label}`;

        cell.title = state.focus.caption || "";
    }

    function renderChartLevels(rows, data) {
        const holder = $("chart-levels");

        if (!holder) return;

        if (!rows || !rows.length) {
            holder.innerHTML = "";
            holder.hidden = true;
            return;
        }

        holder.hidden = false;

        holder.innerHTML = rows
            .slice()
            .sort((left, right) => left.rank - right.rank)
            .map(
                (row) => `
                    <span class="lvl">
                        <i style="background:${row.color}"></i>
                        <b>${escapeHtml(row.name)}</b>
                        <em>${escapeHtml(row.text)}</em>
                    </span>
                `
            )
            .join("");
    }

    // ----------------------------------------------------------
    // Uyarılar
    // ----------------------------------------------------------

    /* Uygulama kapalıyken gönderilen bildirimler listeye katılır.

       Arka plan taraması telefona bildirim gönderiyor ama arayüzün
       uyarı listesi bellekte tutuluyordu: bildirim geliyor,
       uygulamada izi olmuyordu. Native taraf artık gönderdiklerini
       yazıyor; burada okunup listeye katılıyor ve kaydı
       temizleniyor.

       Bunlar zaten bildirildi: yeniden bildirilmezler, yalnızca
       görünür olurlar. */
    function mergeNativeAlerts() {
        const native = window.SignalBotNative;

        if (!native || typeof native.getNativeAlerts !== "function") {
            return 0;
        }

        let stored = [];

        try {
            stored = JSON.parse(native.getNativeAlerts() || "[]");
        } catch (error) {
            return 0;
        }

        if (!Array.isArray(stored) || !stored.length) return 0;

        const görülen = new Set(state.alerts.map((alert) => alert.id));

        const yeni = stored
            .filter((alert) => alert && !görülen.has(alert.id))
            .map((alert) => ({
                id: alert.id,
                type: alert.type,
                symbol: alert.symbol,
                base_asset: alert.base_asset || "",
                title: alert.title,
                message: alert.message,
                created_at: alert.created_at,
                tone:
                    alert.type === "invalidation" || alert.type === "dump"
                        ? "danger"
                        : alert.type === "target" || alert.type === "pump"
                        ? "positive"
                        : "neutral",
                watched: true,
                source: "native",
            }));

        if (!yeni.length) return 0;

        yeni.forEach(item=>unread.add(item.id));
        state.alerts = [...yeni, ...state.alerts]
            .sort((a, b) => (b.created_at || 0) - (a.created_at || 0))
            .slice(0, 60);

        try {
            native.clearNativeAlerts();
        } catch (error) {
            /* temizlenemezse bir sonraki turda tekrar eklenmez:
               kimlik karşılaştırması yapılıyor */
        }

        return yeni.length;
    }

    async function pollAlerts() {
        try {
            /* Açılıştaki ilk çekim geçmişi de ister.

               Motor uyarıları saklıyor ama arayüz listesi bellekte:
               yalnızca "işaretten sonrası" istenseydi liste boş
               açılır, saklamanın anlamı kalmazdı. Bildirim kararı
               listeden ayrıdır — onu işaret verir. */
            const since = state.alertsLoaded ? state.lastAlertId : 0;

            const data = await api(`/api/alerts?since=${since}`);

            const seen = state.lastAlertId;

            if (data.alerts.length) {
                state.alerts = [...data.alerts, ...state.alerts].slice(0, 60);

                const taze = data.alerts.filter(
                    (alert) => alert.id > seen
                );

                if (state.view !== "alerts") {
                    state.unseenAlerts += taze.length;
                    taze.forEach(item=>unread.add(item.id));
                }

                taze
                    .filter((alert) => alert.watched)
                    .slice(0, 2)
                    .forEach(notify);

                renderAlerts();

                if (taze.length) vibrate([10, 40, 10]);
            }

            state.alertsLoaded = true;
            state.lastAlertId = Math.max(seen, data.latest_id);
            writeSeenAlertId(state.lastAlertId);

            // Uygulama kapalıyken gönderilenler de listede olmalı.
            if (mergeNativeAlerts()) renderAlerts();

            $("alerts-status").textContent = data.last_run
                ? `Son tarama ${timeAgo(data.last_run)} • ` +
                  `izlenen ${data.watchlist.length} coin`
                : "Tarayıcı ilk taramayı yapıyor…";

            updateAlertBadge();
        } catch (error) {
            /* uyarı çekimi başarısızsa sessiz geç */
        }
    }

    function updateAlertBadge() {
        const holder = $("alerts-badge-holder");

        holder.innerHTML =
            state.unseenAlerts > 0
                ? `Uyarılar<span class="badge">${state.unseenAlerts}</span>`
                : "Uyarılar";
    }

    /**
     * Vade ayrımı denetimi.
     *
     * Üç vadenin hedef mesafesi tek ölçekte yan yana durur.
     * Uzun vade kısa vadeden belirgin ölçüde uzağa bakmıyorsa
     * üç tahmin aynı şeyi söylüyor demektir; bu, karnede sahte
     * bir isabet olarak görünür. Ölçüm koddaydı, artık ekranda:
     * bozulma gözle anlaşılsın. Veri zaten elde, ağ isteği yok.
     */
    const SPREAD_MIN_RATIO = 1.25;

    function horizonReach(horizon) {
        if (!horizon) return null;

        const targets = horizon.primary_targets || [];

        if (!targets.length) return null;

        const distance = Math.abs(Number(targets[0].distance_percent) || 0);

        if (!distance) return null;

        return {
            title: horizon.title || "",
            duration: horizon.duration_text || "",
            distance: distance,
            expected:
                horizon.expected_range &&
                Number(horizon.expected_range.move_percent)
                    ? Number(horizon.expected_range.move_percent)
                    : 0,
        };
    }

    function renderHorizonSpread(forecast) {
        if (!forecast || !forecast.horizons) return "";

        const reaches = ["short", "medium", "long"]
            .map((key) => horizonReach(forecast.horizons[key]))
            .filter(Boolean);

        if (reaches.length < 2) return "";

        const widest = reaches.reduce(
            (top, item) => Math.max(top, item.distance),
            0
        );

        if (widest <= 0) return "";

        const tight = [];

        for (let index = 1; index < reaches.length; index += 1) {
            const previous = reaches[index - 1];
            const current = reaches[index];

            if (current.distance < previous.distance * SPREAD_MIN_RATIO) {
                tight.push(`${previous.title} – ${current.title}`);
            }
        }

        const verdict = tight.length
            ? `<div class="spread-warn">Yapışık: ${escapeHtml(
                  tight.join(", ")
              )}. Uzun vade kısa vadeden belirgin ölçüde uzağa
              bakmıyor; üç tahmin aynı şeyi söylüyor olabilir.</div>`
            : `<div class="spread-ok">Üç vade ayrışıyor: her biri
              kendi süresine göre daha uzağa bakıyor.</div>`;

        return `
            <div class="card spread-card">
                <div class="card-title">
                    <span>Vade ayrımı</span>
                    <span class="faint">hedef mesafesi</span>
                </div>
                ${reaches
                    .map(
                        (item) => `
                    <div class="spread-row">
                        <span class="spread-name">
                            ${escapeHtml(item.title)}
                            <small class="faint">${escapeHtml(
                                item.duration
                            )}</small>
                        </span>
                        <span class="spread-track">
                            <span class="spread-bar"
                                  style="width:${(
                                      (item.distance / widest) *
                                      100
                                  ).toFixed(1)}%"></span>
                            ${
                                item.expected
                                    ? `<span class="spread-tick"
                                             style="left:${Math.min(
                                                 100,
                                                 (item.expected / widest) * 100
                                             ).toFixed(
                                                 1
                                             )}%" title="beklenen tipik hareket"></span>`
                                    : ""
                            }
                        </span>
                        <span class="spread-value">
                            ${item.distance.toFixed(2)}%
                        </span>
                    </div>
                `
                    )
                    .join("")}
                ${verdict}
            </div>
        `;
    }

    // Kova sapmasının sınıf adı; CSS ASCII kalsın.
    /**
     * Kapanmış tahminlerin grafikteki izi.
     *
     * Giriş bölgesi kesikli mavi çerçeve, çıkış noktası sonucun
     * renginde. Bot "bu tahmin tuttu" dediğinde kullanıcı
     * gözüyle doğrular; tutmadığında nerede yanıldığını görür.
     *
     * Yalnızca çizimdir: analiz yapmaz, ağa çıkmaz, defterdeki
     * kaydı değiştirmez.
     */
    function drawTrace(view) {
        const record =
            SBApi && SBApi.journalStats ? SBApi.journalStats() : null;

        if (!record || !record.recent || !view.candles.length) return;

        const symbol = state.focus.symbol;

        const first = view.candles[0].open_time;
        const last =
            view.candles[view.candles.length - 1].open_time;

        const span = last - first;

        if (span <= 0) return;

        const inside = (at) => at >= first && at <= last;

        const closed = record.recent.filter(
            (entry) =>
                entry.symbol === symbol &&
                entry.status !== "open" &&
                entry.resolved_at &&
                inside(entry.created_at)
        );

        if (!closed.length) return;

        /* Çizim birimi kayıt değil **tahmindir**.

           Bir coini analiz etmek üç kayıt üretir; üçünü ayrı
           çizmek aynı anda üç kutu, üç çizgi ve üç nokta demek —
           grafik okunmaz olur ve zaten karnede de üçü tek tahmin
           sayılıyor. Grup, kayıtlarının birleşiminden çizilir. */
        const groups = {};

        closed.forEach((entry) => {
            const key = entry.created_at;

            if (!groups[key]) {
                groups[key] = {
                    created_at: entry.created_at,
                    resolved_at: entry.resolved_at,
                    low: entry.entry_low || entry.price,
                    high: entry.entry_high || entry.price,
                    price: entry.price,
                    exit: entry.outcome_price || entry.target,
                    hits: 0,
                    expired: 0,
                    count: 0,
                };
            }

            const group = groups[key];

            group.count += 1;

            if (entry.status === "hit") group.hits += 1;
            if (entry.status === "expired") group.expired += 1;

            if (entry.entry_low) {
                group.low = Math.min(group.low, entry.entry_low);
            }

            if (entry.entry_high) {
                group.high = Math.max(group.high, entry.entry_high);
            }

            // Çıkış, en son kapanan kaydınki.
            if (entry.resolved_at >= group.resolved_at) {
                group.resolved_at = entry.resolved_at;
                group.exit = entry.outcome_price || entry.target;
            }
        });

        /* Sonucu çoğunluk verir, berabere kalırsa tutmadı sayılır
           — karnenin her yerinde olduğu gibi. */
        const outcome = (group) =>
            group.hits * 2 > group.count
                ? "hit"
                : group.expired === group.count
                ? "expired"
                : "miss";

        // En yeni altı tahmin: fazlası grafiği çizgi yığınına çevirir.
        const drawn = Object.keys(groups)
            .map((key) => groups[key])
            .sort((a, b) => a.created_at - b.created_at)
            .slice(-6);

        /* İz **sol bölümde** kalır.

           Sağ bölüm açık senaryonun yeri: giriş, hedef ve
           geçersizleme oraya çizilir. Geçmiş iz oraya taşarsa
           ikisi birbirine karışır ve grafiğin asıl işi bozulur. */
        const right = Math.min(
            view.projection,
            view.left + view.width
        );

        const usable = right - view.left - view.step;

        if (usable <= 0) return;

        const toX = (at) =>
            view.left + ((at - first) / span) * usable + view.step / 2;

        const blue = themeColors.get("--blue", "#1e6fe0");

        const tone = {
            hit: themeColors.get("--green", "#0ecb81"),
            miss: themeColors.get("--red", "#f6465d"),
            expired: themeColors.get("--muted", "#707a8a"),
        };

        const context = view.context;
        const bottom = view.top + view.height;

        const clampY = (y) =>
            Math.max(view.top + 2, Math.min(bottom - 2, y));

        const clampX = (x) => Math.max(view.left, Math.min(right, x));

        context.save();

        // Sağ bölüme taşmasın: kırpma alanı sol bölüm.
        context.beginPath();
        context.rect(
            view.left,
            view.top,
            right - view.left,
            view.height
        );
        context.clip();

        drawn.forEach((group) => {
            const startX = clampX(toX(group.created_at));

            const endX = clampX(
                inside(group.resolved_at) ? toX(group.resolved_at) : right
            );

            const status = outcome(group);
            const color = tone[status] || tone.expired;

            // Giriş bölgesi: kesikli mavi çerçeve, dolgusuz.
            if (group.high > group.low) {
                const top = clampY(view.toY(group.high));
                const low = clampY(view.toY(group.low));

                context.strokeStyle = blue;
                context.globalAlpha = 0.55;
                context.lineWidth = 1;
                context.setLineDash([3, 2]);

                context.strokeRect(
                    startX,
                    top,
                    Math.max(5, endX - startX),
                    Math.max(3, low - top)
                );
            }

            if (!group.exit) return;

            const fromY = clampY(
                view.toY(
                    group.high > group.low
                        ? (group.high + group.low) / 2
                        : group.price
                )
            );

            const exitY = clampY(view.toY(group.exit));

            context.strokeStyle = color;
            context.globalAlpha = 0.7;
            context.lineWidth = 1.1;
            context.setLineDash([2, 2]);

            context.beginPath();
            context.moveTo(startX, fromY);
            context.lineTo(endX, exitY);
            context.stroke();

            context.setLineDash([]);
            context.globalAlpha = 0.95;
            context.fillStyle = color;

            context.beginPath();
            context.arc(endX, exitY, 3, 0, Math.PI * 2);
            context.fill();
        });

        context.restore();
    }

    const OUTCOME_MARK = { hit: "✓", miss: "✗", expired: "–" };

    /**
     * Bu coinde botun karnesi.
     *
     * Odak ekranı yeni bir iddia gösteriyor ama o iddiayı
     * söyleyenin aynı coindeki geçmişini göstermiyordu. Aynı bot
     * burada son yedi tahminin dördünü tutturduysa %76'lık yeni
     * tahmin bir anlam taşır; yedide birini tutturduysa başka bir
     * anlam taşır. Bilgi zaten defterde duruyordu, yalnızca
     * yanlış ekrandaydı.
     *
     * Tahminin yerine değil **yanına** yazılır.
     */
    function coinRecord(symbol, baseAsset) {
        const record =
            SBApi && SBApi.symbolRecord
                ? SBApi.symbolRecord(symbol)
                : null;

        if (!record || !record.closed) {
            const open = record ? record.open : 0;

            return `
                <div class="card">
                    <div class="card-title">
                        <span>${escapeHtml(baseAsset)} · bot karnesi</span>
                        <span class="pill neutral">${
                            open ? open + " açık" : "kayıt yok"
                        }</span>
                    </div>
                    <div class="faint">
                        ${
                            open
                                ? "Bu coinde henüz kapanmış tahmin yok; " +
                                  "açık tahminler sonuçlanınca karne burada görünür."
                                : "Bu coinde botun geçmişi yok. Bu, " +
                                  "üretilen ilk tahmin."
                        }
                    </div>
                </div>
            `;
        }

        const marks = record.last
            .map(
                (status) =>
                    `<i class="${status}">${
                        OUTCOME_MARK[status] || "?"
                    }</i>`
            )
            .join("");

        return `
            <div class="card">
                <div class="card-title">
                    <span>${escapeHtml(baseAsset)} · bot karnesi</span>
                    <span class="pill neutral">
                        ${record.closed} tahmin
                    </span>
                </div>

                <div class="record">
                    <span class="record-num">
                        <b>%${record.hit_rate.toFixed(0)}</b>
                        <small>tuttu</small>
                    </span>

                    <span class="record-bar">
                        <span class="record-track">
                            <i class="h" style="flex:${record.hits}"></i>
                            <i class="m" style="flex:${
                                record.closed - record.hits
                            }"></i>
                        </span>
                        <span class="record-meta">
                            <span>
                                ${record.hits} tuttu ·
                                ${record.closed - record.hits} tutmadı
                            </span>
                            <span>
                                gerçek oran
                                %${record.hit_low.toFixed(
                                    0
                                )}–${record.hit_high.toFixed(0)}
                            </span>
                        </span>
                    </span>
                </div>

                <div class="record-note">
                    ${
                        marks
                            ? `Son ${record.last.length} tahmin
                               <span class="last3">${marks}</span> · `
                            : ""
                    }
                    ${
                        record.average_hold_ms
                            ? `bu coinde ortalama
                               <b>${heldFor(record.average_hold_ms)}</b>
                               tutuluyor · `
                            : ""
                    }
                    girilebilir olan
                    <b>${record.entered}/${record.closed}</b>
                </div>
            </div>
        `;
    }

    /**
     * Risk / ödül şeridi.
     *
     * Senaryo şeridi fiyatın nerede olduğunu gösterir; oranın
     * kendisini göstermez. Aynı tahmin doğduğu anda 2,4:1
     * olabilir, fiyat hedefe yaklaştığında 0,6:1'e düşer —
     * tahmin hâlâ "geçerli" görünürken artık alınmaya değmez.
     *
     * Botun tahminini değiştirmez; aynı tahminin farklı anlarda
     * farklı bir işlem olduğunu söyler.
     */
    function riskRewardStrip(horizon, data) {
        const targets = horizon.primary_targets || [];
        const invalidation = horizon.invalidation || {};

        const target = targets.length ? targets[0].price : 0;
        const stop = invalidation.price || 0;

        // Canlı fiyat varsa o kullanılır: oran ana ölçü değil,
        // "şu an" ölçüsüdür.
        const now = state.focus.lastPrice || horizon.price || 0;

        const measure = SBForecast.riskReward(now, target, stop);

        if (measure.ratio === null) return "";

        /* Fiyat senaryonun dışına çıkmışsa oran yalan söyler.

           Geçersizlemenin ötesinde bir fiyat için "risk %48"
           yazmak anlamsızdır: risk alınmış ve senaryo bozulmuştur.
           Hedefin ötesinde de öyle: ödül kalmamıştır. İkisinde de
           oran değil **durum** yazılır. */
        const outside =
            measure.position < 0
                ? "broken"
                : measure.position > 1
                ? "reached"
                : "";

        const precision = data.price_precision;

        // Fiyat şeridin dışına taşabilir; çizim kırpılır ama
        // sayılar gerçeği söyler.
        const at = Math.max(2, Math.min(98, measure.position * 100));

        const up = target > stop;

        return `
            <div class="card">
                <div class="card-title">
                    <span>Şu an girsem</span>
                    <span class="faint">canlı</span>
                </div>

                <div class="rr">
                    <i class="rr-line ${up ? "up" : "down"}"></i>
                    <i class="rr-end" style="left:0"></i>
                    <i class="rr-end" style="right:0"></i>
                    <i class="rr-now" style="left:${at.toFixed(1)}%"></i>
                </div>

                <div class="rr-labels">
                    <span>
                        <em>Geçersizleme</em>
                        <b>${price(stop, precision)}</b>
                    </span>
                    <span>
                        <em>Hedef</em>
                        <b>${price(target, precision)}</b>
                    </span>
                </div>

                <div class="rr-sum">
                    <span>
                        ${
                            outside
                                ? "<span class=\"faint\">fiyat şeridin dışında</span>"
                                : `<span class="down">risk
                            −${measure.risk_percent.toFixed(2)}%</span>
                        ·
                        <span class="up">ödül
                            +${measure.reward_percent.toFixed(2)}%</span>`
                        }
                    </span>
                    <b class="${
                        outside
                            ? "down"
                            : measure.tone === "positive"
                            ? "up"
                            : measure.tone === "danger"
                            ? "down"
                            : ""
                    }">${
                        outside
                            ? outside === "broken"
                                ? "bozuldu"
                                : "ulaştı"
                            : measure.ratio.toFixed(1) + " : 1"
                    }</b>
                </div>

                <div class="rr-note">${
                    outside
                        ? outside === "broken"
                            ? "Fiyat <b>geçersizlemenin ötesinde</b>. " +
                              "Senaryo bozulmuş; oran hesaplanmaz."
                            : "Fiyat <b>hedefi geçmiş</b>. " +
                              "Bu tahminde alınacak yol kalmamış."
                        : riskRewardNote(measure, horizon, now)
                }</div>
            </div>
        `;
    }

    function riskRewardNote(measure, horizon, now) {
        const zone = horizon.entry_zone || {};

        const parts = [];

        if (zone.high && now > zone.high) {
            parts.push("Fiyat giriş bölgesinin <b>üstüne çıkmış</b>.");
        } else if (zone.low && now < zone.low) {
            parts.push("Fiyat giriş bölgesinin <b>altına inmiş</b>.");
        } else if (zone.low && zone.high) {
            parts.push("Fiyat <b>giriş bölgesinin içinde</b>.");
        }

        if (measure.ratio >= SBConfig.riskRewardGood) {
            parts.push("Ödül riskin belirgin üstünde.");
        } else if (measure.ratio < 1) {
            parts.push(
                "Ödül riskten küçük: bölgeye geri dönmezse bu " +
                    "tahmin alınabilir olmaktan çıkar."
            );
        } else {
            parts.push("Ödül ile risk birbirine yakın.");
        }

        return parts.join(" ");
    }

    const VERDICT_CLASS = {
        "iddialı": "bold",
        "mütevazı": "modest",
        belirsiz: "",
    };

    function clampPercent(value) {
        return Math.max(0, Math.min(100, Number(value) || 0));
    }

    /**
     * Kalibrasyonun tek cümlelik özeti.
     *
     * Puanın kendisi bir şey anlatmaz; hangi kovada sapma
     * **ölçülmüş** olduğu anlatır. Aralık botun dediğini
     * kapsıyorsa bir şey söylemek için erkendir ve panel bunu
     * saklamaz.
     */
    function calibrationNote(buckets, keys) {
        const measured = keys.filter(
            (key) => buckets[key].verdict !== "belirsiz"
        );

        if (!measured.length) {
            return `
                <div class="cal-note">
                    Her kovada aralık botun dediği yüzdeyi
                    kapsıyor: sapma <b>henüz ölçülmedi</b>.
                    Kayıt biriktikçe bantlar daralır.
                </div>
            `;
        }

        const parts = measured.map((key) => {
            const bucket = buckets[key];

            return `<b>%${escapeHtml(key.replace("-", "–"))}</b>
                kovasında bot ${
                    bucket.verdict === "iddialı"
                        ? "fazla iddialı"
                        : "mütevazı"
                }
                (dediği %${bucket.predicted.toFixed(
                    0
                )}, gerçekleşen %${bucket.realized.toFixed(0)})`;
        });

        return `<div class="cal-note">${parts.join(" · ")}.</div>`;
    }

    const ALERT_ICONS = {
        pump: "🚀",
        dump: "🔻",
        volume: "📊",
        top_gainer: "⭐",
        top_loser: "⚠️",
        target: "🎯",
        invalidation: "🛑",
    };

    // Hedef ve geçersizleme hiçbir zaman gruplanmaz: gruplamanın
    // tek amacı bu ikisinin öne çıkması. Onları da toplarsak
    // kalabalığı azaltıp önemli olanı gizlemiş oluruz.
    const ALERT_NEVER_GROUPED = ["target", "invalidation"];

    const ALERT_GROUP_LABEL = {
        pump: "coinde hızlı yükseliş",
        dump: "coinde hızlı düşüş",
        volume: "coinde hacim patlaması",
        top_gainer: "coin ilk 20 yükselene girdi",
        top_loser: "coin ilk 20 düşene girdi",
    };

    /**
     * Gün ayracı.
     *
     * Borsa saati kuralının bilinçli ikinci istisnası, sessiz
     * saatlerle aynı gerekçeyle: "Bugün" kullanıcının günüdür.
     * UTC ile ayırsaydık yerel saat 01.00'de yarım saat önceki
     * uyarı "Dün" görünürdü. Ayraç yalnızca etikettir; uyarının
     * kendi zaman damgası borsa saatinden gelmeye devam eder.
     */
    function dayBucket(timestamp) {
        const date = new Date(timestamp);
        const today = new Date(nowMs());

        const dayMs = 86400000;
        const startOf = (value) =>
            new Date(
                value.getFullYear(),
                value.getMonth(),
                value.getDate()
            ).getTime();

        const distance = Math.round((startOf(today) - startOf(date)) / dayMs);

        if (distance <= 0) return "Bugün";
        if (distance === 1) return "Dün";

        return date.toLocaleDateString("tr-TR", {
            day: "numeric",
            month: "long",
        });
    }

    /**
     * Aynı türden ardışık uyarıları tek satıra toplar.
     *
     * Ekranda altı uyarının dördü aynı türdense liste bir şey
     * anlatmaz. Grup yalnızca gösterimdir: uyarıların kendisi
     * silinmez, dokununca hepsi açılır.
     */
    function groupAlerts(alerts) {
        const rows = [];
        let lastDay = "";

        alerts.forEach((alert) => {
            const day = dayBucket(alert.created_at);

            if (day !== lastDay) {
                rows.push({ kind: "day", label: day });
                lastDay = day;
            }

            const previous = rows[rows.length - 1];

            if (
                previous &&
                previous.kind === "group" &&
                previous.type === alert.type &&
                ALERT_NEVER_GROUPED.indexOf(alert.type) < 0
            ) {
                previous.items.push(alert);
                return;
            }

            rows.push({
                kind: "group",
                type: alert.type,
                items: [alert],
            });
        });

        return rows;
    }

    function alertItemHtml(alert, nested) {
        return `
            <div class="alert-item${nested ? " nested" : ""}"
                 data-symbol="${alert.symbol}">
                ${alert.symbol && alert.symbol.endsWith("USDT")
                    ? coinLogo(alert.symbol.slice(0, -4), 30)
                    : `<span class="alert-icon pill ${alert.tone}">${ALERT_ICONS[alert.type] || "•"}</span>`}
                <span>
                    <div style="font-weight:700">
                        ${escapeHtml(alert.title)}
                        ${alert.watched ? '<span class="star on">★</span>' : ""}
                    </div>
                    <div class="faint">${escapeHtml(alert.message)}</div>
                    <div class="faint">${timeAgo(alert.created_at)}</div>
                </span>
            </div>
        `;
    }

    function alertGroupHtml(row, index) {
        if (row.items.length === 1) return alertItemHtml(row.items[0], false);

        const symbols = [];

        row.items.forEach((alert) => {
            const name = alert.base_asset || alert.symbol;

            if (symbols.indexOf(name) < 0) symbols.push(name);
        });

        const shown = symbols.slice(0, 5).join(", ");
        const rest = symbols.length > 5 ? ` +${symbols.length - 5}` : "";

        const label =
            ALERT_GROUP_LABEL[row.type] || "uyarı";

        return `
            <div class="alert-group" data-group="${index}">
                <div class="alert-item alert-head">
                    <span class="alert-icon pill ${row.items[0].tone}">
                        ${ALERT_ICONS[row.type] || "•"}
                    </span>
                    <span>
                        <div style="font-weight:700">
                            ${row.items.length} ${label}
                        </div>
                        <div class="faint">${escapeHtml(shown)}${rest}</div>
                        <div class="faint">
                            ${timeAgo(row.items[0].created_at)} ·
                            dokunup aç
                        </div>
                    </span>
                </div>
                <div class="alert-children" hidden>
                    ${row.items.map((alert) => alertItemHtml(alert, true)).join("")}
                </div>
            </div>
        `;
    }

    function renderAlerts() {
        const container = $("alerts-list");

        if (!state.alerts.length) {
            container.innerHTML =
                '<div class="empty">Henüz uyarı yok. ' +
                "Tarayıcı hızlı hareketleri ve üretilmiş sinyallerin " +
                "hedeflerini yakaladığında burada görünür.</div>";

            updateAlertBadge();
            return;
        }

        const shown = onlyNew ? state.alerts.filter(item=>unread.has(item.id)) : state.alerts;
        if (!shown.length) {
            container.innerHTML='<div class="empty">Okunmamış uyarı yok.</div>';
            updateAlertBadge();
            return;
        }
        container.innerHTML = groupAlerts(shown)
            .map((row, index) =>
                row.kind === "day"
                    ? `<div class="alert-day">${escapeHtml(row.label)}</div>`
                    : alertGroupHtml(row, index)
            )
            .join("");

        container.querySelectorAll(".alert-head").forEach((head) => {
            head.addEventListener("click", () => {
                const children =
                    head.parentElement.querySelector(".alert-children");

                if (children) children.hidden = !children.hidden;
            });
        });

        container
            .querySelectorAll(".alert-item:not(.alert-head)")
            .forEach((item) => {
                item.addEventListener("click", (event) => {
                    event.stopPropagation();
                    openFocus(item.dataset.symbol);
                });
            });

        updateAlertBadge();
    }

    /**
     * Bildirim köprüsü.
     *
     * Uygulama içinde tarayıcının Notification API'si yoktur;
     * WebView onu tanımaz. Bildirim native tarafa verilir.
     * Tarayıcıda ise standart yol kullanılır.
     */
    function notifier() {
        const native = window.SignalBotNative;

        if (native && native.notify) {
            return {
                kind: "native",
                allowed: () =>
                    native.hasNotificationPermission
                        ? native.hasNotificationPermission()
                        : true,
                request: () => {
                    if (native.requestNotificationPermission) {
                        native.requestNotificationPermission();
                    }

                    // İzin penceresi kullanıcıdan yanıt bekler;
                    // sonucu bir sonraki bildirimde görülür.
                    return true;
                },
                show: (title, body) => native.notify(title, body),
            };
        }

        if ("Notification" in window) {
            return {
                kind: "web",
                allowed: () => Notification.permission === "granted",
                request: async () =>
                    (await Notification.requestPermission()) === "granted",
                show: (title, body, tag) => {
                    new Notification(title, {
                        body: body,
                        icon: "/static/icons/icon-192.png",
                        tag: tag,
                    });
                },
            };
        }

        return null;
    }

    function notify(alert) {
        if (!state.notifications) return;

        /* Kısıtlar burada uygulanır.

           Uyarı listede yine görünür — kısıt yalnızca telefonun
           ses çıkarmasını engeller. Kullanıcı uygulamayı açtığında
           gece olanları eksiksiz görür. */
        if (window.SBNotify) {
            const when = new Date();

            const verdict = window.SBNotify.allows(
                alert,
                state.notifyRules,
                when.getHours() * 60 + when.getMinutes(),
                state.notifiedAt[alert.symbol] || 0,
                Date.now(),
                state.favorites.has(alert.symbol)
            );

            if (!verdict.allowed) return;
        }

        const bridge = notifier();

        if (!bridge || !bridge.allowed()) return;

        state.notifiedAt[alert.symbol] = Date.now();
        writeNotifiedAt();

        try {
            bridge.show(
                alert.title,
                alert.message,
                `${alert.type}-${alert.symbol}`
            );
        } catch (error) {
            /* bildirim gösterilemezse uyarı listede kalır */
        }
    }

    async function toggleNotifications() {
        const bridge = notifier();

        if (!bridge) {
            toast("Bu cihaz bildirim desteklemiyor");
            return;
        }

        if (state.notifications) {
            state.notifications = false;
            localStorage.setItem("signalbot.notify", "0");
            toast("Bildirimler kapatıldı");

            updateNotifyButton();
            return;
        }

        if (!bridge.allowed()) {
            const granted = await bridge.request();

            if (!granted) {
                toast("Bildirim izni verilmedi");
                return;
            }
        }

        state.notifications = true;
        localStorage.setItem("signalbot.notify", "1");

        toast(
            bridge.kind === "native"
                ? "Favori coinler için bildirim açık"
                : "Bu sekme açıkken bildirim gönderilecek"
        );

        updateNotifyButton();
    }

    function updateNotifyButton() {
        $("notify-toggle").classList.toggle("on", state.notifications);

        const label = $("settings-notify-state");

        if (label) {
            label.textContent = state.notifications ? "Açık" : "Kapalı";
        }
    }

    // ----------------------------------------------------------
    // Ölçülen isabet
    // ----------------------------------------------------------

    const HORIZON_TITLES = {
        short: "Kısa vade",
        medium: "Orta vade",
        long: "Uzun vade",
    };

    const OUTCOME_LABELS = {
        open: ["açık", "neutral"],
        hit: ["tuttu", "positive"],
        miss: ["tutmadı", "danger"],
        expired: ["süre doldu", "warning"],
    };

    /**
     * Defteri arka planda ölçer.
     *
     * `loadScore` yalnızca İsabet ekranı açıkken çalışır ve
     * ekranı yeniden çizer. Bu tur ekrana dokunmaz: kayıtları
     * kapatır, yalnızca İsabet görünürken çizimi tazeler.
     *
     * Mum kapanışına bağlı olan kural burada da geçerli: her
     * kaydın kendi diliminden önce yeniden sorulmaz, o yüzden
     * turun çoğu ağa hiç çıkmaz.
     */
    async function tickJournal() {
        if (state.mode !== "local" || !window.SBApi) return;

        try {
            const result = await SBApi.evaluateJournal();

            /* Yeniden ölçüm de ekranı tazeler: eski kuralla
               kapanmış bir kaydın sonucu değişmiş olabilir. */
            if (
                (result.closed || result.rechecked) &&
                state.view === "score"
            ) {
                renderScore();
            }
        } catch (error) {
            /* ölçüm başarısızsa sıradaki turda yeniden denenir */
        }
    }

    async function loadScore() {
        if (!$("account-report").hidden) refreshTrades();
        const panel = $("score-panel");

        if (!panel) return;

        if (state.mode !== "local" || !window.SBApi) {
            panel.innerHTML =
                '<div class="empty">İsabet ölçümü uygulama ' +
                "modunda çalışır.</div>";
            return;
        }

        renderScore();

        try {
            const result = await SBApi.evaluateJournal();

            if (result.closed || result.rechecked) renderScore();
        } catch (error) {
            /* ölçüm başarısızsa eldeki defter gösterilmeye devam */
        }
    }

    /* Defterin üstündeki halka grafik.

       Üç sayı (tuttu / tutmadı / süre doldu) yan yana kutularda
       duruyordu; oran ancak zihinden hesaplanıyordu. Halka
       oranı doğrudan gösterir ve boşluk payı — henüz sonuçlanmamış
       tahminler — ne kadar erken olduğumuzu da anlatır.

       Tuval yerine SVG: küçük, keskin ve tema değişiminde
       yeniden çizim gerektirmiyor. */
    /**
     * İki sayım birimi aynı ekranda: karışmasın.
     *
     * Üstteki kutular **tahmin** sayar (bir coinin üç vadesi tek
     * tahmindir); "Vadeye göre" ve "Kalibrasyon" ise **kayıt**
     * sayar. Kullanıcı bir kaydın "tutmadı" olduğunu görüp
     * üstteki kutuda "Tutmadı 0" okuyunca haklı olarak hata
     * sanıyor: o kaydın tahmini henüz kapanmamıştır, çünkü grup
     * ancak bütün kayıtları kapanınca sonuçlanır.
     */
    /* Kayıt satırı karneyle aynı mantığı okumalı; yoksa satır
       "bölgeye hiç uğramadı" derken karne "girildi" der. */
    function enterable(entry) {
        return SBApi && SBApi.wasEnterable
            ? SBApi.wasEnterable(entry)
            : !!entry.entered;
    }

    /* ----------------------------------------------------------
       İsabet ekranı

       Ekranın tek bir kuralı var: **her şey aynı veri anını ve
       aynı kapsamı okur**. Defter bir kez okunur, süzgeçler o
       tek anlık görüntüye uygulanır ve bütün kartlar, grafikler
       ve listeler o alt kümeden çizilir. Eskiden kartlar
       defterin tamamını, şerit kırpılmış bir kuyruğu, liste
       başka bir kuyruğu sayıyordu; aynı ekranda üç farklı cevap
       çıkıyordu.
       ---------------------------------------------------------- */

    /* Sonuç etiketleri: renk **tek başına** durum anlatmaz.

       Renk körlüğü bir yana, telefonda güneş altında yeşil ile
       gri ayırt edilmiyor. Her durumun bir simgesi ve bir sözü
       var; renk yalnızca destekliyor. */
    const SCORE_MARK = {
        hit: "✓",
        miss: "✕",
        expired: "⌛",
        open: "◷",
    };

    const OUTCOME_TONE = {
        hit: ["var(--green)", "tuttu"],
        miss: ["var(--red)", "tutmadı"],
        expired: ["var(--muted)", "süresi doldu"],
        open: ["var(--line-strong)", "açık"],
    };

    const SCORE_HORIZONS = [
        ["all", "Tüm vadeler"],
        ["short", "Kısa"],
        ["medium", "Orta"],
        ["long", "Uzun"],
    ];

    const SCORE_SCOPES = [
        ["all", "Tüm analizler"],
        ["flagged", "Kural onaylı"],
    ];

    /* Sonucun nedeni kayıtta kodla durur; ekranda cümleye döner.
       signals/journal.py -> REASON_* */
    const OUTCOME_REASONS = {
        hedef: "Fiyat, senaryo sınırına değmeden hedefe ulaştı.",
        stop: "Fiyat önce senaryo sınırına (stop) değdi.",
        ayni_mum:
            "Aynı mumda hem hedefe hem stopa değildi. Hangisinin " +
            "önce olduğu mum verisinden bilinemez; iki motorda da " +
            "temkinli taraf kazanır ve kayıt tutmadı sayılır.",
        vade: "Vade doldu; hedefe de stopa da değilmedi.",
        vade_veri_yok:
            "Vade doldu ama aralığa ait mum bulunamadı — çıkış " +
            "fiyatı ölçülemedi.",
        vade_siniri:
            "Vade doldu. Vadeyi kesen mum bir seviyeye değiyor ama " +
            "temasın vadeden önce mi sonra mı olduğu mum verisinden " +
            "bilinemez; sonuç doğrulanamadı sayılır.",
        eski_kural_dogrulanamadi:
            "Bu kayıt eski ölçüm kuralıyla kapanmıştı. Yeniden " +
            "ölçmek için yeterli mum geçmişi bulunamadı; sonucu " +
            "doğrulanamadı.",
    };

    /* Cihazın **yerel** gün sınırı.

       "Bugün" kullanıcının takvimindeki gündür; ölçüm saati
       borsadan okunsa da gün sınırı telefonun kendi saatinden
       gelir. İkisini karıştırmak, gece yarısı civarında ekranın
       kullanıcının görmediği bir güne bakmasına yol açardı. */
    function localDayStart() {
        const now = new Date();

        return new Date(
            now.getFullYear(),
            now.getMonth(),
            now.getDate()
        ).getTime();
    }

    function readScoreFilters() {
        const base = {
            horizon: "all",
            scope: "all",
            status: "all",
            /* Tek coine süzme: odaktaki "Geçmiş tahminler"
               bağlantısı buraya yazar. Boş ise bütün defter. */
            symbol: "",
        };

        try {
            const raw = localStorage.getItem("signalbot.score");

            return raw ? Object.assign(base, JSON.parse(raw)) : base;
        } catch (error) {
            return base;
        }
    }

    function writeScoreFilters() {
        try {
            localStorage.setItem(
                "signalbot.score",
                JSON.stringify(state.score)
            );
        } catch (error) {
            /* depolama kapalı olabilir; süzgeç yine çalışır */
        }
    }

    /* Vade ve kapsam süzgeci kayıt düzeyinde uygulanır.

       Durum süzgeci burada **yok**: o, tahmin düzeyinde çalışır
       ve yalnızca listeyi daraltır (sayaçlar süzgecin kendisi
       olduğu için sayılar yerinde kalmalı). */
    function scoreSubset(entries) {
        const filters = state.score;

        return entries.filter((entry) => {
            if (filters.symbol && entry.symbol !== filters.symbol) {
                return false;
            }

            if (
                filters.horizon !== "all" &&
                entry.horizon !== filters.horizon
            ) {
                return false;
            }

            if (filters.scope === "flagged" && !isFlagged(entry)) {
                return false;
            }

            return true;
        });
    }

    /* Botun "işte sinyal" dediği kural kararları; diğerleri
       (BEKLE, UZAK DUR) tahmin değil okumadır.
       signals/journal.py -> SIGNAL_ACTIONS */
    const FLAGGED_ACTIONS = ["ALIM İZLENEBİLİR", "SATIŞ BASKISI"];

    function isFlagged(entry) {
        return FLAGGED_ACTIONS.indexOf(entry.rule_action || "") >= 0;
    }

    function scoreSegment(name, options, active) {
        return `
            <div class="seg" role="group" data-seg="${name}">
                ${options
                    .map(
                        ([key, label]) => `
                    <button type="button"
                            class="seg-item${
                                key === active ? " on" : ""
                            }"
                            data-seg-key="${key}"
                            aria-pressed="${key === active}">
                        ${escapeHtml(label)}
                    </button>
                `
                    )
                    .join("")}
            </div>
        `;
    }

    /* Sayaç düğmesi: dokununca listeyi o duruma süzer.

       Sayı **tahmin** sayar (bir coinin üç vadesi tek tahmin);
       liste kayıt gösterir. İkisi ayrı birim olduğu için düğmenin
       altında hangi birimde olduğumuz yazılı durur. */
    /* Vade süzgeci **ölçüm birimini değiştirir**; ekran bunu
       söylemek zorundadır.

       "Tüm vadeler"de bir tahmin üç kayıttan oluşur (kısa, orta,
       uzun) ve sonucu çoğunluk verir — oran tek bir vadenin
       hedef başarısı değildir. Tek vadeye süzülünce her tahmin
       tek kayda iner ve aynı oran artık doğrudan o vadenin hedef
       başarısıdır. İki farklı şey, aynı yerde, aynı biçimde
       yazılı duruyor; hangisine bakıldığı söylenmezse kullanıcı
       vade değiştirince oranın neden oynadığını anlayamaz.

       Not yalnızca vade seçiliyken çıkar: her zaman duran bir
       uyarı, okunmayan bir uyarıdır. */
    const HORIZON_UNIT = {
        short: "kısa vade",
        medium: "orta vade",
        long: "uzun vade",
    };

    function unitNote(horizon) {
        if (horizon === "all") return "";

        const name = HORIZON_UNIT[horizon] || horizon;

        return `
            <p class="unit-note">
                <b>Ölçüm birimi:</b> yalnızca <b>${escapeHtml(
                    name
                )}</b> kayıtları. Bu kapsamda her tahmin
                <b>tek kayıttır</b>, yani yukarıdaki oran
                doğrudan <b>${escapeHtml(name)} hedef
                başarısıdır</b> — üç vadenin çoğunluğu değil.
            </p>
        `;
    }

    function countButton(status, label, value, active) {
        return `
            <button type="button"
                    class="tally tl-${status}${active ? " on" : ""}"
                    data-status="${status}"
                    aria-pressed="${active}">
                <strong>${value}</strong>
                <small>${escapeHtml(label)}</small>
                <span class="tally-go" aria-hidden="true">›</span>
            </button>
        `;
    }

    function todayCard(entries) {
        const since = localDayStart();

        const mine = entries.filter((entry) => entry.created_at >= since);
        const stats = SBApi.journalStatsOf(mine) || {};
        const signals = stats.signals || {};

        const closed = signals.closed || 0;

        /* Tarih cihazın yerel gününden yazılır, sabitlenmez. */
        const today = new Date();

        const stamp = today.toLocaleDateString("tr-TR", {
            day: "numeric",
            month: "long",
        });

        return `
            <div class="card score-hero">
                <div class="hero-head">
                    <span class="hero-cap">Bugünkü tahminler</span>
                    <span class="faint">${escapeHtml(stamp)}</span>
                </div>

                <div class="hero-count">${signals.total || 0}</div>

                <div class="hero-line">
                    ${closed} sonuçlandı • ${signals.open || 0} açık
                </div>



                <div class="tally-row">
                    ${countButton(
                        "hit",
                        "Tuttu",
                        signals.hits || 0,
                        state.score.status === "hit"
                    )}
                    ${countButton(
                        "miss",
                        "Tutmadı",
                        signals.misses || 0,
                        state.score.status === "miss"
                    )}
                    ${countButton(
                        "expired",
                        "Süresi doldu",
                        signals.expired || 0,
                        state.score.status === "expired"
                    )}
                    ${countButton(
                        "open",
                        "Açık",
                        signals.open || 0,
                        state.score.status === "open"
                    )}
                </div>

            </div>
        `;
    }

    /* "Toplam isabet": bütün dönemin sonuçlanan tahmin oranı.

       Başlıktaki oran **nötr** çizilir. Yeşil bir yüzde, sayının
       kendisi bir başarı karnesiymiş gibi okunur; oysa %32 kötü,
       %32 iyi ya da anlamsız olabilir — bunu belirleyen ödül /
       risk oranıdır ve o, beklenen değer bölümünde durur.

       Çubuk ile oran **aynı paydayı** kullanır (sonuçlanan
       tahminler). Açıklar çubuğun içine girmez: girerlerse gözle
       okunan doluluk başlıktaki sayıyı tutmaz. */
    function totalCard(stats, signals) {
        const closed = signals.closed || 0;
        const hits = signals.hits || 0;
        const open = signals.open || 0;

        const pending =
            (signals.pending || 0) + (signals.unproven_signals || 0);

        const rate =
            closed && signals.hit_rate !== null
                ? Math.round(signals.hit_rate) + "%"
                : "—";

        // Çubuk yuvarlanmamış paydan çizilir; başlık yuvarlar.
        const fill = closed ? (hits / closed) * 100 : 0;

        return `
            <div class="card score-hero">
                <div class="hero-head">
                    <span class="hero-cap">Toplam isabet</span>
                </div>

                <div class="hero-rate-row">
                    <div class="hero-rate">${rate}</div>
                    <div class="hero-rate-side">
                        <b>${hits} tuttu</b> / ${closed} sonuçlandı
                    </div>
                </div>

                <div class="hero-bar" role="img"
                     aria-label="${closed} sonuçlanan tahminin ${hits} tanesi tuttu">
                    <i style="width:${clampPercent(fill)}%"></i>
                </div>

                <div class="hero-line">
                    ${open} açık — orana girmez
                </div>

                ${
                    pending
                        ? `<button type="button" class="verify-row"
                                   id="score-verify-row">
                               <span class="vr-mark" aria-hidden="true">!</span>
                               <span>${pending} tahmin doğrulama bekliyor</span>
                               <span class="vr-go" aria-hidden="true">›</span>
                           </button>`
                        : ""
                }

                ${
                    closed
                        ? `<p class="faint hero-note">
                               Gerçek oran <b>%${Math.round(
                                   signals.hit_low
                               )} – %${Math.round(
                              signals.hit_high
                          )}</b> arasında.
                           </p>`
                        : `<p class="faint hero-note">
                               ${
                                   pending
                                       ? `<b>Henüz doğrulanmış sonuç
                                          yok.</b> ${pending} tahmin
                                          doğrulama bekliyor.`
                                       : "Henüz sonuçlanmış tahmin yok."
                               }
                           </p>`
                }
            </div>
        `;
    }

    /* Halka: **yalnızca kapalı** tahminler.

       Ortadaki yüzde kapalı tahminlerin isabetiydi ama halkaya
       açıklar da bir dilim olarak giriyordu: merkez ile halka
       farklı paydaları anlatıyor, halkanın gözle okunan oranı
       merkezdeki sayıyı tutmuyordu. Artık halka kapalı kümeden
       kuruluyor; açıklar halkanın dışında, ayrı bir satırda. */
    function outcomeDonut(signals) {
        const hit = signals.hits || 0;
        const miss = signals.misses || 0;
        const expired = signals.expired || 0;
        const open = signals.open || 0;

        const closed = hit + miss + expired;

        if (!closed) {
            return `
                <div class="faint">
                    Henüz sonuçlanan tahmin yok; ${open} tahmin açık.
                </div>
            `;
        }

        const size = 132;
        const stroke = 16;
        const radius = (size - stroke) / 2;
        const circumference = 2 * Math.PI * radius;

        const parts = [
            { value: hit, color: "var(--green)", label: "tuttu" },
            { value: miss, color: "var(--red)", label: "tutmadı" },
            {
                value: expired,
                color: "var(--muted)",
                label: "süresi doldu",
            },
        ].filter((part) => part.value > 0);

        let offset = 0;

        const arcs = parts
            .map((part) => {
                const length = (part.value / closed) * circumference;

                const arc = `
                    <circle cx="${size / 2}" cy="${size / 2}"
                        r="${radius}" fill="none"
                        stroke="${part.color}"
                        stroke-width="${stroke}"
                        stroke-dasharray="${length.toFixed(2)} ${(
                    circumference - length
                ).toFixed(2)}"
                        stroke-dashoffset="${(-offset).toFixed(2)}"
                        transform="rotate(-90 ${size / 2} ${size / 2})" />
                `;

                offset += length;

                return arc;
            })
            .join("");

        return `
            <div class="donut-wrap">
                <div class="donut">
                    <svg viewBox="0 0 ${size} ${size}"
                         width="${size}" height="${size}"
                         role="img"
                         aria-label="Sonuçlanan ${closed} tahminin dağılımı">
                        ${arcs}
                    </svg>
                    <span class="donut-middle">
                        <b>${Math.round((hit / closed) * 100)}%</b>
                        <small>${closed} sonuç</small>
                    </span>
                </div>

                <ul class="donut-key">
                    ${parts
                        .map(
                            (part) => `
                        <li>
                            <i style="background: ${part.color}"></i>
                            ${escapeHtml(part.label)}
                            <b>${part.value}</b>
                        </li>
                    `
                        )
                        .join("")}
                </ul>
            </div>

            <p class="faint donut-note">
                Halka <b>yalnızca sonuçlanan</b> ${closed} tahminden
                oluşur; ortadaki oran da aynı paydayı kullanır.
                Açık ${open} tahmin halkaya girmez.
            </p>
        `;
    }

    /* Tahmin zaman şeridi.

       Tek bir yüzde, o oranın **ne zaman** kazanıldığını
       söylemiyor. Her tahmin bir blok, soldan sağa zaman.

       Şerit motorun ürettiği `timeline` dizisini olduğu gibi
       çizer. Bunun iki sebebi var: gruplar **tam defter**
       üzerinden kurulur (kırpılmış bir kuyruktan grup kurmak,
       üçüncü kaydı dışarıda kalan grupları yanlışlıkla
       "sonuçlandı" sayıyordu) ve sıra **gerçek kronolojidir**
       (açıklar sona taşınmaz). Başlık, bloklar ve sayaçlar aynı
       diziyi sayar. */
    function outcomeTimeline(timeline) {
        const blocks = timeline || [];

        if (!blocks.length) return "";

        const counts = {};

        blocks.forEach((block) => {
            counts[block.status] = (counts[block.status] || 0) + 1;
        });

        const span = (first, last) => {
            const day = (value) =>
                new Date(value).toLocaleDateString("tr-TR", {
                    day: "2-digit",
                    month: "short",
                });

            return day(first) + " → " + day(last);
        };

        return `
            <div class="card">
                <div class="card-title">
                    <span>Son ${blocks.length} tahmin</span>
                    <span class="faint">${escapeHtml(
                        span(
                            blocks[0].created_at,
                            blocks[blocks.length - 1].created_at
                        )
                    )}</span>
                </div>

                <div class="timeline">
                    ${blocks
                        .map((block) => {
                            const tone =
                                OUTCOME_TONE[block.status] ||
                                OUTCOME_TONE.open;

                            const name =
                                block.base_asset || block.symbol;

                            return `<button type="button"
                                class="tl-block tl-${block.status}"
                                data-open-entry="${escapeHtml(
                                    (block.ids || [])[0] || ""
                                )}"
                                style="background: ${tone[0]}"
                                aria-label="${escapeHtml(
                                    name
                                )} — ${tone[1]}"
                                title="${escapeHtml(name)} — ${
                                tone[1]
                            }"></button>`;
                        })
                        .join("")}
                </div>

                <div class="timeline-key">
                    ${Object.keys(OUTCOME_TONE)
                        .filter((key) => counts[key])
                        .map(
                            (key) => `
                        <span>
                            <i style="background: ${
                                OUTCOME_TONE[key][0]
                            }"></i>
                            ${OUTCOME_TONE[key][1]}
                            <b>${counts[key]}</b>
                        </span>
                    `
                        )
                        .join("")}
                </div>

                <p class="faint">
                    Soldan sağa eskiden yeniye, gerçek üretim
                    sırasıyla. Bir bloğa dokunun: o tahminin
                    ayrıntısı açılır.
                </p>
            </div>
        `;
    }

    /* Varsayımsal ortalama getiri.

       Başlık bilerek "ne kazandırıyor" demiyor. Bu sayı bir
       kazanç değil, bir **varsayımın** aritmetiği: her sinyale
       giriş bölgesinin ortasından girip hedefte ya da stopta
       çıkmış olsaydınız. Giriş bölgesine temas etmek, o bölgenin
       orta fiyatından işlem gerçekleştiğini kanıtlamaz; komisyon,
       kayma ve fonlama da hesaba girmiyor.

       Ayrıntılar açılır bölümde: ilk ekranı uzun açıklama değil,
       sayı ve kapsamı kaplamalı. */
    let reportAccount = "signals";
    function switchReport(name) {
        reportAccount = name;
        const show = name !== "signals";
        $("report-tabs").hidden = !$("view-score").classList.contains("stats");
        $("report-tabs").querySelectorAll("button").forEach(b=>b.classList.toggle("chosen", b.dataset.account === name));
        $("account-report").hidden = !show;
        $("score-panel").hidden = show;
        document.querySelector("#view-score .score-head").hidden = show;
        $("report-term").hidden = name !== "virtual";
        $("legacy-account").hidden = name !== "virtual" || !$("paper-panel").textContent;
        if (show) { paintAccount(); refreshTrades(); }
    }

    function paintAccount() {
        const sim = reportAccount === "virtual";
        const key = sim ? $("report-term").value : "main";
        const book = snapshot?.books?.[key];
        const panel = $("account-numbers");
        const title = sim ? "Sanal Trader" : "Gerçek hesap";
        const heading = `<h2>${title}</h2>`;
        if (!book || !Number.isFinite(book.closed)) {
            panel.innerHTML = heading + '<p class="m-hint">' + (!snapshot ? "İşlem verisi alınamadı." :
                sim ? "Bu vadede henüz kayıt yok. Ayarlar → Trader bölümünden başlatabilirsin." :
                "Gerçek hesap kaydı yok. Deneme ağı bu karneye dahil edilmez.") + "</p>";
            return;
        }
        const amount = n => displayMoney(n) + " USDT";
        const pct = (part,total) => total ? "%" + displayMoney(part*100/total) : "—";
        const line = (label,value) => `<div class="report-line"><span>${escapeHtml(label)}</span><b>${escapeHtml(String(value))}</b></div>`;
        const history = (book.rows || []).filter(t => t.group === "past");
        const outcomes = Object.entries(book.coins || {}).sort((a,b)=>b[1]-a[1]);
        panel.innerHTML = heading +
            `<p class="m-hint">${sim ? escapeHtml(spanName[book.horizon] || "") : "Tüm vadeler"} · Kayıtlı işlemler · ${sim?"Sanal bakiye":"Trader bütçesi"}</p>
            <div class="report-net">Kapanan işlemler · Net K/Z<strong class="${changeClass(book.net)}">${amount(book.net)}</strong></div>` +
            line("Bugün kapanan K/Z", amount(book.day)) +
            line("Açık K/Z (tahmini)", Number.isFinite(book.openPnl) ? amount(book.openPnl) : "Güncel fiyat yok") +
            line("Kullanılabilir nakit",amount(book.cash)) + line("Bütçe tavanı",amount(book.budget)) +
            line("İşlem başı sınır", amount(book.perTrade)) +
            line("Kapanan işlem",book.closed) + line("Kazandıran işlem",pct(book.wins,book.closed)) +
            line("Tahmini komisyon",amount(book.fees)) + line("En yüksek düşüş","%"+displayMoney(book.drawdown)) +
            (!sim && book.closed ? '<h3>Vadeye göre sonuç</h3>' + Object.keys(spanName).filter(h => book.terms?.[h])
                .map(h => line(spanName[h] + " · " + book.terms[h].count + " işlem", amount(book.terms[h].net))).join("") : "") +
            (history.length ? '<details><summary>Son kapanan işlemler (' + history.length + ')</summary>' +
                history.map(t => line(t.symbol + " · " + (spanName[t.horizon] || "—"), amount(t.pnl))).join("") + "</details>" : "") +
            '<h3>Bakiye kontrolü</h3>' + line("Nakit yetersizliği yaşayan aday",book.cashBlocks) +
            (book.lastBlock ? line("Son engel",new Date(book.lastBlock).toLocaleString("tr-TR")) : "") +
            (book.cash < book.perTrade ? '<p class="m-hint">Standart alım için nakit yetersiz. Açık emir ve pozisyonlarda ayrılan tutarı kontrol et.</p>' : "") +
            '<h3>Zarar sonrası yeniden giriş</h3><p class="m-hint">Aynı paritede zarar kapanışından sonraki 30 dakikada açılıp kapanan işlemler.</p>' +
            line("İşlem",book.retries) + line("Kazandıran işlem",pct(book.retryWins,book.retries)) +
            line("Net sonuç",amount(book.retryNet)) +
            (outcomes.length ? '<h3>Parite bazında net sonuç</h3>' + outcomes.map(([k,v])=>line(k,amount(v))).join("") : "");
    }

    // Eski hesabın geçiş anındaki sonuçlarını yalnız bir kez sakla. Yeni sinyalleri burada yürütme.
    function archivePaper() {
        if (!IN_ORION || !window.SBApi || !SBApi.paperLedger) return;
        const key = "ek.paper.archive.v1";
        try {
            let saved = JSON.parse(localStorage.getItem(key) || "null");
            if (!saved) {
                const all = SBApi.journalEntries() || [];
                saved = {at: Date.now(), book: all.length ? SBApi.paperLedger(all) : null};
                localStorage.setItem(key, JSON.stringify(saved));
            }
            if (saved.book) $("paper-panel").innerHTML = archiveCard(saved.book);
        } catch (_) {
            $("paper-panel").textContent = "Arşiv okunamadı. Sinyal kayıtları korunuyor.";
        }
    }

    function archiveCard(book) {
        const signed = (number, unit) =>
            (number >= 0 ? "+" : "−") + unit + displayMoney(Math.abs(number));

        const money = (number) => displayMoney(number) + " $";

        const tone =
            book.expectancy && book.expectancy.sign_clear
                ? book.expectancy.average > 0
                    ? "up"
                    : "down"
                : "flat";

        const skipNames = {
            acik_satis_yok: "açığa satış yok (spot)",
            bolgeye_girmedi: "giriş bölgesine gelmedi",
            dogrulanamadi: "sonucu doğrulanamadı",
            ayni_coin_acik: "aynı coinde işlem açıktı",
            acik_islem_siniri: "açık işlem sınırı doldu",
            nakit_yetmedi: "nakit yetmedi",
        };

        const skipped = Object.keys(book.skipped || {})
            .filter((key) => book.skipped[key] > 0)
            .map(
                (key) =>
                    `<li>${escapeHtml(skipNames[key] || key)}: ${
                        book.skipped[key]
                    }</li>`
            )
            .join("");

        const last = book.trades
            .slice(-5)
            .reverse()
            .map(
                (trade) => `
                    <li>
                        <b>${escapeHtml(trade.symbol.replace("USDT", ""))}</b>
                        ${escapeHtml(SBFormat.signalPrice(trade.entry_price))} →
                        ${escapeHtml(SBFormat.signalPrice(trade.exit_price))}
                        <span class="${trade.pnl >= 0 ? "up" : "down"}">
                            ${escapeHtml(signed(trade.pnl_percent, "%"))}
                        </span>
                    </li>`
            )
            .join("");

        const rate =
            book.win_rate === null
                ? "—"
                : "%" +
                  Math.round(book.win_rate) +
                  " (güven aralığı %" +
                  Math.round(book.win_low) +
                  "–" +
                  Math.round(book.win_high) +
                  ")";

        return `
            <details class="card score-more paper-card" open>
                <summary>
                    <span>Geçmiş sonuç</span>
                    <em class="sum-value ${book.closed_count ? tone : ""}">${
            book.closed_count
                ? escapeHtml(signed(book.return_percent, "%"))
                : "—"
        }</em>
                </summary>
                <div class="score-more-body">
                    <p class="faint">Geçiş anındaki kayıtlar. Bu hesap artık güncellenmez. Sanal Trader bakiyesine eklenmez.</p>
                    <div class="ev-hero ${tone}">
                        <div class="ev-big">${escapeHtml(
                            money(book.equity)
                        )}</div>
                        <div class="ev-cap">
                            ${book.closed_count} kapanan işlem ·
                            ${book.open.length} açık · ödenen maliyet
                            ${escapeHtml(money(book.fees_paid))} ·
                            en derin düşüş
                            %${book.max_drawdown_percent.toFixed(1).replace(".", ",")}
                        </div>
                    </div>
                    <p class="faint">Kazandıran işlem: ${escapeHtml(rate)}</p>
                    ${book.open.length ? `<h3>Açık işlemler</h3><ul class="paper-trades">${book.open.map(t =>
                        `<li><b>${escapeHtml(t.symbol.replace(/USDT$/, ""))}</b> · Giriş ${escapeHtml(SBFormat.signalPrice(t.entry_price))} · ${money(t.cost)}</li>`
                    ).join("")}</ul>` : ""}
                    ${last ? `<h3>Son kapanan işlemler</h3><ul class="paper-trades">${last}</ul>` : ""}
                    ${!book.open.length && !last ? '<p class="faint">Henüz uygun sinyal yok.</p>' : ""}
                    <p class="faint">Başlangıç ${money(book.start_balance)}. Tüm Defterdeki kısa vadeli, kural onaylı yükseliş sinyalleri kullanılır. Giriş bölgesinin ortasından alım varsayılır. Komisyon ve kayma hesaba katılır. Açık işlemler maliyetleriyle gösterilir.</p>
                    ${
                        skipped
                            ? `<p class="faint">İşleme dönüşmeyen sinyaller:</p>
                               <ul class="paper-skips">${skipped}</ul>`
                            : ""
                    }
                </div>
            </details>
        `;
    }

    function expectancyCard(stats, signals) {
        const value = stats.expectancy || {};

        if (!value.count) {
            return `
                <details class="card score-more">
                    <summary>
                        <span>Varsayımsal ortalama getiri</span>
                        <em class="sum-value">—</em>
                    </summary>
                    <div class="score-more-body">
                        <p class="faint">
                            Getirisi ölçülebilen sonuçlanmış tahmin
                            yok; ${signals.open || 0} tahmin açık.
                        </p>
                    </div>
                </details>
            `;
        }

        const signed = (number) =>
            (number >= 0 ? "+" : "") + number.toFixed(2) + "%";

        // Renk ancak aralık sıfırın bir tarafına düştüğünde.
        const tone = !value.sign_clear
            ? "flat"
            : value.average > 0
            ? "up"
            : "down";

        /* Oranlar **adetlerden** okunur, yuvarlanmış yüzdelerden
           değil: ekrandaki çarpım başlıktaki sayıyı vermeli.

           Bölüşüm getirinin işaretine göredir, "tuttu / tutmadı"
           durumuna göre değil. İkisi aynı şey değil: bir tahmin
           çoğunlukla tutmasa da getirisi artıda kapanabilir. */
        const share = (count) => (count / value.count) * 100;

        const piece = (label, text, klass) => `
            <div class="ev-bit">
                <b class="${klass || ""}">${escapeHtml(text)}</b>
                <small>${escapeHtml(label)}</small>
            </div>
        `;

        const missing = (value.total || 0) - value.count;

        return `
            <details class="card score-more">
                <summary>
                    <span>Varsayımsal ortalama getiri</span>
                    <em class="sum-value ${tone}">${escapeHtml(
            signed(value.average)
        )}</em>
                </summary>

                <div class="score-more-body">
                <div class="faint ev-scope">${value.count}${
            missing > 0 ? "/" + value.total : ""
        } tahmin üzerinden</div>

                <div class="ev-hero ${tone}">
                    <div class="ev-big">${escapeHtml(
                        signed(value.average)
                    )}</div>
                    <div class="ev-cap">
                        tahmin başına · giriş bölgesinin ortasından
                        · maliyetler hariç
                    </div>
                </div>

                <div class="ev-eq">
                    ${piece(
                        "artı getirili",
                        "%" + Math.round(share(value.wins))
                    )}
                    <span class="ev-op">×</span>
                    ${piece(
                        "ortalaması",
                        value.average_win === null
                            ? "—"
                            : signed(value.average_win),
                        "up"
                    )}
                    <span class="ev-op">+</span>
                    ${piece(
                        "eksi getirili",
                        "%" + Math.round(share(value.losses))
                    )}
                    <span class="ev-op">×</span>
                    ${piece(
                        "ortalaması",
                        value.average_loss === null
                            ? "—"
                            : signed(value.average_loss),
                        "down"
                    )}
                </div>

                ${
                    value.zeros
                        ? `<p class="faint">
                               Ayrıca <b>${value.zeros}</b> tahminin
                               getirisi tam sıfır (%${Math.round(
                                   share(value.zeros)
                               )}); ortalamaya katkısı sıfırdır ve
                               yukarıdaki iki paydan hiçbirine
                               girmez.
                           </p>`
                        : ""
                }

                ${
                    missing > 0
                        ? `<p class="faint">
                               Kapsam: sonuçlanan ${value.total}
                               tahminin <b>${value.count}</b> tanesinin
                               getirisi ölçülebildi. Eksik veri
                               <b>sıfır sayılmaz</b>, hesap dışında
                               bırakılır.
                           </p>`
                        : ""
                }

                <div class="ev-range ${value.sign_clear ? "" : "warn"}">
                    ${
                        value.low === null
                            ? "Tek örnek: ortalama gösterilebilir ama " +
                              "<b>anlamlı bir aralık kurulamaz</b>. " +
                              "Kesinlik iddiası yok."
                            : `Aralık <b>${escapeHtml(
                                  signed(value.low)
                              )} … ${escapeHtml(signed(value.high))}</b>.
                               ${
                                   value.sign_clear
                                       ? "Aralık sıfırın bir tarafında: " +
                                         "işaret bu örneklemde ayrışıyor."
                                       : "Aralık sıfırı kapsıyor: " +
                                         "işaretin yönü bu örneklemden " +
                                         "<b>ayrışmıyor</b>."
                               }`
                    }
                </div>

                <details class="score-more">
                    <summary>Bu sayı ne değil?</summary>
                    <div class="score-more-body">
                        <p>
                            <b>Gerçek işlem kazancı değil.</b> Giriş
                            bölgesine temas etmek, bölgenin <b>orta
                            fiyatından</b> işlem gerçekleştiğini
                            kanıtlamaz. Emir defteri, kayma, komisyon
                            ve fonlama maliyetleri hesaba
                            <b>girmiyor</b>.
                        </p>
                        <p>
                            <b>Tahmin doğruluğu ile işlem
                            yapılabilirlik ayrıdır.</b> Fiyat giriş
                            bölgesine hiç uğramadan hedefe gidebilir:
                            tahmin doğrudur ama o işleme girilemezdi.
                            Kayıt ayrıntısında hangisi olduğu yazar.
                        </p>
                        <p>
                            <b>Düşüş senaryosunda getiri
                            yönseldir.</b> Aşağı tahminde artı
                            getiri, fiyatın düştüğü anlamına gelir —
                            spot alımla elde edilen bir kazanç
                            değildir.
                        </p>
                        <p>
                            <b>Aralığın varsayımı.</b> Aralık,
                            ortalamanın standart hatasına normal
                            yaklaşımla (±1,96 × standart hata)
                            kurulur ve tahminlerin birbirinden
                            bağımsız, aynı dağılımdan geldiğini
                            varsayar. Piyasada bu varsayım tam
                            tutmaz; aralık gerçekte olduğundan dar
                            olabilir. Tek örnekte hiç kurulmaz.
                        </p>
                    </div>
                </details>
                </div>
            </details>
        `;
    }

    /* Ölçüm kuralları açılır bölümde durur: ilk ekranı sayı
       kaplamalı, açıklama değil. Ama gizlenmez — ekrandaki her
       oranın hangi kuralla çıktığı okunabilir olmalı. */
    function methodNote(stats, signals, entries) {
        const closedRecords = stats.closed || 0;
        const closedSignals = signals.closed || 0;

        const filtered = state.score.horizon !== "all";

        return `
            <details class="card score-more">
                <summary>Bu sayılar nasıl ölçülüyor?</summary>
                <div class="score-more-body">
                    <p>
                        <b>Kapsam.</b> Şu an
                        ${
                            state.score.scope === "flagged"
                                ? "yalnızca <b>kural onaylı</b> " +
                                  "sinyaller"
                                : "kural “BEKLE” dese de <b>bütün " +
                                  "analizler</b>"
                        }
                        gösteriliyor: <b>${entries.length}</b> kayıt,
                        <b>${signals.total || 0}</b> tahmin.
                    </p>
                    <p>
                        <b>“Bugünkü tahminler” ne sayar?</b> Yalnızca
                        bugün üretilen tahminleri; bugün
                        <b>sonuçlanan</b> eski tahminler buraya
                        girmez. Gün sınırı telefonun yerel saatine
                        göredir.
                    </p>
                    <p>
                        <b>Çubuk ile oran aynı paydayı kullanır:</b>
                        payda <b>sonuçlanan tahmin</b> sayısıdır.
                        Açık tahminler ikisine de girmez.
                    </p>
                    <p>
                        <b>Birim tahmindir.</b> Bir coini analiz
                        etmek üç kayıt üretir (kısa, orta, uzun);
                        üçü de aynı mumları okur. Üçünü ayrı saymak
                        bir doğru tahmini üç isabet gibi gösterir.
                        Şu an ${stats.total} kayıt
                        ${signals.total || 0} tahminde toplandı
                        (${closedRecords} kayıt, ${closedSignals}
                        tahmin sonuçlandı).
                    </p>
                    <p>
                        <b>Tahminin sonucu çoğunlukla belirlenir.</b>
                        ${
                            filtered
                                ? "Şu an tek vadeye süzülmüş " +
                                  "durumdasınız: her tahmin tek " +
                                  "kayıttan oluşuyor, yani oran " +
                                  "doğrudan <b>o vadenin hedef " +
                                  "başarısıdır</b>."
                                : "Üç vadenin çoğunluğu ne derse " +
                                  "tahmin odur; berabere kalırsa " +
                                  "tutmadı sayılır. Bu oran " +
                                  "<b>tek bir vadenin hedef başarısı " +
                                  "değildir</b> — onun için üstteki " +
                                  "vade süzgecini kullanın."
                        }
                    </p>
                    <p>
                        <b>Değerlendirme vadeyle sınırlıdır.</b>
                        Yalnızca tahminin üretildiği an ile vadesi
                        arasına <b>tamamen sığan</b> mumlar sayılır.
                        Vade sonrasındaki hedef ya da stop teması
                        sayılmaz, süre dolumu çıkışı vade
                        sonrasındaki mumdan alınmaz.
                    </p>
                    <p>
                        <b>Aynı mumda hedef ve stop.</b> Hangisinin
                        önce olduğu OHLC verisinden bilinemez;
                        Python ve JavaScript motorlarının ikisinde de
                        temkinli taraf kazanır ve kayıt
                        <b>tutmadı</b> sayılır.
                    </p>
                    <p>
                        <b>Süresi dolanlar paydadadır.</b> İsabet
                        oranı = tuttu ÷ (tuttu + tutmadı + süresi
                        doldu). Süresi dolan tahmin isabetsiz
                        sayılır, hesap dışında bırakılmaz.
                    </p>
                    <p>
                        <b>Sınır mumları belirsizdir.</b> Tahminin
                        doğduğu ya da vadenin bittiği mum, olay
                        sırasını kanıtlamaz; bu mumlar sayılmaz ve
                        sonuç gerekiyorsa "doğrulanamadı" diye
                        işaretlenir.
                    </p>
                </div>
            </details>
        `;
    }

    /* Ölçülemeyen kayıtlar sessizce geçiştirilmez. */
    /* Doğrulama uyarısı: kısa satır + ayrıntı.

       Eskiden burada "oranlara giriyor ama doğrulanamadı diye
       işaretli" yazıyordu — yani ekran, ölçülemediğini kabul
       ettiği bir sonucu yine de orana katıyordu. Artık
       katmıyor: doğrulanmış oran yalnızca güncel kuralla ve
       yeterli mumla ölçülmüş sonuçlardan çıkar.

       Kayıtlar **silinmiyor**. İki durum da ayrı bir süzgeçte
       erişilebilir; sayıları burada, birimleriyle birlikte
       yazılı. */
    function unprovenNote(stats) {
        const signals = (stats.signals || {});

        const pending = signals.pending || 0;
        const unproven = signals.unproven_signals || 0;

        if (!pending && !unproven) return "";

        const total = pending + unproven;

        return `
            <details class="card warn-card verify-note">
                <summary>
                    <span>⚠︎ ${total} tahmin doğrulama bekliyor</span>
                    <em class="sum-value">Ayrıntılar</em>
                </summary>

                <div class="score-more-body">
                    <p>
                        Sayı <b>tahmin</b> sayar (bir coinin aynı
                        anda üretilen vadeleri tek tahmindir).
                        Kayıt olarak karşılığı
                        <b>${stats.legacy || 0}</b> eski kuralla
                        ölçülmüş, <b>${stats.unproven || 0}</b>
                        doğrulanamayan kayıttır.
                    </p>

                    ${
                        pending
                            ? `<p>
                                   <b>${pending} tahmin eski kuralla
                                   ölçülmüş</b> ve yeniden ölçüm
                                   bekliyor. Yeterli mum geçmişi
                                   bulundukça güncel kuralla yeniden
                                   ölçülüyor; bulunamazsa
                                   doğrulanamadı diye işaretleniyor.
                               </p>`
                            : ""
                    }

                    ${
                        unproven
                            ? `<p>
                                   <b>${unproven} tahminin sonucu
                                   eldeki mum verisiyle
                                   kanıtlanamıyor</b> (eksik geçmiş
                                   ya da tam vade sınırındaki temas).
                               </p>`
                            : ""
                    }

                    <p>
                        Bunlar <b>doğrulanmış orana ve getiriye
                        girmez</b>. Başarısız sayılmazlar, sıfır
                        getirili sayılmazlar, açık kayda da
                        çevrilmezler — kendi kovalarında dururlar.
                        Bir tahminin vadelerinden biri
                        doğrulanamıyorsa <b>tahminin tamamı</b>
                        bekliyor sayılır; kalan vadelerden sonuç
                        üretilmez.
                    </p>

                    <button type="button" class="pill neutral"
                            id="score-show-pending">
                        Bekleyen kayıtları göster
                    </button>
                </div>
            </details>
        `;
    }

    // ----------------------------------------------------------
    // Kayıt ayrıntısı
    // ----------------------------------------------------------

    /* Ayrıntı **tek** yerde açılır.

       Hem liste satırı hem zaman şeridi bloğu aynı işlevi
       çağırır; ikinci bir kopya yazmak iki panelin zamanla
       birbirinden ayrılması demekti. Kayıt zaten cihazda; ağdan
       bir şey istenmez. */
    function bindJournalRows() {
        document.querySelectorAll("[data-entry]").forEach((row) => {
            const ac = () => toggleJournalDetail(row);

            row.addEventListener("click", ac);

            row.addEventListener("keydown", (event) => {
                if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault();
                    ac();
                }
            });
        });

        document
            .querySelectorAll("[data-open-entry]")
            .forEach((block) => {
                block.addEventListener("click", () => {
                    const id = block.dataset.openEntry;

                    if (!id) return;

                    /* Kimlikte iki nokta var ("BTCUSDT:short:…");
                       öznitelik seçicisine gömmek yerine satırlar
                       taranır. CSS.escape her WebView sürümünde
                       yok, tarama her yerde var. */
                    const row = [
                        ...document.querySelectorAll("[data-entry]"),
                    ].find((node) => node.dataset.entry === id);

                    if (row) {
                        // Kayıt listede varsa oraya gidilir:
                        // kullanıcı bağlamı kaybetmesin.
                        toggleJournalDetail(row);
                        row.scrollIntoView({
                            behavior: "smooth",
                            block: "center",
                        });

                        return;
                    }

                    // Listede değilse (süzgeç ya da kırpma) panel
                    // bloğun altında açılır.
                    toggleJournalDetail(block, id);
                });
            });
    }

    function findEntry(id) {
        return (state.score.snapshot || []).find(
            (item) => item.id === id
        );
    }

    function toggleJournalDetail(anchor, id) {
        const open = anchor.nextElementSibling;

        if (open && open.classList.contains("journal-detail")) {
            open.remove();
            return;
        }

        document
            .querySelectorAll(".journal-detail")
            .forEach((node) => node.remove());

        const entry = findEntry(id || anchor.dataset.entry);

        if (!entry) return;

        const up = entry.direction === "up";
        const digits = null;

        const stamp = (value) =>
            value
                ? new Date(Number(value)).toLocaleString("tr-TR", {
                      day: "2-digit",
                      month: "short",
                      hour: "2-digit",
                      minute: "2-digit",
                  })
                : "—";

        const level = (color, label, value, extra) => `
            <div class="peek-level">
                <i style="background: var(--${color})"></i>
                <em>${label}</em>
                <b>${escapeHtml(price(value, digits))}</b>
                ${extra ? `<span>${extra}</span>` : ""}
            </div>
        `;

        const fact = (label, value) => `
            <div class="jd-fact">
                <small>${escapeHtml(label)}</small>
                <b>${value}</b>
            </div>
        `;

        const hasZone = entry.entry_low && entry.entry_high;

        const zone = hasZone
            ? `${price(entry.entry_low, digits)} – ` +
              `${price(entry.entry_high, digits)}`
            : null;

        const mid = hasZone
            ? (entry.entry_low + entry.entry_high) / 2
            : entry.price;

        const gap = (value) =>
            mid
                ? percent(((value - mid) / mid) * 100 * (up ? 1 : -1))
                : "";

        const outcome =
            OUTCOME_LABELS[entry.status] || OUTCOME_LABELS.open;

        const exit = entry.outcome_price || 0;

        const gain =
            exit && mid
                ? ((exit - mid) / mid) * 100 * (up ? 1 : -1)
                : null;

        const reason =
            OUTCOME_REASONS[entry.outcome_reason || ""] ||
            (entry.status === "open"
                ? "Tahmin açık; sonuç henüz ölçülmedi."
                : "");

        const card = document.createElement("div");

        card.className = "journal-detail";

        card.innerHTML = `
            <div class="jd-top">
                <strong>${escapeHtml(
                    entry.base_asset || entry.symbol
                )} · ${escapeHtml(entry.horizon_title || "")}</strong>
                <span class="pill ${outcome[1]}">
                    ${SCORE_MARK[entry.status] || ""}
                    ${escapeHtml(outcome[0])}
                </span>
            </div>

            <div class="jd-facts">
                ${fact(
                    "Yön",
                    up ? "yukarı ↑" : "aşağı ↓"
                )}
                ${fact(
                    "Vade",
                    escapeHtml(
                        (entry.horizon_title || "—") +
                            (entry.interval
                                ? " · " + entry.interval
                                : "")
                    )
                )}
                ${fact("Üretildi", escapeHtml(stamp(entry.created_at)))}
                ${fact(
                    "Vade sonu",
                    escapeHtml(stamp(entry.deadline))
                )}
                ${fact(
                    "Sonuçlandı",
                    escapeHtml(
                        entry.resolved_at
                            ? stamp(entry.resolved_at)
                            : "—"
                    )
                )}
                ${fact(
                    "Sürdü",
                    entry.resolved_at && entry.created_at
                        ? escapeHtml(
                              heldFor(
                                  entry.resolved_at - entry.created_at
                              )
                          )
                        : "—"
                )}
            </div>

            ${
                zone
                    ? `<div class="peek-level">
                           <i style="background: var(--blue)"></i>
                           <em>Giriş bölgesi</em>
                           <b>${escapeHtml(zone)}</b>
                       </div>`
                    : level("blue", "Sinyal fiyatı", entry.price)
            }

            ${level(
                up ? "green" : "red",
                "Hedef",
                entry.target,
                gap(entry.target)
            )}

            ${level(
                "amber",
                "Stop (geçersizleme)",
                entry.invalidation,
                gap(entry.invalidation)
            )}

            ${
                exit
                    ? level("muted", "Çıkış", exit, gap(exit))
                    : ""
            }

            ${
                reason
                    ? `<div class="jd-reason">
                           <small>Sonuç nedeni</small>
                           <span>${escapeHtml(reason)}</span>
                       </div>`
                    : ""
            }

            ${
                entry.outcome_unproven
                    ? `<div class="jd-reason warn">
                           <small>⚠︎ Doğrulanamadı</small>
                           <span>Bu sonuç eldeki mum verisiyle
                           kanıtlanamıyor.</span>
                       </div>`
                    : ""
            }

            <div class="jd-reason">
                <small>Getiri varsayımı</small>
                <span>
                    ${
                        gain === null
                            ? "Çıkış fiyatı yok; getiri ölçülemedi."
                            : `Giriş bölgesinin <b>ortasından</b>
                               (${escapeHtml(
                                   price(mid, digits)
                               )}) girip
                               ${escapeHtml(
                                   price(exit, digits)
                               )} fiyatından
                               çıkılsaydı: <b class="${
                                   gain >= 0 ? "up" : "down"
                               }">${escapeHtml(percent(gain))}</b>.
                               ${
                                   up
                                       ? ""
                                       : "Düşüş senaryosu: artı getiri " +
                                         "fiyatın düştüğü anlamına " +
                                         "gelir, spot alım kazancı " +
                                         "değildir. "
                               }
                               Komisyon, kayma ve fonlama
                               <b>dahil değildir</b>; bölgeye temas
                               etmek bu fiyattan işlem gerçekleştiğini
                               kanıtlamaz.`
                    }
                </span>
            </div>

            <div class="jd-reason">
                <small>İşlem yapılabilirlik</small>
                <span>
                    ${
                        entry.entry_low
                            ? enterable(entry)
                                ? "Fiyat giriş bölgesine değdi."
                                : "Fiyat giriş bölgesine <b>hiç " +
                                  "uğramadı</b>: tahmin doğru olsa " +
                                  "bile bu işleme girilemezdi."
                            : "Bu kayıtta giriş bölgesi yok (eski " +
                              "kayıt biçimi)."
                    }
                </span>
            </div>

            <div class="jd-note">
                Kural kararı:
                <b>${escapeHtml(entry.rule_action || "—")}</b> ·
                tahmin %${Math.round(entry.probability || 0)} ·
                güven puanı ${Math.round(entry.confidence || 0)}
            </div>

            <button type="button" class="jd-open"
                    data-open="${escapeHtml(entry.symbol)}">
                Grafikte gör →
            </button>
        `;

        /* "Nerede olduğunu görmek" karnenin eksik yarısıydı: sayı
           tek başına doğrulanamaz, kullanıcı borsanın grafiğinde
           hangi aralığa bakacağını bilmeli. */
        const jump = card.querySelector("[data-open]");

        if (jump) {
            jump.addEventListener("click", (event) => {
                event.stopPropagation();

                state.focus.trace = true;
                openFocus(jump.dataset.open);
            });
        }

        anchor.insertAdjacentElement("afterend", card);
    }

    // ----------------------------------------------------------
    // Çizim
    // ----------------------------------------------------------

    /* Kayıt listesi kartı.

       Liste artık katlanabilir bölümlerin **üstünde**: karne bir
       oran değil, tek tek doğrulanabilir kayıtlar olmalı ve
       kayıtlara ulaşmak için altı bölüm geçmek gerekmemeli. */
    function recordListCard(shown, listed, status) {
        return `
            <div class="card">
                <div class="card-title">
                    <span>Kayıtlar</span>
                    <span class="faint">${
                        status === "all"
                            ? `son ${shown.length}/${listed.length}`
                            : `${listed.length} kayıt süzüldü`
                    }</span>
                </div>

                ${
                    status !== "all"
                        ? `<div class="filter-chip">
                               <span>
                                   ${SCORE_MARK[status] || "⏳"}
                                   ${
                                       status === "pending"
                                           ? "Yalnızca <b>doğrulama " +
                                             "bekleyen</b> kayıtlar"
                                           : "Yalnızca <b>" +
                                             escapeHtml(
                                                 (OUTCOME_TONE[status] ||
                                                     [])[1] || status
                                             ) +
                                             "</b> olan tahminlerin " +
                                             "kayıtları"
                                   }
                               </span>
                               <button type="button" id="score-unfilter">
                                   Temizle ✕
                               </button>
                           </div>`
                        : ""
                }

                ${
                    shown.length
                        ? shown.map(journalRow).join("")
                        : '<div class="faint">Bu kapsamda kayıt yok.</div>'
                }
            </div>
        `;
    }

    /* Üç vade gölge hesapta yan yana (sahibin onayı 2026-12-30).
       Aynı defter, aynı başlangıç parası, aynı komisyon ve kayma; tek
       fark vadedir. Bu yalnız karşılaştırmadır: kağıt hesabın vadesi
       (PAPER_HORIZON) ve Trader ayarları değişmez, Trader'a aday gitmez. */
    function horizonCompareCard() {
        if (!SBApi.paperCompare) return "";

        let cmp = null;
        try {
            cmp = SBApi.paperCompare(SBApi.journalEntries() || []);
        } catch (_) {
            cmp = null;
        }
        if (!cmp) return "";

        const names = {short: "Kısa", medium: "Orta", long: "Uzun"};
        const signedPct = (value) =>
            (value >= 0 ? "+" : "−") + "%" + Math.abs(value).toFixed(2);

        const rows = cmp.order
            .map((key) => {
                const r = cmp.horizons[key];
                const rate =
                    r.win_rate === null || r.win_rate === undefined
                        ? "—"
                        : "%" + Math.round(r.win_rate) +
                          " (%" + Math.round(r.win_low) + "–" +
                          Math.round(r.win_high) + ")";
                const tone =
                    r.expectancy && r.expectancy.sign_clear
                        ? r.expectancy.average > 0 ? "up" : "down"
                        : "";

                return `
                    <tr>
                        <th>${names[key] || escapeHtml(key)}${
                            key === cmp.current ? " ·" : ""
                        }</th>
                        <td>${r.closed_count}</td>
                        <td>${rate}</td>
                        <td class="${tone}">${
                            r.closed_count ? signedPct(r.return_percent) : "—"
                        }</td>
                        <td>${
                            r.closed_count
                                ? "%" + r.max_drawdown_percent.toFixed(1)
                                : "—"
                        }</td>
                    </tr>`;
            })
            .join("");

        return `
            <details class="card score-more" id="horizon-compare">
                <summary>Üç vade gölge hesapta</summary>
                <div class="score-more-body">
                    <p class="faint">
                        Aynı sinyaller, aynı başlangıç parası, komisyon
                        %${(cmp.fee_rate * 100).toFixed(2)} ve kayma
                        %${(cmp.slippage * 100).toFixed(2)}; tek fark vadedir.
                        Yalnız karşılaştırmadır: hesap ayarı ve Trader
                        değişmez. Nokta (·) şu anki ayardır.
                    </p>
                    <table class="cmp-table">
                        <tr><th>Vade</th><th>İşlem</th><th>Kazandıran</th>
                            <th>Getiri</th><th>En derin düşüş</th></tr>
                        ${rows}
                    </table>
                    <p class="faint">
                        Kazandıranın yanındaki aralık Wilson %95 aralığıdır;
                        işlem az ise geniş çıkar. Yatırım tavsiyesi değildir.
                    </p>
                </div>
            </details>
        `;
    }

    function renderScore() {
        const panel = $("score-panel");

        if (!panel || !SBApi) return;

        /* Kaydırma konumu korunur.

           Ekran süzgeç değişiminde, yenilemede ve arka plan
           ölçümü bir kaydı kapattığında baştan çiziliyor.
           Konumu tutmazsak kullanıcı listenin ortasındayken
           ekran başa fırlıyor — telefonda bu, okunan yerin
           kaybolması demek. */
        const holder = document.scrollingElement || document.body;
        const keep = holder.scrollTop;

        const restore = () => {
            if (keep && holder.scrollTop !== keep) {
                holder.scrollTop = keep;
            }
        };

        /* Defter **bir kez** okunur. Bütün kartlar, grafikler ve
           listeler bu tek anlık görüntüden ve aynı süzgeçten
           çıkar; ekranda iki farklı cevap olamaz. */
        const all = SBApi.journalEntries() || [];


        if (!all.length) {
            panel.innerHTML =
                '<div class="empty">Henüz kayıt yok. Bir coin açın; ' +
                "üretilen her tahmin deftere yazılır.</div>";
            return;
        }

        const entries = scoreSubset(all);


        state.score.snapshot = entries;

        const stats = SBApi.journalStatsOf(entries) || {};
        const signals = stats.signals || {};

        const groups = {};
        const pendingIds = {};

        (SBApi.journalGroups ? SBApi.journalGroups(entries) : []).forEach(
            (group) => {
                (group.ids || []).forEach((id) => {
                    groups[id] = group.status;

                    if (
                        group.status !== "open" &&
                        group.verification &&
                        group.verification !== "verified"
                    ) {
                        pendingIds[id] = group.verification;
                    }
                });
            }
        );

        /* Liste, durum süzgecine göre daralır. Süzgeç **tahmin**
           düzeyindedir: sayaçlar tahmin sayıyor, o yüzden
           dokunulan sayacın kümesi kayıt düzeyine de aynı
           tanımla iner. */
        const status = state.score.status;

        /* "bekliyor": doğrulanmamış kayıtlar.

           Bu bir sonuç değil bir **doğrulama durumu**; o yüzden
           tuttu/tutmadı sayaçlarının yanına değil, uyarının
           içine konuldu. Kayıtlar silinmediği için buradan
           erişilebilir kalmalı. */
        const listed = entries.filter((entry) => {
            if (status === "all") return true;

            if (status === "pending") {
                return (
                    pendingIds[entry.id] === "legacy" ||
                    pendingIds[entry.id] === "unproven"
                );
            }

            return groups[entry.id] === status;
        });

        listed.sort((a, b) => b.created_at - a.created_at);

        const shown = listed.slice(0, 20);

        const horizonRows = Object.keys(stats.horizons || {})
            .map((key) => {
                const row = stats.horizons[key];

                return `
                    <div class="stat">
                        <small>${escapeHtml(
                            HORIZON_TITLES[key] || key
                        )}</small>
                        <strong class="${
                            row.hit_rate === null
                                ? ""
                                : row.hit_rate >= 50
                                ? "up"
                                : "down"
                        }">
                            ${
                                row.hit_rate === null
                                    ? "—"
                                    : row.hit_rate.toFixed(0) + "%"
                            }
                        </strong>
                        <small class="faint">${row.closed} kayıt</small>
                    </div>
                `;
            })
            .join("");

        const buckets = Object.keys(stats.buckets || {}).sort();

        /* Olasılık kalibrasyonu: bot "%76" dediğinde gerçekten
           76'sı mı tutuyor? Nokta botun dediği çubuğun
           sağındaysa mütevazı, solundaysa fazla iddialı. */
        const bucketRows = buckets.length
            ? buckets
                  .map((key) => {
                      const bucket = stats.buckets[key];

                      const low = clampPercent(bucket.low);
                      const high = clampPercent(bucket.high);

                      return `
                        <div class="cal-row">
                            <em>%${escapeHtml(key.replace("-", "–"))}</em>
                            <span class="cal-track">
                                <i class="cal-band"
                                   style="left:${low}%;width:${Math.max(
                          1,
                          high - low
                      )}%"></i>
                                <i class="cal-said"
                                   style="left:${clampPercent(
                                       bucket.predicted
                                   )}%"
                                   title="botun dediği %${bucket.predicted.toFixed(
                                       0
                                   )}"></i>
                                <i class="cal-dot ${
                                    VERDICT_CLASS[bucket.verdict] || ""
                                }"
                                   style="left:${clampPercent(
                                       bucket.realized
                                   )}%"
                                   title="gerçekleşen %${bucket.realized.toFixed(
                                       0
                                   )}"></i>
                            </span>
                            <s>${bucket.closed}</s>
                        </div>
                      `;
                  })
                  .join("") +
              `
                <div class="cal-scale">
                    <span>%0</span><span>%50</span><span>%100</span>
                </div>
                <div class="cal-key">
                    <span><i class="d"></i>gerçekleşen</span>
                    <span><i class="b"></i>gerçek oran aralığı</span>
                    <span><i class="s"></i>botun dediği</span>
                </div>
                ${calibrationNote(stats.buckets, buckets)}
              `
            : '<div class="faint">Kalibrasyon için henüz kapanmış ' +
              "kayıt yok.</div>";

        const filtering =
            state.score.horizon !== "all" ||
            state.score.scope !== "all" ||
            state.score.status !== "all" ||
            !!state.score.symbol;

        /* Sıra: kapsam → bugünkü kart → toplam kart → vade →
           liste. Uzun anlatımlar ve ikinci gösterimler aşağıda
           katlı.

           Eskiden vade ve kapsam tek kartta, kartların altında
           duruyordu; kullanıcı önce sayıyı görüyor, o sayının
           hangi kapsamdan çıktığını sonra öğreniyordu. */
        panel.innerHTML = `
            <!-- Kapsam **kompakt**: yalnızca şerit ve gerekirse
                 "Temizle". Başlık ve açıklama satırı kartları bir
                 ekran aşağı itiyordu; anlatım ölçüm bölümünde
                 zaten yazılı. -->
            <div class="score-scope">
                ${scoreSegment("scope", SCORE_SCOPES, state.score.scope)}

                ${
                    filtering
                        ? `<button type="button"
                               class="pill neutral"
                               id="score-reset">Temizle</button>`
                        : ""
                }

            </div>

            ${
                state.score.symbol
                    ? `<div class="filter-chip coin-chip">
                               <span>
                                   Yalnızca
                                   <b>${escapeHtml(
                                       state.score.symbol.replace(
                                           "USDT",
                                           ""
                                       )
                                   )}</b>
                                   kayıtları
                               </span>
                           <button type="button" id="score-allcoins">
                               Tüm coinler ✕
                           </button>
                       </div>`
                    : ""
            }

            ${todayCard(entries)}
            <div class="stats-only">${totalCard(stats, signals)}</div>

            <div class="card score-filters">
                <div class="card-title">
                    <span>Vade</span>
                </div>

                ${scoreSegment(
                    "horizon",
                    SCORE_HORIZONS,
                    state.score.horizon
                )}

                ${unitNote(state.score.horizon)}
            </div>

            ${unprovenNote(stats)}

            <div class="records-only">${recordListCard(shown, listed, status)}</div>
            <div class="stats-only">

            ${expectancyCard(stats, signals)}

            <details class="card score-more">
                <summary>
                    <span>Sonuç dağılımı · zaman şeridi</span>
                    <em class="sum-value">${signals.closed || 0}</em>
                </summary>
                <div class="score-more-body">
                    <p class="faint">
                        Üstteki oranla aynı küme: <b>doğrulanmış
                        tahminler</b>. Halka ile çubuk aynı şeyi
                        söyler; biri ana akışta, biri burada.
                    </p>
                    ${outcomeDonut(signals)}
                    ${outcomeTimeline(stats.timeline)}
                </div>
            </details>

            <details class="card score-more">
                <summary>Vadeye göre · kayıt başına</summary>
                <div class="score-more-body">
                    <div class="grid-3">${horizonRows}</div>
                    <p class="faint">
                        Bu tablo <b>kayıt</b> sayar, tahmin değil:
                        her vade kendi hedefine göre ölçülür. Üstteki
                        oranlar tahmin sayar, bu yüzden sayılar
                        birbirini tutmaz.
                    </p>
                </div>
            </details>

            <details class="card score-more">
                <summary>Olasılık kalibrasyonu</summary>
                <div class="score-more-body">
                    <p class="faint">
                        Bot “%76” dediğinde gerçekten 76'sı mı
                        tutuyor? Kova birimi <b>kayıttır</b>;
                        olasılığı söyleyen kayıttır.
                    </p>
                    ${bucketRows}
                </div>
            </details>

            ${horizonCompareCard()}

            ${methodNote(stats, signals, entries)}</div>

            <div class="card">
                <p class="faint build-line" id="score-build">—</p>

                <details class="score-more danger-zone">
                    <summary>Defter bakımı</summary>
                    <div class="score-more-body">
                        <p class="faint">
                            Defter silinirse ölçülmüş bütün geçmiş
                            gider ve isabet oranı sıfırdan başlar.
                            Geri alınamaz.
                        </p>
                        <button type="button" class="danger-button"
                                id="score-clear">
                            Defteri sil
                        </button>
                    </div>
                </details>
            </div>
        `;

        renderBuildLine();
        bindScoreControls();
        bindJournalRows();
        restore();
    }

    /* Süzgeç değişimi: durum yazılır, ekran baştan çizilir.
       Kaydırma konumunu renderScore'un kendisi koruyor. */
    function updateScore(changes) {
        Object.assign(state.score, changes);
        writeScoreFilters();
        renderScore();
    }

    function bindScoreControls() {
        document.querySelectorAll("[data-seg]").forEach((group) => {
            const name = group.dataset.seg;

            group.querySelectorAll("[data-seg-key]").forEach((button) => {
                button.addEventListener("click", () => {
                    updateScore({ [name]: button.dataset.segKey });
                });
            });
        });

        document.querySelectorAll("[data-status]").forEach((button) => {
            button.addEventListener("click", () => {
                const next = button.dataset.status;
                document.querySelector('[data-ledger="records"]')?.click();

                // Aynı sayaca ikinci dokunuş süzgeci kaldırır.
                updateScore({
                    status: state.score.status === next ? "all" : next,
                });
            });
        });

        const reset = $("score-reset");

        if (reset) {
            reset.addEventListener("click", () =>
                updateScore({
                    horizon: "all",
                    scope: "all",
                    status: "all",
                    symbol: "",
                })
            );
        }

        const pendingButton = $("score-show-pending");

        if (pendingButton) {
            pendingButton.addEventListener("click", () =>
                updateScore({ status: "pending" })
            );
        }

        const allCoins = $("score-allcoins");

        if (allCoins) {
            allCoins.addEventListener("click", () =>
                updateScore({ symbol: "" })
            );
        }

        const unfilter = $("score-unfilter");

        if (unfilter) {
            unfilter.addEventListener("click", () =>
                updateScore({ status: "all" })
            );
        }

        /* Silme ikincil menüde ve **açık onay** istiyor: ana
           listede duran tek dokunuşluk bir düğme, telefonda
           kazayla basılan bir düğmedir. */
        const clear = $("score-clear");

        if (clear) {
            clear.addEventListener("click", () => {
                const ok = window.confirm(
                    "Sinyal defteri ve eski kağıt hesap arşivi silinecek.\n\n" +
                        "Ölçülmüş bütün tahmin geçmişi gider ve " +
                        "isabet oranı sıfırdan başlar. Bu işlem " +
                        "geri alınamaz.\n\nSilinsin mi?"
                );

                if (!ok) return;

                SBApi.clearJournal();
                try { localStorage.removeItem("ek.paper.archive.v1"); } catch (_) {}
                $("paper-panel").textContent = "";
                renderScore();
                toast("Sinyal defteri silindi");
            });
        }
    }

    /* Sürüm satırı: ekrandaki sayıların **hangi yapıdan**
       geldiği doğrulanabilir olmalı.

       Telefondaki uygulama ile depodaki kod birbirinden
       ayrılabiliyor (APK eski kalır, tarayıcı önbelleği eski
       dosyayı tutar) ve ekranda bunu söyleyen hiçbir şey yoktu:
       düzeltilmiş bir hata cihazda düzelmemiş görünüyordu.
       Artık sürüm, yapı damgası ve motorun nereden yüklendiği
       yazılı. */
    function renderBuildLine() {
        const line = $("score-build");

        if (!line) return;

        const build = window.SBBuild || {};

        const where = window.SignalBotNative
            ? "uygulama (APK)"
            : location.protocol === "file:"
            ? "yerel dosya"
            : "tarayıcı";

        line.textContent =
            "Sürüm " +
            (build.version || "?") +
            " · yapı " +
            (build.stamp || "kaynak") +
            " · " +
            where;
    }

    /* Defter satırı: "tuttu" demek yetmez, sağlaması da olmalı.

       Giriş bölgesi ile çıkış fiyatı yan yana duruyor ve aradaki
       getiri hesaplanıyor — kullanıcı isterse borsanın
       grafiğinden aynı iki fiyata bakıp kaydı kendi sağlayabilir. */
    function journalRow(entry) {
        const outcome =
            OUTCOME_LABELS[entry.status] || OUTCOME_LABELS.open;

        const up = entry.direction === "up";

        const hasZone = entry.entry_low && entry.entry_high;

        /* Giriş bölgesi olmayan eski kayıtlar da sağlamasız
           kalmasın: bölge, kayıt biçimine sonradan eklendi. */
        const zone = hasZone
            ? `${price(entry.entry_low)} – ${price(entry.entry_high)}`
            : entry.price
            ? price(entry.price)
            : null;

        const zoneLabel = hasZone ? "giriş" : "sinyal";

        // Getiri giriş bölgesinin ortasından ölçülür: bölgenin
        // en iyi ucundan ölçmek karneyi kendi lehine çevirirdi.
        const mid = hasZone
            ? (entry.entry_low + entry.entry_high) / 2
            : entry.price;

        const exit = entry.outcome_price || 0;

        let profit = "";

        if (exit && mid) {
            const change = ((exit - mid) / mid) * 100 * (up ? 1 : -1);

            profit =
                ` <b class="${change >= 0 ? "up" : "down"}">` +
                `${percent(change)}</b>`;
        }

        const span =
            exit && entry.resolved_at && entry.created_at
                ? ` · ${heldFor(entry.resolved_at - entry.created_at)}`
                : "";

        const line = exit
            ? `çıkış ${price(exit)}${profit}${span}`
            : `hedef ${price(entry.target)}`;

        return `
            <div class="driver journal-row" data-entry="${escapeHtml(
                entry.id
            )}" role="button" tabindex="0">
                <span class="pill ${outcome[1]}">
                    <i aria-hidden="true">${
                        SCORE_MARK[entry.status] || ""
                    }</i>
                    ${escapeHtml(outcome[0])}
                </span>
                <span>
                    <strong class="journal-asset">${coinLogo(entry.base_asset,24)}${escapeHtml(entry.base_asset)}</strong>
                    <span class="faint">
                        — ${escapeHtml(entry.horizon_title || "")},
                        ${up ? "yukarı" : "aşağı"},
                        tahmin %${Math.round(entry.probability || 0)},
                        ${timeAgo(entry.created_at)}
                        ${
                            entry.outcome_unproven
                                ? " · <b>⚠︎ doğrulanamadı</b>"
                                : ""
                        }
                    </span>

                    <span class="journal-levels">
                        ${
                            zone
                                ? `<span>${zoneLabel} <b>${zone}</b></span>`
                                : ""
                        }
                        <span>${line}</span>
                    </span>
                </span>
            </div>
        `;
    }

    // ----------------------------------------------------------
    // Ayarlar
    // ----------------------------------------------------------

    async function renderSettings() {
        refreshTrades();
        try {
            state.health = await api("/api/health");
        } catch (error) {
            $("settings-connection").innerHTML =
                `<div class="error">${escapeHtml(error.message)}</div>`;
            return;
        }

        const health = state.health;
        const scanner = health.scanner || {};

        $("settings-connection").innerHTML = `
            <div class="stat">
                <small>Binance uç noktası</small>
                <strong style="font-size:12px">
                    ${escapeHtml(
                        (health.binance.base_url || "—").replace(
                            "https://",
                            ""
                        )
                    )}
                </strong>
            </div>
            <div class="stat">
                <small>Son başarılı veri</small>
                <strong style="font-size:12px">
                    ${timeAgo(health.binance.last_success_at) || "—"}
                </strong>
            </div>
            <div class="stat">
                <small>Tarayıcı</small>
                <strong style="font-size:12px">
                    ${scanner.running ? "çalışıyor" : "kapalı"}
                </strong>
            </div>
            <div class="stat">
                <small>İzlenen coin</small>
                <strong style="font-size:12px">
                    ${(scanner.watchlist || []).length}
                </strong>
            </div>
        `;

        renderAppSettings();

        $("settings-horizons").innerHTML = Object.entries(health.horizons)
            .map(
                ([, horizon]) =>
                    `<div>• ${escapeHtml(horizon.title)}: ${escapeHtml(
                        horizon.interval
                    )} mum × ${horizon.horizon}</div>`
            )
            .join("");

        updateNotifyButton();
    }

    // Uygulama içinde çalışırken arka plan taraması ayarı görünür.
    function renderAppSettings() {
        const holder = $("settings-app");

        if (!holder) return;

        const native = window.SignalBotNative;

        const pwaNote = $("settings-pwa-note");
        const browserActions = $("settings-browser-actions");

        // Uygulama içinde tarayıcıya özgü seçenekler anlamsız.
        if (pwaNote) pwaNote.hidden = Boolean(native);

        // Bildirim uygulama içinde de çalışır: native köprüden
        // geçer. Düğme her iki modda da görünür.
        if (browserActions) {
            const notify = $("settings-notify");

            if (notify) notify.style.display = "";
        }

        if (!native) {
            holder.innerHTML = `
                <button class="stat" id="theme-toggle" style="width:100%">
                    <small>Tema</small>
                    <strong>${
                        currentTheme() === "dark" ? "Koyu" : "Açık"
                    }</strong>
                </button>

                <div class="note" style="margin-top:10px">
                    Tarayıcı modunda çalışıyor. Arka planda tarama ve
                    telefon bildirimi için uygulamayı (APK) kurun.
                </div>
            `;

            bindThemeToggle();
            return;
        }

        // Köprüdeki her yöntem her sürümde bulunmayabilir;
        // eksikse ayar gizlenir, uygulama çökmez.
        const ask = (name, fallback) => {
            try {
                return native[name] ? native[name]() : fallback;
            } catch (error) {
                return fallback;
            }
        };

        const enabled = ask("isBackgroundScanEnabled", true);
        const watching = ask("isForegroundWatchEnabled", false);
        const battery = ask("isBatteryUnrestricted", true);

        const hasWatch = typeof native.setForegroundWatch === "function";

        holder.innerHTML = `
            <button class="stat" id="theme-toggle" style="width:100%">
                <small>Tema</small>
                <strong>${
                    currentTheme() === "dark" ? "Koyu" : "Açık"
                }</strong>
            </button>

            <button class="stat" id="scan-toggle" style="width:100%">
                <small>Kapalıyken tarama</small>
                <strong class="${enabled ? "up" : "muted"}">
                    ${enabled ? "Açık" : "Kapalı"}
                </strong>
            </button>

            <div class="faint" style="margin-top:8px">
                Uygulama kapalıyken izlenen coinler yaklaşık 15
                dakikada bir kontrol edilir; hedefe ulaşma ve sert
                hareketlerde bildirim gelir.
            </div>

            ${
                hasWatch
                    ? `
                <button class="stat" id="watch-toggle"
                    style="width:100%; margin-top:10px">
                    <small>Sürekli izleme</small>
                    <strong class="${watching ? "up" : "muted"}">
                        ${watching ? "Açık" : "Kapalı"}
                    </strong>
                </button>

                <div class="faint" style="margin-top:8px">
                    İki dakikada bir tarar ve uygulama tamamen
                    kapalıyken de çalışmayı sürdürür. Android bunu
                    yalnızca kalıcı bir bildirimle birlikte veriyor:
                    açarsanız bildirim çubuğunda sabit bir satır
                    durur ve pil tüketimi artar.
                </div>
            `
                    : ""
            }

            ${notifyRulesHtml()}

            ${
                battery
                    ? ""
                    : `
                <button class="stat" id="battery-fix"
                    style="width:100%; margin-top:10px">
                    <small>Pil kısıtlaması</small>
                    <strong class="down">Kapalıyken durdurulabilir</strong>
                </button>

                <div class="faint" style="margin-top:8px">
                    Telefon bu uygulamayı pil için durdurabilir;
                    o zaman kapalıyken tarama çalışmaz. Dokunup
                    "kısıtlama yok" seçin. Xiaomi/Redmi'de ayrıca
                    uygulama bilgisi ekranından "Otomatik başlatma"
                    açılmalıdır.
                </div>
            `
            }
        `;

        bindThemeToggle();

        $("scan-toggle").addEventListener("click", () => {
            try {
                native.setBackgroundScan(!enabled);
                toast(
                    enabled
                        ? "Kapalıyken tarama kapatıldı"
                        : "Kapalıyken tarama açıldı"
                );
                renderAppSettings();
            } catch (error) {
                toast("Ayar değiştirilemedi");
            }
        });

        const watch = $("watch-toggle");

        if (watch) {
            watch.addEventListener("click", () => {
                try {
                    native.setForegroundWatch(!watching);
                    toast(
                        watching
                            ? "Sürekli izleme kapatıldı"
                            : "Sürekli izleme açıldı"
                    );
                    renderAppSettings();
                } catch (error) {
                    toast("Ayar değiştirilemedi");
                }
            });
        }

        bindNotifyRules();

        const fix = $("battery-fix");

        if (fix) {
            fix.addEventListener("click", () => {
                try {
                    native.openBatterySettings();
                } catch (error) {
                    toast("Ayar ekranı açılamadı");
                }
            });
        }
    }

    /* Bildirim kısıtları.

       Sürekli izleme açıkken bot iki dakikada bir tarıyor;
       hareketli bir günde bu, gece üçte arka arkaya bildirim
       demek. Kullanıcı bir noktadan sonra bildirimleri tamamen
       kapatıyor — kapatılan bildirim, hiç olmayan bildirimdir.

       Kısıtlar yalnızca telefonun ses çıkarmasını engeller;
       uyarı listede yine görünür. */
    function clockLabel(minutes) {
        const total = ((minutes % 1440) + 1440) % 1440;
        const iki = (value) => String(value).padStart(2, "0");

        return `${iki(Math.floor(total / 60))}:${iki(total % 60)}`;
    }

    function notifyRulesHtml() {
        const rules = state.notifyRules;

        const anahtar = (on) =>
            `<span class="switch ${on ? "" : "off"}"></span>`;

        return `
            <div class="settings-group">
                <div class="settings-title">Bildirim kısıtları</div>

                <button class="setting-row" id="quiet-toggle">
                    <span>
                        <strong>Sessiz saatler</strong>
                        <small>Bu aralıkta bildirim gelmez</small>
                    </span>
                    ${anahtar(rules.quiet_enabled)}
                </button>

                ${
                    rules.quiet_enabled
                        ? `
                    <div class="hours">
                        <button class="hour" id="quiet-start">
                            ${clockLabel(rules.quiet_start)}
                        </button>
                        <span class="hour-dash">—</span>
                        <button class="hour" id="quiet-end">
                            ${clockLabel(rules.quiet_end)}
                        </button>
                    </div>

                    <div class="faint" style="padding: 0 2px 10px">
                        Geçersizleme bildirimi bu aralıkta da gelir:
                        senaryonun bozulması beklemez.
                    </div>
                `
                        : ""
                }

                <button class="setting-row" id="cooldown-toggle">
                    <span>
                        <strong>Coin başına ara</strong>
                        <small>
                            Aynı coin için en az
                            ${rules.cooldown_minutes} dakika
                        </small>
                    </span>
                    ${anahtar(rules.cooldown_enabled)}
                </button>

                <button class="setting-row" id="favorites-toggle">
                    <span>
                        <strong>Yalnızca favoriler</strong>
                        <small>
                            ${
                                rules.favorites_only
                                    ? "Favori olmayan coinler susar"
                                    : "Tüm açık sinyaller bildiriliyor"
                            }
                        </small>
                    </span>
                    ${anahtar(rules.favorites_only)}
                </button>
            </div>
        `;
    }

    function bindNotifyRules() {
        const rules = state.notifyRules;

        const flip = (id, key) => {
            const node = $(id);

            if (!node) return;

            node.addEventListener("click", () => {
                rules[key] = !rules[key];
                writeNotifyRules();
                renderAppSettings();
            });
        };

        flip("quiet-toggle", "quiet_enabled");
        flip("cooldown-toggle", "cooldown_enabled");
        flip("favorites-toggle", "favorites_only");

        // Saat düğmeleri yarım saatlik adımlarla ilerler:
        // ayrı bir seçici ekranı açmaya değmez.
        const step = (id, key) => {
            const node = $(id);

            if (!node) return;

            node.addEventListener("click", () => {
                rules[key] = (rules[key] + 30) % 1440;
                writeNotifyRules();
                renderAppSettings();
            });
        };

        step("quiet-start", "quiet_start");
        step("quiet-end", "quiet_end");
    }

    function bindThemeToggle() {
        const button = $("theme-toggle");

        if (button) {
            button.addEventListener("click", toggleTheme);
        }
    }

    // ----------------------------------------------------------
    // Arama
    // ----------------------------------------------------------

    let searchTimer = null;

    async function runSearch(query) {
        try {
            const data = await api(
                `/api/search?q=${encodeURIComponent(query)}`
            );

            $("search-results").innerHTML = data.results.length
                ? data.results
                      .map(
                          (item) => `
                            <button class="row" data-symbol="${item.symbol}">
                                ${coinLogo(item.base_asset,30)}
                                <span class="row-main">
                                    <span class="row-symbol">
                                        ${escapeHtml(item.base_asset)}
                                        <span class="quote">/USDT</span>
                                    </span><small>${escapeHtml(coinName(item.base_asset))}</small>
                                </span>
                                <span class="faint">aç ›</span>
                            </button>
                        `
                      )
                      .join("")
                : '<div class="empty">Eşleşen parite yok.</div>';

            $("search-results")
                .querySelectorAll(".row")
                .forEach((row) => {
                    row.addEventListener("click", () => {
                        closeSearch();
                        openFocus(row.dataset.symbol,traderMode);
                    });
                });
        } catch (error) {
            $("search-results").innerHTML =
                `<div class="error">${escapeHtml(error.message)}</div>`;
        }
    }

    function openSearch() {
        $("search").classList.add("open");
        $("search-input").value = "";
        $("search-input").focus();
        runSearch("");
    }

    function closeSearch() {
        $("search").classList.remove("open");
    }

    // ----------------------------------------------------------
    // Başlangıç
    // ----------------------------------------------------------

    /**
     * Dokunuşun anında görülmesi.
     *
     * Kaydırılabilir bir şeridin içindeki düğmede tarayıcı,
     * hareketin kaydırma mı dokunma mı olduğunu anlayana kadar
     * "click" olayını geciktirebilir. Basılı görünüm
     * `pointerdown` ile hemen verilir; iş yine `click` ile
     * yapılır, böylece kaydırma bozulmaz.
     */
    function pressFeedback(root) {
        if (!root) return;

        root.querySelectorAll("button").forEach((button) => {
            button.addEventListener(
                "pointerdown",
                () => button.classList.add("pressed"),
                { passive: true }
            );

            ["pointerup", "pointercancel", "pointerleave"].forEach(
                (name) =>
                    button.addEventListener(
                        name,
                        () => button.classList.remove("pressed"),
                        { passive: true }
                    )
            );
        });
    }

    function bindEvents() {
        $("pulse-strip").addEventListener("click", togglePulseDetail);
        pressFeedback($("market-segment"));

        document.querySelectorAll("#tabbar button, .view-link").forEach((button) => {
            button.addEventListener("click", () => {
                /* Odak bir sekme değil, son açılan coinin ekranıdır
                   (2026-12-20); hiç coin açılmadıysa BTC açılır. */
                if (["focus","trader"].includes(button.dataset.view)) {
                    openFocus(state.lastFocus || "SOLUSDT",button.dataset.view === "trader");
                    return;
                }

                showView(button.dataset.view);
            });
        });

        document
            .querySelectorAll("#market-segment button")
            .forEach((button) => {
                button.addEventListener("click", () => {
                    state.list = button.dataset.list;

                    document
                        .querySelectorAll("#market-segment button")
                        .forEach((item) =>
                            item.classList.toggle("active", item === button)
                        );

                    renderMarketList();
                });
            });

        $("focus-close").addEventListener("click", closeFocus);

        $("focus-star").addEventListener("click", () => {
            if (state.focus.symbol) {
                toggleFavorite(state.focus.symbol);
            }
        });

        $("focus-links").addEventListener("click", () => {
            const data = state.focus.data;

            if (data) {
                window.open(data.links.tradingview, "_blank", "noopener");
            }
        });

        $("search-open").addEventListener("click", openSearch);
        $("search-close").addEventListener("click", closeSearch);

        $("search-input").addEventListener("input", (event) => {
            clearTimeout(searchTimer);

            const value = event.target.value;
            searchTimer = setTimeout(() => runSearch(value), 220);
        });

        $("notify-toggle").addEventListener("click", toggleNotifications);

        const scoreRefresh = $("score-refresh");

        if (scoreRefresh) {
            scoreRefresh.addEventListener("click", loadScore);
        }

        $("alerts-clear").addEventListener("click", async () => {
            await api("/api/alerts/clear", { method: "POST" }).catch(() => {});

            state.alerts = [];
            unread.clear();
            state.unseenAlerts = 0;

            // Temizlemek "hepsini gördüm" demektir: işaret
            // sıfırlanırsa aynı uyarılar bir daha bildirilirdi.
            state.alertsLoaded = true;
            writeSeenAlertId(state.lastAlertId);

            renderAlerts();
        });

        document.addEventListener("click", (event) => {
            const target = event.target.closest("#settings-notify");

            if (target) {
                toggleNotifications();
            }

            if (event.target.closest("#settings-refresh")) {
                if ("caches" in window) {
                    caches
                        .keys()
                        .then((keys) =>
                            Promise.all(keys.map((key) => caches.delete(key)))
                        )
                        .then(() => location.reload());
                } else {
                    location.reload();
                }
            }
        });

        document.addEventListener("keydown", (event) => {
            if (event.key === "Escape") {
                if ($("search").classList.contains("open")) {
                    closeSearch();
                } else if ($("focus").classList.contains("open")) {
                    closeFocus();
                }
            }
        });

        window.addEventListener("resize", () => {
            clearTimeout(timers.resize);
            timers.resize = setTimeout(drawChart, 180);
        });

        // Uygulama arka plandayken sorgu yapmanın anlamı yok:
        // ekran kapalıyken kimse bakmıyor ama pil ve veri
        // harcanıyor. Arka plan izlemeyi zaten native tarama
        // yapıyor. Öne gelince hemen tazelenir.
        document.addEventListener("visibilitychange", () => {
            if (document.visibilityState === "visible") {
                startBackgroundTimers();

                loadMarket();
                pollAlerts();

                if (state.focus.symbol) startFocusTimers();

                // Arka planda kapanmış olabilecek tahminler
                // uygulama öne gelir gelmez ölçülür.
                tickJournal();
            } else {
                stopBackgroundTimers();
                stopFocusTimers();
            }
        });
    }

    function startBackgroundTimers() {
        stopBackgroundTimers();

        timers.market = setInterval(loadMarket, REFRESH.market);
        timers.alerts = setInterval(pollAlerts, REFRESH.alerts);

        timers.journal = setInterval(tickJournal, REFRESH.journal);

        /* Girilebilir listesi piyasa turuna bağlı kalmasın:
           okuduğu her şey yerel (defter + önbellekteki fiyat).
           Ağ çekimi başarısız olduğunda da çizilmeli. */
        timers.enterable = setInterval(
            renderEnterable,
            REFRESH.enterable
        );
    }

    function stopBackgroundTimers() {
        clearInterval(timers.market);
        clearInterval(timers.alerts);
        clearInterval(timers.journal);
        clearInterval(timers.enterable);

        timers.market = null;
        timers.alerts = null;
        timers.journal = null;
        timers.enterable = null;
    }

    async function start() {
        applyTheme(currentTheme());

        bindEvents();
        mobileEvents();
        restorePulseDetail();
        updateNotifyButton();
        updateAlertBadge();

        await detectMode();

        if (state.mode === "local") {
            archivePaper();
            SBApi.setWatchlist([...state.favorites]);
            SBApi.startMarketStream();
            SBApi.startScanner();
        }

        loadMarket();
        pollAlerts();
        tickJournal();
        renderEnterable();

        if (state.favorites.size) {
            saveFavorites();
        }

        startBackgroundTimers();

        const inApp =
            typeof location !== "undefined" &&
            location.hostname === "signalbot.local";

        if ("serviceWorker" in navigator && !inApp) {
            navigator.serviceWorker
                .register("/sw.js")
                .catch(() => {});
        }
    }

    document.addEventListener("DOMContentLoaded", start);
})();
