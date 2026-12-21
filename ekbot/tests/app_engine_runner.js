/* Uygulama motoru koşucusu.

   Tarayıcıdaki `SBApi.coin()` yolunu Node içinde, sahte bir
   `fetch` ile çalıştırır. Amaç iki şey: paketin şekli bozulmasın
   ve **veri toplama tek dalgada** gitsin. İstekler dalgalara
   bölünürse gecikme sessizce katlanır; burada her isteğin hangi
   dalgada çıktığı sayılır. */

const fs = require("fs");
const path = require("path");
const vm = require("vm");

const ENGINE_DIR = path.join(__dirname, "..", "web", "engine");

const memoryStorage = {
    data: {},
    getItem(key) {
        return this.data[key] === undefined ? null : this.data[key];
    },
    setItem(key, value) {
        this.data[key] = String(value);
    },
    removeItem(key) {
        delete this.data[key];
    },
};

// Sahte borsa: her istek bir sonraki mikro-göreve ertelenir,
// böylece aynı anda açılan istekler aynı dalgada sayılır.
let wave = 0;
let pending = 0;
const calls = [];

function bump() {
    if (pending === 0) wave += 1;

    pending += 1;
}

function done() {
    pending -= 1;
}

const NOW = 1_700_000_000_000;

function klines(interval, limit) {
    const step = { "5m": 5, "15m": 15, "1h": 60, "4h": 240 }[interval] || 15;
    const rows = [];

    /* Son mum **oluşmakta**: gerçek borsa da böyle döner.
       Defter ölçümünün onu ayıklaması gerekir. */
    for (let index = 0; index < limit; index += 1) {
        const openTime = NOW - (limit - index - 1) * step * 60000;
        const base = 100 + Math.sin(index / 9) * 3 + index * 0.02;

        rows.push([
            openTime,
            String(base),
            String(base * 1.004),
            String(base * 0.996),
            String(base * 1.001),
            "1200",
            openTime + step * 60000 - 1,
            "120000",
            300,
            "600",
            "60000",
            "0",
        ]);
    }

    return rows;
}

function payloadFor(url) {
    if (url.indexOf("/api/v3/exchangeInfo") !== -1) {
        return {
            symbols: [
                {
                    symbol: "BTCUSDT",
                    status: "TRADING",
                    baseAsset: "BTC",
                    quoteAsset: "USDT",
                    isSpotTradingAllowed: true,
                    filters: [
                        { filterType: "PRICE_FILTER", tickSize: "0.01000000" },
                    ],
                },
                /* İnce piyasadaki bir coin: hacim eşiğinin altında.
                   Favori süzgecinin onu düşürüp düşürmediği
                   ölçülüyor. */
                {
                    symbol: "INCEUSDT",
                    status: "TRADING",
                    baseAsset: "INCE",
                    quoteAsset: "USDT",
                    isSpotTradingAllowed: true,
                    filters: [
                        { filterType: "PRICE_FILTER", tickSize: "0.00010000" },
                    ],
                },
            ],
        };
    }

    if (url.indexOf("/api/v3/time") !== -1) return { serverTime: NOW };

    if (url.indexOf("/api/v3/ticker/24hr") !== -1) {
        // Sembolsüz çağrı: borsanın tamamı.
        if (url.indexOf("symbol=") === -1) {
            return [
                {
                    symbol: "BTCUSDT",
                    lastPrice: "102.00",
                    priceChangePercent: "1.5",
                    highPrice: "104.00",
                    lowPrice: "99.00",
                    quoteVolume: "90000000",
                    volume: "900000",
                    openPrice: "100.50",
                    weightedAvgPrice: "101.00",
                    count: 90000,
                },
                {
                    symbol: "INCEUSDT",
                    lastPrice: "4.077",
                    priceChangePercent: "4.08",
                    highPrice: "4.124",
                    lowPrice: "3.909",
                    quoteVolume: "40000",
                    volume: "9800",
                    openPrice: "3.917",
                    weightedAvgPrice: "4.010",
                    count: 900,
                },
            ];
        }

        return {
            symbol: "BTCUSDT",
            lastPrice: "102.00",
            priceChangePercent: "1.5",
            highPrice: "104.00",
            lowPrice: "99.00",
            quoteVolume: "90000000",
            volume: "900000",
            openPrice: "100.50",
            weightedAvgPrice: "101.00",
            count: 90000,
        };
    }

    if (url.indexOf("/api/v3/depth") !== -1) {
        const bids = [];
        const asks = [];

        for (let index = 0; index < 100; index += 1) {
            bids.push([String(102 - index * 0.01), "12"]);
            asks.push([String(102 + index * 0.01), "10"]);
        }

        return { lastUpdateId: 1, bids: bids, asks: asks };
    }

    if (url.indexOf("/api/v3/aggTrades") !== -1) {
        const rows = [];

        for (let index = 0; index < 300; index += 1) {
            rows.push({
                a: index,
                p: String(102 + (index % 5) * 0.01),
                q: "3",
                T: NOW - index * 250,
                m: index % 3 === 0,
            });
        }

        return rows;
    }

    if (url.indexOf("/api/v3/klines") !== -1) {
        const parsed = new URL(url, "https://x");

        return klines(
            parsed.searchParams.get("interval"),
            parseInt(parsed.searchParams.get("limit"), 10) || 200
        );
    }

    return {};
}

const context = {
    console: console,
    localStorage: memoryStorage,
    setTimeout: setTimeout,
    clearTimeout: clearTimeout,
    setInterval: setInterval,
    clearInterval: clearInterval,
    Date: Date,
    Math: Math,
    JSON: JSON,
    URL: URL,
    Promise: Promise,
    AbortController: AbortController,
    fetch: function (url) {
        bump();
        calls.push({ url: String(url), wave: wave });

        const body = JSON.stringify(payloadFor(String(url)));

        return Promise.resolve().then(() => {
            done();

            return {
                ok: true,
                status: 200,
                json: () => Promise.resolve(JSON.parse(body)),
                text: () => Promise.resolve(body),
            };
        });
    },
};

vm.createContext(context);

[
    "format.js",
    "config.js",
    "clock.js",
    "indicators.js",
    "quality.js",
    "patterns.js",
    "forecast.js",
    "rules.js",
    "stream.js",
    "futures.js",
    "tape.js",
    "picks.js",
    "quotes.js",
    "timeframes.js",
    "lexicon.js",
    "translate.js",
    "journal.js",
    "links.js",
    "news.js",
    "binance.js",
    "api.js",
].forEach((name) => {
    const file = path.join(ENGINE_DIR, name);

    vm.runInContext(fs.readFileSync(file, "utf8"), context, {
        filename: file,
    });
});

/* Uyarı deposu: eskiyen düşer, tazesi kalır, uygulama yeniden
   açıldığında liste sıfırlanmaz. */
function alertStore() {
    const nowMs = context.SBBinance.exchangeNowMs();
    const hour = 3600000;

    memoryStorage.setItem(
        "signalbot.alerts",
        JSON.stringify({
            sequence: 3,
            alerts: [
                { id: 1, symbol: "AAA", created_at: nowMs - 30 * hour },
                { id: 2, symbol: "BBB", created_at: nowMs - 2 * hour },
                { id: 3, symbol: "CCC", created_at: nowMs - hour },
            ],
        })
    );

    const read = context.SBApi.alerts(0);

    return {
        symbols: read.alerts.map((alert) => alert.symbol).sort(),
        latest_id: read.latest_id,
    };
}

/* Defter ölçümü oluşmakta olan muma bakmamalı.

   Sunucu tarafı `split_klines` ile son mumu ayıklıyordu,
   uygulama tarafı ham listeyi veriyordu: aynı kayıt iki motorda
   farklı sonuçlanıyordu. Burada sağlayıcıya giden limitle
   birlikte, geri dönen son mumun gerçekten kapanmış olup
   olmadığı sınanır. */
async function journalCandles() {
    const nowMs = context.SBBinance.exchangeNowMs();

    // Defter tarafına hangi mumların verildiğini yakala.
    let verilen = null;

    const gercekEvaluate = context.SBJournal.evaluate;

    context.SBJournal.evaluate = function (fetchCandles) {
        return gercekEvaluate.call(this, async (symbol, interval, limit) => {
            const rows = await fetchCandles(symbol, interval, limit);

            verilen = rows;

            return rows;
        });
    };

    // Bir kayıt yaz: vadesi geçmiş olsun ki ölçüme girsin.
    const step = 15 * 60000;

    memoryStorage.setItem(
        "signalbot.journal",
        JSON.stringify([
            {
                id: "BTCUSDT:short:1",
                symbol: "BTCUSDT",
                base_asset: "BTC",
                horizon: "short",
                horizon_title: "Kısa vade",
                interval: "15m",
                direction: "up",
                price: 100,
                target: 104,
                invalidation: 97,
                entry_low: 0,
                entry_high: 0,
                probability: 60,
                confidence: 70,
                rule_action: "ALIM İZLENEBİLİR",
                rule_score: 70,
                created_at: nowMs - step * 40,
                deadline: nowMs + step * 40,
                status: "open",
                resolved_at: 0,
                outcome_price: 0,
                entered: false,
                notified_at: 0,
                checked_at: 0,
            },
        ])
    );

    await context.SBApi.evaluateJournal();

    context.SBJournal.evaluate = gercekEvaluate;

    // Ham liste gerçekten oluşmakta olan bir mum içeriyor mu?
    const ham = await context.SBBinance.getKlines("BTCUSDT", "15m", 50);
    const bolunmus = context.SBBinance.splitKlines(ham, nowMs);

    return {
        ham_olusan_var: !!bolunmus.forming,
        defter_mum_sayisi: verilen ? verilen.length : -1,
        defterin_son_mumu_kapandi:
            verilen && verilen.length
                ? verilen[verilen.length - 1].close_time <= nowMs
                : null,
    };
}

/* Liste mini grafiği: 24 saatlik kapanış dizisi.
   Aynı sembol iki kez istense de tek istek yapılmalı. */
async function sparkStore() {
    const before = calls.length;

    const first = await context.SBApi.spark([
        "BTCUSDT",
        "btcusdt",
        "",
    ]);

    const afterFirst = calls.length - before;

    // İkinci çağrı önbellekten gelmeli: yeni istek olmamalı.
    const second = await context.SBApi.spark(["BTCUSDT"]);

    return {
        interval: first.interval,
        points: (first.series.BTCUSDT || []).length,
        requests_first: afterFirst,
        requests_second: calls.length - before - afterFirst,
        cached_points: (second.series.BTCUSDT || []).length,
    };
}

/* Yıldızlanan ince coin listeye düşüyor mu?

   Hacim eşiği piyasa **listeleri** içindir. Favori kullanıcının
   seçimidir; ince piyasadaki bir coin yıldızlanmışsa listede
   görünmeli, "İNCE" diye işaretlenmeli ve sinyali K2 tarafından
   engellenmelidir — sessizce yok olmamalı. */
async function favoriteList() {
    context.SBApi.setWatchlist(["INCEUSDT"]);

    const snapshot = await context.SBApi.market();

    return {
        symbols: (snapshot.favorites || []).map((item) => item.symbol),
        thin: (snapshot.favorites || []).map((item) => !!item.thin),
        gainers: (snapshot.gainers || []).map((item) => item.symbol),
    };
}

context.SBApi.coin("BTCUSDT", "15m", { fast: false }).then(
    async (detail) => {
        /* Analiz istekleri burada biter.
           Mini grafik bilerek ayrı bir dalgada gider (listeyi
           bekletmemesi için), o yüzden dalga sayımına girmez. */
        const analysisCalls = calls.slice();

        const favorites = await favoriteList();
        const spark = await sparkStore();
        const defter = await journalCandles();
        const waves = {};

        analysisCalls.forEach((call) => {
            waves[call.wave] = (waves[call.wave] || 0) + 1;
        });

        process.stdout.write(
            JSON.stringify({
                ok: true,
                symbol: detail.symbol,
                has_forecast: !!detail.forecast,
                has_analysis: !!detail.analysis,
                has_rules: !!detail.rules,
                data_quality_keys: Object.keys(detail.data_quality).sort(),
                candles: detail.candles.length,
                waves: waves,
                wave_count: Object.keys(waves).length,
                requests: analysisCalls.length,
                urls: analysisCalls.map(
                    (call) => call.wave + " " + call.url.split("?")[0]
                ),
                analysis_error: detail.analysis && detail.analysis.error,
                alert_store: alertStore(),
                favorites: favorites,
                spark: spark,
                defter: defter,
                news_items: detail.news ? detail.news.items.length : -1,
            })
        );
    },
    (error) => {
        process.stdout.write(
            JSON.stringify({ ok: false, error: String(error && error.stack) })
        );
    }
);
