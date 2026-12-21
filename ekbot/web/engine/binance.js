/* Binance Global veri katmanı — market/binance.py portu.

   Uygulama içinde çalışırken istekler native köprüden geçer
   (CORS ve gzip native tarafta halledilir). Tarayıcıda ise
   doğrudan Binance'e gider. */

(function (root) {
    "use strict";

    const config = root.SBConfig;

    const fixed = root.SBFormat.fixed;
    const roundTo = root.SBFormat.roundTo;

    const NATIVE_HOST = "signalbot.local";
    const RELAY_PATH = "/__relay?url=";

    const state = {
        preferredBase: config.binanceBaseUrls[0],
        lastError: "",
        lastSuccessAt: 0,
        failures: 0,
        requests: 0,
        lastLatencyMs: 0,
    };

    const exchangeCache = {
        expiresAt: 0,
        symbols: [],
        meta: {},
    };

    function isNative() {
        return (
            typeof location !== "undefined" &&
            location.hostname === NATIVE_HOST
        );
    }

    function relayUrl(url) {
        return RELAY_PATH + encodeURIComponent(url);
    }

    function orderedBases() {
        const preferred = state.preferredBase;

        const rest = config.binanceBaseUrls.filter(
            (base) => base !== preferred
        );

        return preferred ? [preferred].concat(rest) : rest;
    }

    function buildQuery(params) {
        if (!params) return "";

        const parts = Object.keys(params)
            .filter((key) => params[key] !== undefined && params[key] !== null)
            .map(
                (key) =>
                    encodeURIComponent(key) +
                    "=" +
                    encodeURIComponent(params[key])
            );

        return parts.length ? "?" + parts.join("&") : "";
    }

    async function requestJson(path, params, timeoutMs) {
        const query = buildQuery(params);
        const bases = orderedBases();

        let lastError = null;

        for (let index = 0; index < bases.length; index += 1) {
            const base = bases[index];
            const target = base + path + query;
            const url = isNative() ? relayUrl(target) : target;

            const started = Date.now();

            try {
                const response = await fetchWithTimeout(
                    url,
                    timeoutMs || 12000
                );

                if (!response.ok) {
                    lastError = new Error(
                        "Binance yanıtı: " + response.status
                    );

                    // Hız sınırında adres değiştir.
                    if (
                        response.status === 429 ||
                        response.status === 418
                    ) {
                        continue;
                    }

                    if (response.status >= 400 && response.status < 500) {
                        throw lastError;
                    }

                    continue;
                }

                const payload = await response.json();

                state.preferredBase = base;
                state.lastSuccessAt = Date.now();
                state.lastError = "";
                state.lastLatencyMs = Date.now() - started;
                state.requests += 1;

                return payload;
            } catch (error) {
                lastError = error;
            }
        }

        state.failures += 1;
        state.lastError = lastError ? lastError.message : "bilinmiyor";

        throw new Error(
            "Binance verisine ulaşılamadı: " + path + " (" +
                state.lastError + ")"
        );
    }

    function fetchWithTimeout(url, timeoutMs) {
        if (typeof AbortController === "undefined") {
            return fetch(url);
        }

        const controller = new AbortController();

        const timer = setTimeout(
            () => controller.abort(),
            timeoutMs
        );

        return fetch(url, { signal: controller.signal }).then(
            (response) => {
                clearTimeout(timer);
                return response;
            },
            (error) => {
                clearTimeout(timer);
                throw error;
            }
        );
    }

    async function relayText(url, timeoutMs) {
        const response = await fetchWithTimeout(
            isNative() ? relayUrl(url) : url,
            timeoutMs || 12000
        );

        if (!response.ok) {
            throw new Error("Kaynak yanıtı: " + response.status);
        }

        return response.text();
    }

    // ------------------------------------------------------------
    // Sembol listesi
    // ------------------------------------------------------------

    function tickPrecision(item) {
        const filters = item.filters || [];

        for (let index = 0; index < filters.length; index += 1) {
            if (filters[index].filterType !== "PRICE_FILTER") continue;

            const tickSize = String(
                filters[index].tickSize || ""
            ).replace(/0+$/, "");

            if (tickSize.indexOf(".") !== -1) {
                return tickSize.split(".")[1].length;
            }

            return 0;
        }

        return Number(item.quotePrecision || 8);
    }

    function validSpotSymbol(item) {
        const symbol = String(item.symbol || "");
        const baseAsset = String(item.baseAsset || "");

        if (item.status !== "TRADING") return false;
        if (item.isSpotTradingAllowed === false) return false;
        if (item.quoteAsset !== "USDT") return false;
        if (config.excludedBaseAssets.indexOf(baseAsset) !== -1) return false;

        const badSuffix = config.excludedSuffixes.some((suffix) =>
            baseAsset.endsWith(suffix)
        );

        if (badSuffix) return false;

        return symbol.endsWith("USDT");
    }

    /**
     * Sembol listesini olabildiğince küçük indirir.
     *
     * Tam `exchangeInfo` yanıtı 8 MB'ı aşmış durumda ve boyutun
     * çoğunu bizim hiç okumadığımız izin kümeleri kaplıyor.
     * `showPermissionSets=false` bu bloğu kaldırır,
     * `permissions=SPOT` spot dışı pariteleri eler.
     *
     * Bu parametreler borsa tarafında değişirse istek 400 döner;
     * o durumda sade istekle yeniden denenir. Yani küçültme bir
     * hızlandırmadır, bağımlılık değildir.
     */
    async function fetchExchangeInfo() {
        try {
            const data = await requestJson("/api/v3/exchangeInfo", {
                permissions: "SPOT",
                showPermissionSets: "false",
            });

            if (data && data.symbols && data.symbols.length) {
                return data;
            }
        } catch (error) {
            // Parametreler kabul edilmedi ya da istek düştü.
        }

        return requestJson("/api/v3/exchangeInfo");
    }

    /* Aynı anda gelen istekler tek bir çağrıya bağlanır.

       Önbellek boşken sembol listesini iki farklı yer aynı anda
       isteyebiliyordu; ikisi de ağa çıkıyor, biri boşa gidiyordu.
       Uçuştaki söz paylaşılınca istek bir kere yapılır. */
    let spotSymbolsInFlight = null;

    function getSpotSymbols(forceRefresh) {
        const now = Date.now();

        if (
            !forceRefresh &&
            exchangeCache.symbols.length &&
            now < exchangeCache.expiresAt
        ) {
            return Promise.resolve(exchangeCache.symbols);
        }

        if (!forceRefresh && spotSymbolsInFlight) {
            return spotSymbolsInFlight;
        }

        spotSymbolsInFlight = loadSpotSymbols(forceRefresh).then(
            (symbols) => {
                spotSymbolsInFlight = null;

                return symbols;
            },
            (error) => {
                spotSymbolsInFlight = null;

                throw error;
            }
        );

        return spotSymbolsInFlight;
    }

    async function loadSpotSymbols(forceRefresh) {
        const now = Date.now();

        try {
            const data = await fetchExchangeInfo();

            const symbols = [];
            const meta = {};

            (data.symbols || []).forEach((item) => {
                if (!validSpotSymbol(item)) return;

                symbols.push(item.symbol);

                meta[item.symbol] = {
                    symbol: item.symbol,
                    base_asset: item.baseAsset,
                    quote_asset: item.quoteAsset,
                    price_precision: tickPrecision(item),
                };
            });

            symbols.sort();

            exchangeCache.symbols = symbols;
            exchangeCache.meta = meta;
            exchangeCache.expiresAt =
                now + config.exchangeCacheSeconds * 1000;
        } catch (error) {
            if (!exchangeCache.symbols.length) throw error;
        }

        return exchangeCache.symbols;
    }

    async function getSymbolMeta(symbol) {
        await getSpotSymbols();

        const upper = symbol.toUpperCase();

        return (
            exchangeCache.meta[upper] || {
                symbol: upper,
                base_asset: upper.replace(/USDT$/, ""),
                quote_asset: "USDT",
                price_precision: 6,
            }
        );
    }

    // ------------------------------------------------------------
    // Fiyat verisi
    // ------------------------------------------------------------

    function decorateTicker(row, meta) {
        const price = Number(row.lastPrice);
        const high = Number(row.highPrice);
        const low = Number(row.lowPrice);
        const span = high - low;

        return {
            symbol: row.symbol,
            base_asset: meta
                ? meta.base_asset
                : row.symbol.replace(/USDT$/, ""),
            price: price,
            change_percent: Number(row.priceChangePercent),
            price_change: Number(row.priceChange),
            open: Number(row.openPrice),
            high: high,
            low: low,
            range_position: span > 0 ? (price - low) / span : 0.5,
            volume: Number(row.volume),
            quote_volume: Number(row.quoteVolume),
            trade_count: Number(row.count || 0),
            price_precision: meta ? meta.price_precision : 6,
        };
    }

    async function getAllTickers() {
        const rows = await requestJson("/api/v3/ticker/24hr");

        await getSpotSymbols();

        const allowed = exchangeCache.meta;
        const tickers = [];

        rows.forEach((row) => {
            const meta = allowed[row.symbol];

            if (!meta) return;

            const ticker = decorateTicker(row, meta);

            if (!isFinite(ticker.price) || ticker.price <= 0) return;

            tickers.push(ticker);
        });

        if (!tickers.length) {
            throw new Error("Binance ticker listesi boş döndü.");
        }

        return tickers;
    }

    async function getTicker(symbol) {
        const data = await requestJson("/api/v3/ticker/24hr", {
            symbol: symbol.toUpperCase(),
        });

        const meta = await getSymbolMeta(symbol);

        return decorateTicker(data, meta);
    }

    function parseKline(row) {
        return {
            open_time: Number(row[0]),
            open: Number(row[1]),
            high: Number(row[2]),
            low: Number(row[3]),
            close: Number(row[4]),
            volume: Number(row[5]),
            close_time: Number(row[6]),
            quote_volume: Number(row[7]),
            trade_count: Number(row[8]),
            taker_buy_base: Number(row[9]),
            taker_buy_quote: Number(row[10]),
        };
    }

    /* Agresif alım hacmi toplam hacmi aşamaz. Ondalık
       yuvarlamadan gelen minik taşmalar için küçük bir pay. */
    const TAKER_TOLERANCE = 1.001;

    function finite(value) {
        return typeof value === "number" && isFinite(value);
    }

    /**
     * Mum kendi içinde tutarlı mı?
     *
     * Fiyatın pozitif olması yetmez. Gövdenin fitilin dışına
     * taşması (`close > high` gibi) imkânsızdır ama bozuk bir
     * satırda görülür; geçerse `shape()` negatif fitil üretir ve
     * formasyon okuması anlamsızlaşır. NaN de sıradan eşik
     * denetiminden kaçar: her karşılaştırması false döner.
     */
    function validCandle(candle) {
        const prices = [
            candle.open,
            candle.high,
            candle.low,
            candle.close,
        ];

        if (!prices.every(finite)) return false;
        if (Math.min.apply(null, prices) <= 0) return false;
        if (candle.high < candle.low) return false;

        // Gövde fitilin içinde kalmalı.
        if (candle.high < Math.max(candle.open, candle.close)) {
            return false;
        }

        if (candle.low > Math.min(candle.open, candle.close)) {
            return false;
        }

        const flows = [
            "volume",
            "quote_volume",
            "taker_buy_base",
            "taker_buy_quote",
        ];

        for (let index = 0; index < flows.length; index += 1) {
            const value = candle[flows[index]] || 0;

            if (!finite(value) || value < 0) return false;
        }

        // Agresif alım toplam hacmi aşamaz.
        if (
            (candle.taker_buy_quote || 0) >
            (candle.quote_volume || 0) * TAKER_TOLERANCE
        ) {
            return false;
        }

        return true;
    }

    function sanitizeKlines(rows) {
        const candles = [];
        const seen = {};

        /* Atılan satır sessiz kalmamalı: veri güveni bunu okur
           ve puanı düşürür. Dizinin üstünde taşınır ki her
           çağıran sıradan bir dizi görmeye devam etsin. */
        let dropped = 0;

        rows.forEach((row) => {
            let candle;

            try {
                candle = parseKline(row);
            } catch (error) {
                dropped += 1;
                return;
            }

            // Tekrar eden zaman damgası bozukluk değildir.
            if (seen[candle.open_time]) return;

            if (!validCandle(candle)) {
                dropped += 1;
                return;
            }

            seen[candle.open_time] = true;
            candles.push(candle);
        });

        candles.sort((a, b) => a.open_time - b.open_time);

        candles.dropped = dropped;

        return candles;
    }

    function splitKlines(candles, nowMs) {
        const reference =
            nowMs === undefined ? exchangeNowMs() : nowMs;

        if (!candles.length) return { closed: [], forming: null };

        const last = candles[candles.length - 1];

        if (last.close_time <= reference) {
            return { closed: candles, forming: null };
        }

        return { closed: candles.slice(0, -1), forming: last };
    }

    function candleQuality(candles, interval, nowMs) {
        const reference =
            nowMs === undefined ? exchangeNowMs() : nowMs;
        const stepMs = (config.intervalMinutes[interval] || 15) * 60000;

        const split = splitKlines(candles, reference);
        const closed = split.closed;

        let gaps = 0;

        for (let index = 1; index < closed.length; index += 1) {
            const distance =
                closed[index].open_time - closed[index - 1].open_time;

            if (distance > stepMs * 1.5) gaps += 1;
        }

        const lastCloseAge = closed.length
            ? (reference - closed[closed.length - 1].close_time) / 1000
            : null;

        let formingProgress = 0;

        if (split.forming && stepMs) {
            const elapsed = reference - split.forming.open_time;
            formingProgress = Math.max(0, Math.min(1, elapsed / stepMs));
        }

        const stale =
            lastCloseAge === null || lastCloseAge > (stepMs / 1000) * 2;

        // Yalnız kalan aykırı baskı: tek bir hatalı tik
        // ortalamaya dayalı ölçüleri savurur. Mum silinmez,
        // işaretlenir.
        const outliers = root.SBQuality.trueRangeOutliers(closed);

        return {
            interval: interval,
            closed_count: closed.length,
            has_forming_candle: split.forming !== null,
            forming_progress: roundTo(formingProgress, 3),
            gaps: gaps,
            last_close_age_seconds:
                lastCloseAge === null
                    ? null
                    : roundTo(lastCloseAge, 1),
            stale: Boolean(stale),
            outliers: {
                count: outliers.count,
                max_ratio: outliers.max_ratio,
                share: outliers.share,
            },
            // Temizlikte atılan bozuk satır; veri güveni okur.
            dropped: candles.dropped || 0,
        };
    }

    // ------------------------------------------------------------
    // Borsa saati
    // ------------------------------------------------------------
    //
    // Saatin kendisi `clock.js` içindedir; burada yalnızca ölçüm
    // yapılır. Zaman damgası üreten her yer clock modülünden
    // okur, bu dosyadan değil.

    /**
     * Borsa saatiyle cihaz saati arasındaki sapmayı ölçer.
     *
     * Ölçüm önbelleklidir: `clockSyncSeconds` dolmadan yeniden
     * istek yapılmaz, bu yüzden sıcak yolda çağrılması ücretsizdir.
     *
     * Ölçüm başarısızsa sapma korunur ve analiz durmaz; yalnızca
     * veri güveni düşer.
     */
    async function syncClock(force) {
        const clock = root.SBClock;

        if (!force && !clock.needsSync(config.clockSyncSeconds)) {
            return clock.status();
        }

        try {
            const started = clock.deviceNowMs();
            const data = await requestJson("/api/v3/time", {});
            const finished = clock.deviceNowMs();

            return clock.apply(data.serverTime, started, finished);
        } catch (error) {
            return clock.markFailure(error.message);
        }
    }

    function clockStatus() {
        return root.SBClock.status();
    }

    /** Borsa saatine göre şimdiki zaman (ms). */
    function exchangeNowMs() {
        return root.SBClock.nowMs();
    }

    async function getKlines(symbol, interval, limit) {
        const rows = await requestJson("/api/v3/klines", {
            symbol: symbol.toUpperCase(),
            interval: interval,
            limit: Math.max(1, Math.min(limit || config.candleLimit, 1000)),
        });

        return sanitizeKlines(rows);
    }

    // ------------------------------------------------------------
    // Emir defteri ve işlemler
    // ------------------------------------------------------------

    function detectWalls(levels, side, threshold, limit) {
        threshold = threshold || 2.5;
        limit = limit || 4;

        if (!levels.length) return [];

        const average =
            levels.reduce((total, item) => total + item.value, 0) /
            levels.length;

        if (average <= 0) return [];

        return levels
            .filter((item) => item.value >= average * threshold)
            .map((item) => ({
                price: item.price,
                value: item.value,
                quantity: item.quantity,
                ratio: item.value / average,
                side: side,
            }))
            .sort((a, b) => b.value - a.value)
            .slice(0, limit);
    }

    /**
     * Derinlik kademelerini temizler ve sıralar.
     *
     * Mum listesi temizleniyordu, emir defteri temizlenmiyordu.
     * Oysa buradaki bozukluk daha sinsidir: sırasız gelen bir
     * kademe "en iyi alış"ı yanlış okutur, negatif miktar
     * dengesizliği matematiksel olarak imkânsız bir yere taşır.
     */
    function sanitizeLevels(levels, descending) {
        const clean = [];
        let dropped = 0;

        (levels || []).forEach((item) => {
            const price = item.price;
            const quantity = item.quantity;

            if (!finite(price) || !finite(quantity)) {
                dropped += 1;
                return;
            }

            if (price <= 0 || quantity <= 0) {
                dropped += 1;
                return;
            }

            clean.push({
                price: price,
                quantity: quantity,
                value: price * quantity,
            });
        });

        /* Sıra borsadan gelir ama garanti edilmez; en iyi fiyat
           yanlış okunursa makas da yanlış olur. */
        clean.sort((a, b) =>
            descending ? b.price - a.price : a.price - b.price
        );

        return { levels: clean, dropped: dropped };
    }

    function summarizeOrderBook(bids, asks) {
        const cleanBids = sanitizeLevels(bids, true);
        const cleanAsks = sanitizeLevels(asks, false);

        bids = cleanBids.levels;
        asks = cleanAsks.levels;

        const droppedLevels = cleanBids.dropped + cleanAsks.dropped;

        const bidValue = bids.reduce((total, item) => total + item.value, 0);
        const askValue = asks.reduce((total, item) => total + item.value, 0);
        const totalValue = bidValue + askValue;

        const imbalance = totalValue
            ? (bidValue - askValue) / totalValue
            : 0;

        const bestBid = bids.length ? bids[0].price : 0;
        const bestAsk = asks.length ? asks[0].price : 0;

        /* Çapraz defter: en iyi alış en iyi satıştan yüksek
           olamaz. Eskiden makas sıfıra kırpılıyordu; bayat ya da
           bozuk bir anlık görüntü ekranda **kusursuz likidite**
           gibi görünüyordu. Bozuk verinin en tehlikeli hâli
           budur: yanlış olduğu değil, ideal olduğu izlenimi
           verir.

           Çaprazlık bir "sıfır makas" değil, ölçülemeyen bir
           makastır. Sayı yine sayı kalır — null döndürmek
           kuralları ve arayüzü çökertirdi — ama kötü yöne
           yazılır. */
        const crossed = !!(bestBid && bestAsk && bestBid >= bestAsk);

        const spread = Math.abs(bestAsk - bestBid);

        const midpoint =
            bestAsk && bestBid ? (bestAsk + bestBid) / 2 : 0;

        const largest = (items) =>
            items.length
                ? items.reduce((best, item) =>
                      item.value > best.value ? item : best
                  )
                : null;

        return {
            bids: bids.slice(0, 20),
            asks: asks.slice(0, 20),
            bid_value: bidValue,
            ask_value: askValue,
            bid_percent: totalValue ? (bidValue / totalValue) * 100 : 50,
            ask_percent: totalValue ? (askValue / totalValue) * 100 : 50,
            imbalance: imbalance,
            best_bid: bestBid,
            best_ask: bestAsk,
            spread: spread,
            spread_percent: midpoint ? (spread / midpoint) * 100 : 0,
            crossed: crossed,
            dropped_levels: droppedLevels,
            largest_bid: largest(bids),
            largest_ask: largest(asks),
            bid_walls: detectWalls(bids, "bid"),
            ask_walls: detectWalls(asks, "ask"),
        };
    }

    async function getOrderBook(symbol, limit) {
        const data = await requestJson("/api/v3/depth", {
            symbol: symbol.toUpperCase(),
            limit: limit || 100,
        });

        const convert = (rows) =>
            rows.map((row) => ({
                price: Number(row[0]),
                quantity: Number(row[1]),
                value: Number(row[0]) * Number(row[1]),
            }));

        return summarizeOrderBook(
            convert(data.bids || []),
            convert(data.asks || [])
        );
    }

    async function getRecentTrades(symbol, limit) {
        const rows = await requestJson("/api/v3/trades", {
            symbol: symbol.toUpperCase(),
            limit: limit || 50,
        });

        return rows
            .slice()
            .reverse()
            .map((row) => ({
                id: row.id,
                price: Number(row.price),
                quantity: Number(row.qty),
                quote_value: Number(row.price) * Number(row.qty),
                time: Number(row.time),
                buyer_is_maker: Boolean(row.isBuyerMaker),
                side: row.isBuyerMaker ? "sell" : "buy",
            }));
    }

    /**
     * Toplulaştırılmış işlemler.
     *
     * /trades yalnızca son birkaç işlemi verir; aggTrades aynı
     * fiyattan gerçekleşenleri birleştirerek çok daha geniş bir
     * pencereyi aynı istek boyutunda taşır.
     */
    async function getAggTrades(symbol, limit) {
        const rows = await requestJson("/api/v3/aggTrades", {
            symbol: symbol.toUpperCase(),
            limit: Math.max(1, Math.min(limit || 500, 1000)),
        });

        return rows
            .slice()
            .reverse()
            .map((row) => ({
                id: row.a,
                price: Number(row.p),
                quantity: Number(row.q),
                quote_value: Number(row.p) * Number(row.q),
                time: Number(row.T),
                buyer_is_maker: Boolean(row.m),
                side: row.m ? "sell" : "buy",
            }));
    }

    function summarizeTrades(trades) {
        if (!trades.length) {
            return {
                buy_value: 0,
                sell_value: 0,
                buy_percent: 50,
                pressure: 0,
                count: 0,
            };
        }

        let buyValue = 0;
        let sellValue = 0;

        trades.forEach((trade) => {
            if (trade.side === "buy") {
                buyValue += trade.quote_value;
            } else {
                sellValue += trade.quote_value;
            }
        });

        const total = buyValue + sellValue;

        return {
            buy_value: buyValue,
            sell_value: sellValue,
            buy_percent: total ? (buyValue / total) * 100 : 50,
            pressure: total ? (buyValue - sellValue) / total : 0,
            count: trades.length,
        };
    }

    function connectionStatus() {
        return {
            base_url: state.preferredBase,
            last_error: state.lastError,
            last_success_at: state.lastSuccessAt,
            failures: state.failures,
            requests: state.requests,
            last_latency_ms: state.lastLatencyMs,
            native_relay: isNative(),
        };
    }

    root.SBBinance = {
        isNative: isNative,
        relayText: relayText,
        requestJson: requestJson,
        getSpotSymbols: getSpotSymbols,
        getSymbolMeta: getSymbolMeta,
        getAllTickers: getAllTickers,
        getTicker: getTicker,
        getKlines: getKlines,
        sanitizeKlines: sanitizeKlines,
        splitKlines: splitKlines,
        candleQuality: candleQuality,
        syncClock: syncClock,
        clockStatus: clockStatus,
        exchangeNowMs: exchangeNowMs,
        getOrderBook: getOrderBook,
        summarizeOrderBook: summarizeOrderBook,
        getRecentTrades: getRecentTrades,
        getAggTrades: getAggTrades,
        summarizeTrades: summarizeTrades,
        connectionStatus: connectionStatus,
        symbolMetaCache: exchangeCache,
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
