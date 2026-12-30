/* Uygulama içi API — signals/service.py karşılığı.

   Sunucu yokken arayüz bu katmanı çağırır. Uçların adları ve
   döndürdüğü yapı sunucudakiyle aynıdır; böylece arayüz iki
   modda da tek kodla çalışır. */

(function (root) {
    "use strict";

    const config = root.SBConfig;
    const binance = root.SBBinance;
    const stream = root.SBStream;
    const forecast = root.SBForecast;
    const rules = root.SBRules;
    const engineNews = root.SBNews;
    const futures = root.SBFutures;
    const journal = root.SBJournal;
    const tape = root.SBTape;
    const picks = root.SBPicks;
    const quotes = root.SBQuotes;
    const timeframes = root.SBTimeframes;

    const caches = {
        market: { at: 0, data: null },
        detail: {},
        news: { at: 0, data: null },
        spark: {},
        tickerMap: {},
        tickerAt: 0,

        // Lokomotif mumları: BTC herkes için aynıdır ve bir mum
        // boyunca değişmez.
        marketCandles: { at: 0, data: null },

        /* Bir önceki turun tavsiyesi. Sıralama her turda
           sıfırdan yapılınca öneri titriyordu; mevcut aday
           belirgin bir farkla geçilmedikçe yerinde kalır. */
        picks: null,
    };

    const PICK_KEY = "signalbot.picks";

    /**
     * Tavsiye uygulama kapanınca unutulmasın.
     *
     * Histerezis yalnızca bellekte tutuluyordu: oturum içinde
     * öneri yerinde kalıyor ama uygulama her açıldığında
     * sıralama sıfırdan yapılıyor ve başka bir coin çıkıyordu.
     * Kullanıcı açısından "her açılışta sıfırlanıyor" demek bu.
     *
     * Saklanan aday yine de sorgulanır: eşiklerini kaybettiyse
     * `steadyChoice` onu zaten düşürür. Bayatlamış bir seçim de
     * bugünü çıpalamasın diye süre sınırı var.
     */
    function restorePicks() {
        if (caches.picks !== null) return;

        try {
            const raw = localStorage.getItem(PICK_KEY);
            const stored = raw ? JSON.parse(raw) : null;

            if (!stored || !stored.picks) return;

            const age = now() - (stored.at || 0);

            if (age > config.pickMemoryHours * 3600 * 1000) return;

            caches.picks = stored.picks;
        } catch (error) {
            /* depolama kapalı ya da bozuk olabilir */
        }
    }

    function persistPicks() {
        try {
            localStorage.setItem(
                PICK_KEY,
                JSON.stringify({ at: now(), picks: caches.picks })
            );
        } catch (error) {
            /* depolama dolu ya da kapalı olabilir */
        }
    }

    /** Tavsiyeyi geçmişini hatırlayarak üretir. */
    function rememberedPicks(tickers) {
        restorePicks();

        caches.picks = picks.buildPicks(
            tickers,
            scanner.watchlist,
            caches.picks
        );

        persistPicks();

        return caches.picks;
    }

    // Canlı akış: borsa veriyi değiştikçe gönderir, biz sormayız.
    const streams = {
        market: null,
        marketOpen: false,
        marketAt: 0,
        focus: null,
        focusOpen: false,
        focusSymbol: "",
        focusInterval: "",
        trades: [],
        tracker: tape ? tape.createTracker() : null,
    };

    const scanner = {
        previous: {},
        previousAt: 0,
        previousGainers: [],
        previousLosers: [],
        alerts: [],
        restored: false,
        sequence: 0,
        watchlist: [],
        lastRun: 0,
        error: "",
        timer: null,
    };

    function now() {
        // Önbellek ömrü göreli ölçülür; sapmanın önemi yok.
        return Date.now();
    }

    /* Uyarı deposu.

       Uyarı listesi yalnızca bellekteydi: uygulama kapanınca
       sıfırlanıyordu, gece gelen bir hedef bildirimi sabah hiç
       olmamış gibi görünüyordu. Artık saklanıyor ve yaşı dolunca
       düşüyor. Süre ölçüsü borsa saatiyle, cihaz saatiyle değil. */
    const ALERT_KEY = "signalbot.alerts";

    function retentionMs() {
        return config.alerts.retentionHours * 3600 * 1000;
    }

    function keepFresh(alerts, nowMs) {
        const limit = retentionMs();

        return alerts
            .filter(
                (alert) =>
                    alert &&
                    nowMs - (Number(alert.created_at) || 0) < limit
            )
            .slice(-config.alerts.maxAlerts);
    }

    function restoreAlerts() {
        if (scanner.restored) return;

        scanner.restored = true;

        let stored = null;

        try {
            stored = JSON.parse(localStorage.getItem(ALERT_KEY) || "null");
        } catch (error) {
            return;
        }

        if (!stored || !Array.isArray(stored.alerts)) return;

        scanner.alerts = keepFresh(
            stored.alerts,
            binance.exchangeNowMs()
        );

        scanner.sequence = scanner.alerts.reduce(
            (top, alert) => Math.max(top, Number(alert.id) || 0),
            0
        );
    }

    function persistAlerts() {
        try {
            localStorage.setItem(
                ALERT_KEY,
                JSON.stringify({
                    alerts: scanner.alerts,
                    sequence: scanner.sequence,
                })
            );
        } catch (error) {
            /* depolama dolu ya da kapalı olabilir */
        }
    }

    function normalizeInterval(interval) {
        return config.allowedIntervals.indexOf(interval) !== -1
            ? interval
            : config.defaultInterval;
    }

    function movementLabel(changePercent) {
        if (changePercent >= 15) {
            return { label: "AŞIRI YÜKSELİŞ", tone: "danger" };
        }

        if (changePercent >= 5) {
            return { label: "GÜÇLÜ YÜKSELİŞ", tone: "positive" };
        }

        if (changePercent >= 1) {
            return { label: "YÜKSELİŞTE", tone: "positive" };
        }

        if (changePercent <= -8) {
            return { label: "SERT DÜŞÜŞ", tone: "danger" };
        }

        if (changePercent <= -2) {
            return { label: "DÜŞÜŞTE", tone: "danger" };
        }

        return { label: "YATAY", tone: "neutral" };
    }

    function candleLimitFor(interval) {
        let needed = config.candleLimit;

        Object.keys(config.horizons).forEach((key) => {
            const horizon = config.horizons[key];

            if (horizon.interval === interval) {
                needed = Math.min(needed, horizon.lookback + 45);
            }
        });

        return Math.max(120, Math.min(needed, 1000));
    }

    function forecastIntervals() {
        const seen = [];

        config.horizonOrder.forEach((key) => {
            const interval = config.horizons[key].interval;

            if (seen.indexOf(interval) === -1) seen.push(interval);
        });

        return seen;
    }

    // ------------------------------------------------------------
    // Piyasa
    // ------------------------------------------------------------

    /* Listede görünen ama sinyal eşiğinin altında kalan coin
       işaretlenir: kullanıcı neden hedef üretilmediğini dokunmadan
       önce görsün. */
    function enrichTicker(item) {
        return Object.assign(
            {},
            item,
            movementLabel(item.change_percent),
            { thin: item.quote_volume < config.rules.minQuoteVolume }
        );
    }

    /**
     * Favori listesi **tüm** künyelerden süzülür.
     *
     * İlk 20 yükselen / düşen / hacim listelerinin kesişiminden
     * süzmek, o üç listeye girmeyen bir coini favoriye eklemeyi
     * sessizce etkisiz bırakır: aramadan bulunan sakin bir coin
     * yıldızlanır ama listede hiç görünmez. Favori kullanıcının
     * seçimidir, piyasanın sıralamasının artığı değil.
     */
    function favoriteTickers(tickers, watchlist) {
        const wanted = {};

        (watchlist || []).forEach((symbol) => {
            if (symbol) wanted[String(symbol).toUpperCase()] = true;
        });

        return (tickers || [])
            .filter((item) => wanted[item.symbol])
            .sort((a, b) => b.change_percent - a.change_percent);
    }

    function composeMarket(tickers) {
        const enrich = enrichTicker;

        const byChange = tickers
            .slice()
            .sort((a, b) => b.change_percent - a.change_percent);

        const byVolume = tickers
            .slice()
            .sort((a, b) => b.quote_volume - a.quote_volume);

        const rising = tickers.filter(
            (item) => item.change_percent > 0
        ).length;

        const totalVolume = tickers.reduce(
            (total, item) => total + item.quote_volume,
            0
        );

        const averageChange = tickers.length
            ? tickers.reduce(
                  (total, item) => total + item.change_percent,
                  0
              ) / tickers.length
            : 0;

        const bitcoin = tickers.filter(
            (item) => item.symbol === "BTCUSDT"
        )[0];

        const breadth = tickers.length
            ? (rising / tickers.length) * 100
            : 50;

        let pulse;

        if (breadth >= 65) {
            pulse = {
                label: "PİYASA GENİŞ ÇAPLI YÜKSELİŞTE",
                tone: "positive",
            };
        } else if (breadth >= 52) {
            pulse = { label: "PİYASA POZİTİF EĞİLİMLİ", tone: "positive" };
        } else if (breadth <= 35) {
            pulse = {
                label: "PİYASA GENİŞ ÇAPLI DÜŞÜŞTE",
                tone: "danger",
            };
        } else if (breadth <= 48) {
            pulse = { label: "PİYASA NEGATİF EĞİLİMLİ", tone: "danger" };
        } else {
            pulse = { label: "PİYASA KARARSIZ", tone: "neutral" };
        }

        return {
            updated_at: now(),
            symbol_count: tickers.length,
            money_flow: picks ? picks.moneyFlow(tickers) : null,
            picks: picks ? rememberedPicks(tickers) : null,
            gainers: byChange.slice(0, config.topLimit).map(enrich),
            losers: byChange
                .slice(-config.topLimit)
                .reverse()
                .map(enrich),
            volume_leaders: byVolume
                .slice(0, config.topLimit)
                .map(enrich),
            tickers: tickers,
            market: {
                rising: rising,
                falling: tickers.length - rising,
                breadth_percent: breadth,
                average_change: averageChange,
                total_volume: totalVolume,
                btc_price: bitcoin ? bitcoin.price : 0,
                btc_change: bitcoin ? bitcoin.change_percent : 0,
                pulse_label: pulse.label,
                pulse_tone: pulse.tone,
            },
            stale: false,
        };
    }

    function tickersFromStream() {
        const list = [];

        Object.keys(caches.tickerMap).forEach((symbol) => {
            const ticker = caches.tickerMap[symbol];

            if (ticker.quote_volume >= config.scanMinQuoteVolume) {
                list.push(ticker);
            }
        });

        return list;
    }

    async function marketSnapshot(includeTickers) {
        // Saat borsadan okunur. Ölçüm önbelleklidir: beş dakikada
        // bir gerçek istek çıkar, kalan çağrılar ücretsizdir.
        await binance.syncClock();

        const fresh =
            caches.market.data &&
            now() - caches.market.at < config.marketCacheSeconds * 1000;

        // Akış açıksa veri zaten elimizde; ağa çıkmaya gerek yok.
        const streamed =
            streams.marketOpen &&
            now() - streams.marketAt < 15000 &&
            Object.keys(caches.tickerMap).length > 50;

        if (!fresh && streamed) {
            caches.market.data = composeMarket(tickersFromStream());
            caches.market.data.source = "stream";
            caches.market.at = now();
        } else if (!fresh) {
            try {
                const everything = await binance.getAllTickers();

                /* Künye haritası eşiğe takılmadan doldurulur.

                   Hacim eşiği piyasa **listeleri** içindir: ilk 20
                   yükselen, düşen, hacim. Favori ise kullanıcının
                   seçimidir — ince piyasadaki bir coin yıldızlanmışsa
                   listede görünmeli, "İNCE" diye işaretlenmeli ve
                   sinyali K2 tarafından engellenmelidir; sessizce
                   yok olmamalı. Akış yolu haritayı zaten süzmeden
                   dolduruyordu, iki yol artık aynı. */
                everything.forEach((ticker) => {
                    caches.tickerMap[ticker.symbol] = ticker;
                });

                const tickers = everything.filter(
                    (ticker) =>
                        ticker.quote_volume >= config.scanMinQuoteVolume
                );

                caches.tickerAt = now();

                caches.market.data = composeMarket(tickers);
                caches.market.data.source = "rest";
                caches.market.at = now();
            } catch (error) {
                if (!caches.market.data) throw error;

                caches.market.data = Object.assign(
                    {},
                    caches.market.data,
                    { stale: true }
                );
            }
        }

        /* Favoriler önbelleğin dışında, okuma anında süzülür:
           yıldıza dokununca liste bir sonraki turu beklemesin.

           Kaynak **tüm** künyelerdir, piyasa listelerinin
           süzülmüş kümesi değil: hacim eşiği listeler içindir,
           kullanıcının seçimi için değil. */
        const snapshot = Object.assign({}, caches.market.data, {
            favorites: favoriteTickers(
                Object.keys(caches.tickerMap).map(
                    (symbol) => caches.tickerMap[symbol]
                ),
                scanner.watchlist
            ).map(enrichTicker),
        });

        if (includeTickers) return snapshot;

        const copy = Object.assign({}, snapshot);
        delete copy.tickers;

        return copy;
    }

    // ------------------------------------------------------------
    // Coin detayı
    // ------------------------------------------------------------

    /* Liste satırındaki mini grafik: 24 saatlik seyir.

       Yüzde rozeti aynı %9'u düz bir tırmanış ile sıçrayıp geri
       dönmüş bir hareket için aynı gösteriyor; mini grafik bu
       farkı tek bakışta veriyor.

       Analizi bekletmez: liste çizildikten sonra ayrıca istenir.
       Sonuç önbelleğe alınır, liste her tazelendiğinde yeniden
       indirilmez. */
    const SPARK_INTERVAL = "1h";
    const SPARK_POINTS = 24;

    async function spark(symbols) {
        const wanted = [];

        (symbols || []).forEach((item) => {
            const symbol = String(item || "").toUpperCase();

            if (
                symbol &&
                wanted.indexOf(symbol) === -1 &&
                wanted.length < config.sparkMaxSymbols
            ) {
                wanted.push(symbol);
            }
        });

        const series = {};
        const missing = [];
        const fresh = now() - config.sparkCacheSeconds * 1000;

        wanted.forEach((symbol) => {
            const cached = caches.spark[symbol];

            if (cached && cached.at > fresh) {
                series[symbol] = cached.closes;
            } else {
                missing.push(symbol);
            }
        });

        if (missing.length) {
            const loaded = await Promise.all(
                missing.map((symbol) =>
                    binance
                        .getKlines(symbol, SPARK_INTERVAL, SPARK_POINTS)
                        .then((candles) =>
                            candles.map((candle) => candle.close)
                        )
                        .catch(() => [])
                )
            );

            missing.forEach((symbol, index) => {
                const closes = loaded[index];

                if (closes.length) {
                    caches.spark[symbol] = { at: now(), closes: closes };
                }

                series[symbol] = closes;
            });
        }

        return {
            interval: SPARK_INTERVAL,
            series: series,
            server_time: binance.exchangeNowMs(),
        };
    }

    /**
     * Lokomotifin (BTC) mumları; önbellekli.
     *
     * Yanıt vermezse boş döner — lokomotif faktörü o analizde
     * hiç girmez, analiz durmaz.
     */
    async function marketCandles() {
        const limits = config.market;
        const fresh = now() - config.detailCacheSeconds * 1000;

        if (
            caches.marketCandles.data &&
            caches.marketCandles.at > fresh
        ) {
            return caches.marketCandles.data;
        }

        const candles = await binance.getKlines(
            limits.reference,
            limits.interval,
            limits.candles
        );

        const closed = binance.splitKlines(
            candles,
            binance.exchangeNowMs()
        ).closed;

        caches.marketCandles = { at: now(), data: closed };

        return closed;
    }

    async function coinDetail(symbol, interval, options) {
        options = options || {};

        symbol = symbol.toUpperCase();
        interval = normalizeInterval(interval);

        const key = symbol + ":" + interval;
        const cached = caches.detail[key];

        if (
            cached &&
            now() - cached.at < config.detailCacheSeconds * 1000
        ) {
            return Object.assign({}, cached.data, { cached: true });
        }

        const started = Date.now();
        const stages = {};

        let intervals = forecastIntervals();

        if (intervals.indexOf(interval) === -1) {
            intervals = [interval].concat(intervals);
        }

        /* Hepsi tek dalga.

           Sembol künyesi baştan, saat sağlaması sondan ayrı ayrı
           bekleniyordu; ikisi de hiçbir şeye bağlı değil. Önbellek
           boşken bu, tek bir analize iki fazladan gidiş-dönüş
           ekliyordu. Artık aynı dalgada gidiyorlar — mumun
           kapanıp kapanmadığına yine borsa saatiyle karar
           verilir, yalnızca daha erken sorulur. */
        const wantsFutures =
            !!futures && options.fast !== true && !futures.cachedContext(symbol);

        const wantsQuotes = !options.fast && config.quotesEnabled;

        /* Lokomotif kendisi için okunmaz: BTC'nin BTC ile
           korelasyonu bir şey söylemez. */
        const wantsMarket =
            !options.fast && symbol !== config.market.reference;

        const results = await Promise.all([
            binance.getTicker(symbol),
            binance.getOrderBook(symbol, 100),
            options.fast
                ? Promise.resolve([])
                : binance.getAggTrades(symbol, config.aggTradeLimit),
        ].concat(
            intervals.map((item) =>
                binance.getKlines(symbol, item, candleLimitFor(item))
            ),
            [
                binance.getSymbolMeta(symbol),
                binance.syncClock(),

                // Vadeli ve diğer borsalar: yan veri, ama ana
                // dalgada gider. Sonradan beklenirse her analize
                // iki gidiş-dönüş daha eklenirdi.
                wantsFutures
                    ? futures.getInputs(symbol).catch(() => null)
                    : Promise.resolve(null),
                wantsQuotes
                    ? quotes.collect(symbol, exchangeRelay).catch(() => [])
                    : Promise.resolve([]),

                // Lokomotif mumları ana dalgada gider; ayrı
                // beklenirse her analize bir gidiş-dönüş daha
                // eklenirdi. Sonuç önbelleklidir, coinler
                // arasında paylaşılır.
                wantsMarket
                    ? marketCandles().catch(() => [])
                    : Promise.resolve([]),
            ]
        ));

        stages["veri"] = Date.now() - started;

        const ticker = results[0];
        const orderBook = results[1];
        const trades = results[2];
        const meta = results[3 + intervals.length];
        const futuresInputs = results[5 + intervals.length];
        const quoteRows = results[6 + intervals.length];
        const marketSeries = results[7 + intervals.length];

        const analysisStart = Date.now();

        const nowMs = binance.exchangeNowMs();

        const candlesByInterval = {};
        const closedByInterval = {};
        const qualityReports = [];
        const repairReports = [];
        const gapReports = [];

        intervals.forEach((item, index) => {
            const candles = results[3 + index];

            candlesByInterval[item] = candles;

            let closed = binance.splitKlines(candles, nowMs).closed;

            // Delik ölçülmekle kalmaz, artık analizden de
            // çıkarılır: göstergeler deliğin iki yakasını yan yana
            // okuyup olmamış bir sıçramayı gerçek sanmasın.
            // Kesintisiz son parça yetmiyorsa tam seri kalır ve
            // kararı veri güveni verir.
            const gapCut = root.SBQuality.contiguousTail(
                closed,
                (config.intervalMinutes[item] || 15) * 60000,
                config.dataTrust.minCandles
            );

            closed = gapCut.candles;

            if (gapCut.report.applied) {
                gapReports.push(
                    Object.assign({ interval: item }, gapCut.report)
                );
            }

            // Yalnız kalan aykırı baskının fitili komşularından
            // çıkan eşiğe çekilir; açılış ve kapanış el değmeden
            // kalır. Grafik ham seriyi göstermeye devam eder.
            const repair = root.SBQuality.repairCandles(closed);

            closedByInterval[item] = repair.candles;

            if (repair.report.count) {
                repairReports.push(
                    Object.assign({ interval: item }, repair.report)
                );
            }

            qualityReports.push(
                binance.candleQuality(candles, item, nowMs)
            );
        });

        /* Diğer borsalar: yan veridir, yanıt vermezse boş geçilir.
           Binance her zaman referans, diğerleri onun sağlaması. */
        let quotesReport = quotes.build([]);

        if (wantsQuotes) {
            try {
                quotesReport = quotes.build(
                    [
                        {
                            exchange: "binance",
                            name: "Binance Global",
                            short: "Binance",
                            price: ticker.price,
                            color: "#f0b90b",
                            mark: "B",
                        },
                    ].concat(
                        quoteRows.filter(
                            (row) => row.exchange !== "binance"
                        )
                    )
                );
            } catch (error) {
                /* borsa okunamazsa analiz aksamaz */
            }
        }

        /* Bot kendi verisinden daha emin olamaz: tazelik, delik,
           aykırı baskı, mum kapsamı, saat sapması ve **borsalar
           arası fiyat ayrışması** tek bir güven puanına indirgenir.

           Ayrışma ölçülüyordu ama puana hiç girmiyordu: diğer
           borsaları sağlama için çekip sonucunu kullanmamak, tek
           kaynağa güvenmekle aynı şeydi. */
        const dataTrust = root.SBQuality.dataConfidence(
            qualityReports,
            quotesReport,
            binance.clockStatus(),
            orderBook
        );

        const tradeSummary = binance.summarizeTrades(trades);

        // Akış okuması akışı beklemesin: elimizdeki emir defteri ve
        // son işlemler toplayıcıya hemen verilir.
        if (streams.tracker && trades.length) {
            if (streams.focusSymbol !== symbol) {
                streams.tracker.reset();
                streams.focusSymbol = symbol;
            }

            streams.tracker.pushDepth(orderBook, binance.exchangeNowMs());

            trades
                .slice(0, 300)
                .reverse()
                .forEach((trade) => {
                    streams.tracker.pushTrade(trade, trade.time);
                });
        }

        // Vadeli bağlam: spot fiyat için öncü gösterge.
        // Ulaşılamazsa analiz aksamaz. Ham veri ana dalgada
        // geldi; burada yalnızca yorumlanır.
        let futuresContext = null;

        if (futures && options.fast !== true) {
            futuresContext =
                futures.cachedContext(symbol) ||
                futures.contextFrom(
                    symbol,
                    futuresInputs,
                    ticker.change_percent
                );
        }

        const tapeReading =
            streams.focusSymbol === symbol ? tapeSummary() : null;

        /* Lokomotif okuması: coinin kendi grafiği ne derse
           desin, BTC sert hareket ettiğinde çoğu parite onu
           takip eder. Korelasyon zayıfsa faktör hiç girmez. */
        const marketLink = marketSeries.length
            ? root.SBIndicators.marketAlignment(
                  closedByInterval[config.market.interval] ||
                      closedByInterval[interval] ||
                      [],
                  marketSeries
              )
            : null;

        const result = forecast.forecastAll({
            symbol: symbol,
            candlesByInterval: closedByInterval,
            orderBook: orderBook,
            tradeSummary: tradeSummary,
            change24h: ticker.change_percent,
            futures: futuresContext,
            tape: tapeReading,
            dataConfidence: dataTrust,
            market: marketLink,
            horizons: config.horizons,
            horizonOrder: config.horizonOrder,
            intervalMinutes: config.intervalMinutes,
        });

        const timeframeReport = timeframes.build(
            closedByInterval,
            intervals.filter(
                (item) => closedByInterval[item] !== undefined
            )
        );

        const ruleReport = rules.evaluate({
            ticker: ticker,
            forecast: result,
            orderBook: orderBook,
            qualityReports: qualityReports,
            futures: futuresContext,
            tape: tapeReading,
            quotes: quotesReport,
            timeframes: timeframeReport,
            dataConfidence: dataTrust,
            config: config.rules,
        });

        stages["analiz"] = Date.now() - analysisStart;

        let newsBlock = {};

        if (options.news !== false && engineNews) {
            const newsStart = Date.now();

            newsBlock = engineNews.coinNews(meta.base_asset);
            stages["haber"] = Date.now() - newsStart;
        }

        const total = Date.now() - started;

        const detail = {
            symbol: symbol,
            base_asset: meta.base_asset,
            price_precision: meta.price_precision,
            interval: interval,
            ticker: ticker,
            analysis: null,
            forecast: result,
            rules: ruleReport,
            candles: candlesByInterval[interval].slice(-180),
            order_book: orderBook,
            trades: trades.slice(0, 25),
            trade_summary: tradeSummary,
            futures: futuresContext,
            tape: tapeReading,
            quotes: quotesReport,
            market_link: marketLink,
            timeframes: timeframeReport,
            news: newsBlock,
            links: root.SBLinks.externalLinks(symbol, meta.base_asset),
            data_quality: {
                reports: qualityReports,
                closed_candles: closedByInterval[interval].length,
                analysis_uses_closed_candles: true,
                confidence: dataTrust,
                repairs: repairReports,
                gap_cuts: gapReports,
                clock: binance.clockStatus(),
            },
            timing: {
                stages_ms: stages,
                total_ms: total,
                budget_ms: config.analysisBudgetSeconds * 1000,
                within_budget:
                    total <= config.analysisBudgetSeconds * 1000,
            },
            cached: false,
            server_time: binance.exchangeNowMs(),
        };

        caches.detail[key] = { at: now(), data: detail };

        // Üretilen tahmin deftere yazılır; sonucu sonradan ölçülür.
        if (journal) {
            try {
                journal.record(detail);
                persistScorecard();

                // Yeni sinyalin seviyeleri arka plan taramasına
                // da geçsin: uygulama kapalıyken bildirim gelir.
                mirrorLevels();
            } catch (error) {
                /* defter yazılamazsa analiz aksamaz */
            }
        }

        return detail;
    }

    async function liveUpdate(symbol, interval) {
        symbol = symbol.toUpperCase();
        interval = normalizeInterval(interval);

        const results = await Promise.all([
            binance.getTicker(symbol),
            binance.getOrderBook(symbol, 50),
            binance.getRecentTrades(symbol, 25),
            binance.getKlines(symbol, interval, 3),
        ]);

        return {
            symbol: symbol,
            interval: interval,
            ticker: results[0],
            order_book: results[1],
            trades: results[2].slice(0, 25),
            trade_summary: binance.summarizeTrades(results[2]),
            candles: results[3],
            server_time: binance.exchangeNowMs(),
        };
    }

    /* Yalnızca defter — saniyelik yenileme için en hafif yol.
       Akış kapalıyken defterin canlı kalmasını sağlar. */
    /* Borsa uçları Binance dışındadır; uygulamada CORS'u native
       relay aşar, tarayıcıda doğrudan istek atılır. */
    async function exchangeRelay(url) {
        const text = await binance.relayText(
            url,
            Math.round(config.quotesTimeout * 1000)
        );

        return JSON.parse(text);
    }

    async function bookUpdate(symbol) {
        symbol = symbol.toUpperCase();

        const results = await Promise.all([
            binance.getOrderBook(symbol, 50),
            binance.getRecentTrades(symbol, 25),
        ]);

        const orderBook = results[0];
        const trades = results[1];

        if (streams.tracker) {
            try {
                streams.tracker.pushDepth(orderBook, binance.exchangeNowMs());
            } catch (error) {
                /* defter yazılamazsa akış okuması aksamaz */
            }
        }

        return {
            symbol: symbol,
            order_book: orderBook,
            trades: trades.slice(0, 25),
            trade_summary: binance.summarizeTrades(trades),
            server_time: binance.exchangeNowMs(),
        };
    }

    async function candles(symbol, interval, limit) {
        symbol = symbol.toUpperCase();
        interval = normalizeInterval(interval);

        const rows = await binance.getKlines(
            symbol,
            interval,
            Math.min(Math.max(limit || 180, 30), 500)
        );

        return {
            symbol: symbol,
            interval: interval,
            candles: rows,
            server_time: binance.exchangeNowMs(),
        };
    }

    async function search(query) {
        const symbols = await binance.getSpotSymbols();
        const upper = (query || "").trim().toUpperCase();

        let selected;

        if (!upper) {
            selected = symbols.slice(0, 25);
        } else {
            const starts = symbols.filter((symbol) =>
                symbol.indexOf(upper) === 0
            );

            const contains = symbols.filter(
                (symbol) =>
                    (symbol.indexOf(upper) > 0 ||
                        (root.SBLogos && root.SBLogos.coinName(symbol.replace(/USDT$/, "")).toUpperCase().includes(upper))) &&
                    starts.indexOf(symbol) === -1
            );

            selected = starts.concat(contains).slice(0, 25);
        }

        const meta = binance.symbolMetaCache.meta;

        return {
            results: selected.map((symbol) => ({
                symbol: symbol,
                base_asset: meta[symbol]
                    ? meta[symbol].base_asset
                    : symbol.replace(/USDT$/, ""),
            })),
        };
    }

    // ------------------------------------------------------------
    // Tarayıcı ve uyarılar
    // ------------------------------------------------------------

    function detectAlerts(previous, current, elapsedSeconds, sets) {
        const alerts = [];

        if (elapsedSeconds <= 0) return alerts;

        const minutes = Math.max(elapsedSeconds / 60, 0.25);
        const watchlist = sets.watchlist || [];

        current.forEach((ticker) => {
            const before = previous[ticker.symbol];

            if (!before || !(before.price > 0)) return;

            const move =
                ((ticker.price - before.price) / before.price) * 100;

            const volumeDelta =
                ticker.quote_volume -
                (before.quote_volume === undefined
                    ? ticker.quote_volume
                    : before.quote_volume);

            const expectedVolume =
                (ticker.quote_volume / (24 * 60)) * minutes;

            const volumeRatio = expectedVolume
                ? volumeDelta / expectedVolume
                : 1;

            const watched = watchlist.indexOf(ticker.symbol) !== -1;

            if (move >= config.alerts.pumpPercent) {
                alerts.push({
                    type: "pump",
                    symbol: ticker.symbol,
                    base_asset: ticker.base_asset,
                    tone: "positive",
                    title: ticker.base_asset + " hızlı yükseliş",
                    message:
                        "Son " +
                        Math.round(minutes) +
                        " dakikada %" +
                        move.toFixed(2) +
                        " yükseldi.",
                    value: Math.round(move * 100) / 100,
                    watched: watched,
                });
            } else if (move <= config.alerts.dumpPercent) {
                alerts.push({
                    type: "dump",
                    symbol: ticker.symbol,
                    base_asset: ticker.base_asset,
                    tone: "danger",
                    title: ticker.base_asset + " sert düşüş",
                    message:
                        "Son " +
                        Math.round(minutes) +
                        " dakikada %" +
                        move.toFixed(2) +
                        " geriledi.",
                    value: Math.round(move * 100) / 100,
                    watched: watched,
                });
            } else if (
                volumeRatio >= config.alerts.volumeRatio &&
                Math.abs(move) >= 0.8
            ) {
                alerts.push({
                    type: "volume",
                    symbol: ticker.symbol,
                    base_asset: ticker.base_asset,
                    tone: "warning",
                    title: ticker.base_asset + " hacim patlaması",
                    message:
                        "Hacim normalin " +
                        volumeRatio.toFixed(1) +
                        " katı, fiyat %" +
                        move.toFixed(2) +
                        " hareket etti.",
                    value: Math.round(volumeRatio * 100) / 100,
                    watched: watched,
                });
            }
        });

        const entered = (list, previousList, type, tone, suffix) => {
            list.forEach((symbol) => {
                if (previousList.indexOf(symbol) !== -1) return;

                const ticker = current.filter(
                    (item) => item.symbol === symbol
                )[0];

                if (!ticker) return;

                alerts.push({
                    type: type,
                    symbol: symbol,
                    base_asset: ticker.base_asset,
                    tone: tone,
                    title:
                        ticker.base_asset +
                        " ilk " +
                        config.topLimit +
                        suffix,
                    message:
                        "24 saatlik değişim %" +
                        ticker.change_percent.toFixed(2) +
                        ".",
                    value:
                        Math.round(ticker.change_percent * 100) / 100,
                    watched:
                        (sets.watchlist || []).indexOf(symbol) !== -1,
                });
            });
        };

        entered(
            sets.gainers,
            sets.previousGainers,
            "top_gainer",
            "positive",
            " yükselene girdi"
        );

        entered(
            sets.losers,
            sets.previousLosers,
            "top_loser",
            "danger",
            " düşene girdi"
        );

        alerts.sort((a, b) => {
            if (a.watched !== b.watched) return a.watched ? -1 : 1;
            return Math.abs(b.value) - Math.abs(a.value);
        });

        return alerts;
    }

    /**
     * Açık sinyallerin hedef/geçersizleme durumunu bildirir.
     *
     * Seviyeler ayrıca native tarafa yazılır: uygulama kapalıyken
     * arka plan taraması bunlara bakıp bildirim gönderebilsin.
     */
    function signalAlerts(tickers) {
        if (!journal) return [];

        const prices = {};

        (tickers || []).forEach((ticker) => {
            prices[ticker.symbol] = ticker.price;
        });

        let produced = [];

        try {
            produced = journal.alerts(prices, binance.exchangeNowMs());
        } catch (error) {
            /* defter okunamazsa tarama aksamaz */
        }

        mirrorLevels();

        return produced;
    }

    /** İzlenecek seviyeleri uygulamanın native tarafına yazar. */
    function mirrorLevels() {
        if (!journal) return;

        if (
            !root.SignalBotNative ||
            !root.SignalBotNative.setSignalLevels
        ) {
            return;
        }

        try {
            // Açık sinyallerin tamamı aynalanır. Eskiden yalnızca
            // favoriler geçiyordu: bir coini analiz edip sinyal
            // üretildiğinde, coin favori değilse hedefine
            // ulaştığında hiçbir bildirim gelmiyordu.
            root.SignalBotNative.setSignalLevels(
                JSON.stringify(journal.openLevels())
            );
        } catch (error) {
            /* native köprü yoksa önemsiz */
        }
    }

    async function runScan() {
        try {
            const snapshot = await marketSnapshot(true);

            const tickers = snapshot.tickers || [];
            const currentTime = now();

            const gainers = snapshot.gainers.map((item) => item.symbol);
            const losers = snapshot.losers.map((item) => item.symbol);

            let produced = [];

            if (scanner.previousAt) {
                produced = detectAlerts(
                    scanner.previous,
                    tickers,
                    (currentTime - scanner.previousAt) / 1000,
                    {
                        gainers: gainers,
                        losers: losers,
                        previousGainers: scanner.previousGainers,
                        previousLosers: scanner.previousLosers,
                        watchlist: scanner.watchlist,
                    }
                );
            }

            // Açık sinyallerin hedefine ya da geçersizleme
            // seviyesine değildi mi: ek ağ isteği yapılmaz,
            // taramanın zaten çektiği fiyatlar kullanılır.
            produced = produced.concat(signalAlerts(tickers));

            produced.forEach((alert) => {
                scanner.sequence += 1;
                alert.id = scanner.sequence;
                alert.created_at = currentTime;
                scanner.alerts.push(alert);
            });

            scanner.alerts = keepFresh(scanner.alerts, currentTime);

            if (produced.length) persistAlerts();

            scanner.previous = {};

            tickers.forEach((ticker) => {
                scanner.previous[ticker.symbol] = ticker;
            });

            scanner.previousAt = currentTime;
            scanner.previousGainers = gainers;
            scanner.previousLosers = losers;
            scanner.lastRun = currentTime;
            scanner.error = "";

            return produced.length;
        } catch (error) {
            scanner.error = error.message;
            return 0;
        }
    }

    /* ----------------------------------------------------------
       Arka plan tam analizi: favoriler + bot tavsiyesi
       ----------------------------------------------------------

       Bot bugüne kadar yalnızca kullanıcının açtığı coini analiz
       ediyordu. Giriş bölgesi ancak tam analizden çıktığı için
       "şu an girilebilir" listesi de yalnızca elle açılmış
       coinleri tanıyabiliyordu.

       Havuz kullanıcının kendi seçimidir: favoriler ve botun iki
       tavsiyesi. İlk 20'yi taramak daha geniş bir liste verirdi
       ama tur başına iki katı istek demekti; kullanıcının
       umursadığı coinler zaten favorilerinde.

       Sıra sıra ilerler — bir turda hepsi birden analiz edilseydi
       on beş coin aynı anda ağa çıkardı. */
    const sweep = {
        timer: null,
        index: 0,
        busy: false,
        lastAt: {},
        lastClose: {},
    };

    /** Tarama diliminin bir mumu kaç milisaniyedir. */
    function sweepIntervalMs() {
        const minutes =
            config.intervalMinutes[config.defaultInterval] || 15;

        return minutes * 60000;
    }

    /** Şu an itibarıyla **kapanmış** son mumun açılış zamanı. */
    function lastClosedOpen(at) {
        const step = sweepIntervalMs();

        return Math.floor(at / step) * step - step;
    }

    /**
     * Bu coin yeniden analiz edilmeli mi?
     *
     * Analizin çıktısı ancak yeni bir mum kapandığında değişir.
     * Sabit süreli bir sayaç iki türlü de yanılır: erken sorarsa
     * istek boşa gider, geç sorarsa kapanmış mum beklemede
     * kalır. Ölçü saat değil, mumun kendisidir — odak ekranında
     * uygulanan kuralın aynısı.
     *
     * Taban süre yine de vardır: dakikalık dilimde mum sık
     * kapanır, aynı coin arka arkaya istenmesin.
     */
    function sweepDue(last, lastClosed, at, closed) {
        // Hiç analiz edilmemiş coin sıraya girer girmez okunur.
        if (!last) return true;

        if (at - last < config.sweepMinSeconds * 1000) return false;

        return closed > (lastClosed || 0);
    }

    /**
     * Tarama havuzunu kurar. Saf fonksiyon: önbelleğe bakmaz.
     *
     * Sıra bir öncelik sırasıdır; havuz dolduğunda sondaki
     * elenir.
     *
     *   1) Botun tavsiyesi — en taze aday odur.
     *   2) Favoriler — kullanıcının kendi seçimi.
     *   3) İlk 20 yükselen — kullanıcının zaten baktığı liste;
     *      yeni girişler çoğunlukla oradan çıkar.
     *
     * Üst sınır istek **hızını** belirlemez: hız adım
     * sıklığındadır (her adımda tek coin). Büyüyen havuz
     * yalnızca tam turu uzatır.
     */
    function buildSweepPool(picked, watchlist, gainers, limit) {
        const pool = [];

        const add = (symbol) => {
            if (!symbol) return;

            const upper = String(symbol).toUpperCase();

            if (pool.indexOf(upper) < 0) pool.push(upper);
        };

        if (picked) {
            add((picked.momentum || {}).symbol);
            add((picked.risky || {}).symbol);
        }

        (watchlist || []).forEach(add);
        (gainers || []).forEach((item) =>
            add(item && item.symbol ? item.symbol : item)
        );

        return pool.slice(0, Math.max(1, limit || 1));
    }

    function sweepPool() {
        const snapshot = caches.market.data;

        return buildSweepPool(
            caches.picks,
            scanner.watchlist,
            snapshot ? snapshot.gainers : [],
            config.sweepMaxSymbols
        );
    }

    /**
     * Havuzdaki sıradaki coini tam analizden geçirir.
     *
     * Analiz zaten önbellekli ve defter kaydı tekilleştiriliyor;
     * bu tur yalnızca sırayı çevirir. Hata olursa sessizce
     * geçilir — tarama kullanıcıyı bekletmiyor.
     */
    async function sweepStep() {
        if (sweep.busy) return;

        const pool = sweepPool();

        if (!pool.length) return;

        const at = now();
        const closed = lastClosedOpen(at);

        let symbol = null;

        /* Atlanan coin bir adım harcamaz: adım sıklığı gerçekten
           istek atılan coinler içindir. Sırayı çevirmek ağa
           çıkmaz, o yüzden bekletmesi de gerekmez. */
        for (let visited = 0; visited < pool.length; visited += 1) {
            if (sweep.index >= pool.length) sweep.index = 0;

            const candidate = pool[sweep.index];

            sweep.index = (sweep.index + 1) % pool.length;

            if (
                sweepDue(
                    sweep.lastAt[candidate],
                    sweep.lastClose[candidate],
                    at,
                    closed
                )
            ) {
                symbol = candidate;
                break;
            }
        }

        if (!symbol) return;

        sweep.busy = true;

        try {
            await coinDetail(symbol, config.defaultInterval, {
                news: false,
            });

            sweep.lastAt[symbol] = now();
            sweep.lastClose[symbol] = closed;
        } catch (error) {
            /* bir coin alınamadıysa sıradakine geçilir */
        } finally {
            sweep.busy = false;
        }
    }

    function startSweep() {
        if (sweep.timer) return;

        sweep.timer = setInterval(
            sweepStep,
            config.sweepStepSeconds * 1000
        );
    }

    function stopSweep() {
        clearInterval(sweep.timer);
        sweep.timer = null;
    }

    function startScanner() {
        if (scanner.timer) return;

        restoreAlerts();
        runScan();

        scanner.timer = setInterval(
            runScan,
            config.alerts.scanSeconds * 1000
        );

        startSweep();
    }

    function alerts(since) {
        since = since || 0;

        restoreAlerts();

        scanner.alerts = keepFresh(
            scanner.alerts,
            binance.exchangeNowMs()
        );

        const items = scanner.alerts
            .filter((alert) => alert.id > since)
            .slice()
            .reverse()
            .slice(0, 40);

        return {
            alerts: items,
            latest_id: scanner.sequence,
            watchlist: scanner.watchlist.slice(),
            last_run: scanner.lastRun,
            error: scanner.error,
        };
    }

    function setWatchlist(symbols) {
        scanner.watchlist = (symbols || [])
            .filter(Boolean)
            .map((symbol) => String(symbol).toUpperCase());

        if (root.SignalBotNative && root.SignalBotNative.setWatchlist) {
            try {
                root.SignalBotNative.setWatchlist(
                    scanner.watchlist.join(",")
                );
            } catch (error) {
                /* native köprü yoksa önemsiz */
            }
        }

        mirrorLevels();

        return { watchlist: scanner.watchlist.slice() };
    }

    function clearAlerts() {
        scanner.alerts = [];
        persistAlerts();

        return { cleared: true };
    }

    // ------------------------------------------------------------
    // Canlı akış
    // ------------------------------------------------------------

    function startMarketStream() {
        if (!stream || !stream.isSupported() || streams.market) {
            return false;
        }

        streams.market = stream.createConnection(
            ["!ticker@arr"],
            onMarketMessage,
            (state) => {
                streams.marketOpen = state === "open";
            }
        );

        return true;
    }

    function onMarketMessage(message) {
        const rows = Array.isArray(message.data)
            ? message.data
            : [message.data];

        const meta = binance.symbolMetaCache.meta;

        let touched = 0;

        rows.forEach((row) => {
            const info = meta[row.s];

            if (!info) return;

            const ticker = stream.tickerFromStream(row, info);

            if (!(ticker.price > 0)) return;

            caches.tickerMap[ticker.symbol] = ticker;
            touched += 1;
        });

        if (touched) {
            streams.marketAt = now();
            streams.marketOpen = true;
        }
    }

    /**
     * Odaklanılan coin için canlı akış.
     *
     * Fiyat, emir defteri, işlemler ve seçili mum anında gelir;
     * arayüz her saniye sormaz.
     */
    function startFocusStream(symbol, interval, handler) {
        stopFocusStream();

        if (!stream || !stream.isSupported()) return false;

        symbol = symbol.toUpperCase();
        interval = normalizeInterval(interval);

        const lower = symbol.toLowerCase();

        streams.focusSymbol = symbol;
        streams.focusInterval = interval;
        streams.trades = [];

        // Akış okuması coin başına sıfırlanır.
        if (streams.tracker) streams.tracker.reset();

        streams.focus = stream.createConnection(
            [
                lower + "@kline_" + interval,
                lower + "@depth20",
                lower + "@aggTrade",
                lower + "@ticker",
            ],
            (message) => onFocusMessage(symbol, message, handler),
            (state) => {
                streams.focusOpen = state === "open";
            }
        );

        return true;
    }

    function onFocusMessage(symbol, message, handler) {
        if (streams.focusSymbol !== symbol) return;

        const data = message.data;

        if (!data || !handler) return;

        const event = data.e;

        if (event === "kline") {
            handler({ candle: stream.candleFromStream(data) });
            return;
        }

        if (event === "24hrTicker") {
            const meta = binance.symbolMetaCache.meta[symbol];

            handler({ ticker: stream.tickerFromStream(data, meta) });
            return;
        }

        if (event === "aggTrade") {
            const trade = stream.tradeFromStream(data);

            if (streams.tracker) {
                streams.tracker.pushTrade(trade, binance.exchangeNowMs());
            }

            streams.trades.unshift(trade);

            if (streams.trades.length > 120) {
                streams.trades.length = 120;
            }

            handler({
                trades: streams.trades.slice(0, 25),
                trade_summary: binance.summarizeTrades(streams.trades),
            });

            return;
        }

        // Derinlik akışında olay adı yoktur.
        if (data.bids || data.b) {
            const book = stream.orderBookFromStream(
                data,
                binance.summarizeOrderBook
            );

            if (streams.tracker) {
                streams.tracker.pushDepth(book, binance.exchangeNowMs());
            }

            handler({
                order_book: book,
                tape: tapeSummary(),
            });
        }
    }

    function stopFocusStream() {
        if (streams.focus) {
            streams.focus.close();
        }

        streams.focus = null;
        streams.focusOpen = false;
        streams.focusSymbol = "";
        streams.trades = [];
    }

    /** Toplanan akıştan manipülasyon okuması. */
    function tapeSummary() {
        if (!tape || !streams.tracker) return tape ? tape.empty() : null;

        return tape.interpret(
            streams.tracker.metrics(binance.exchangeNowMs())
        );
    }

    function streamStatus() {
        return {
            supported: Boolean(stream && stream.isSupported()),
            market_open: streams.marketOpen,
            market_age_ms: streams.marketAt ? now() - streams.marketAt : 0,
            focus_open: streams.focusOpen,
            focus_symbol: streams.focusSymbol,
            focus_interval: streams.focusInterval,
            tracked_symbols: Object.keys(caches.tickerMap).length,
        };
    }

    function health() {
        const horizons = {};

        config.horizonOrder.forEach((key) => {
            horizons[key] = {
                title: config.horizons[key].title,
                interval: config.horizons[key].interval,
                horizon: config.horizons[key].horizon,
            };
        });

        return {
            status: "ok",
            mode: "local",
            server_time: binance.exchangeNowMs(),
            // Saat borsayla senkron; arayüz yaşları bununla
            // hesaplar.
            clock: binance.clockStatus(),
            binance: binance.connectionStatus(),
            stream: streamStatus(),
            horizons: horizons,
            scanner: {
                last_run: scanner.lastRun,
                watchlist: scanner.watchlist.slice(),
                alert_count: scanner.alerts.length,
                error: scanner.error,
                interval_seconds: config.alerts.scanSeconds,
                running: Boolean(scanner.timer),
            },
        };
    }

    async function evaluateJournal() {
        if (!journal) return { evaluated: 0, closed: 0 };

        /* Ölçüm yalnızca **kapanmış** mumlarla yapılır.

           Buradaki sağlayıcı ham mum listesini veriyordu; oysa
           listenin sonundaki mum henüz oluşmakta ve yükseği ile
           düşüğü daha değişebilir. Sunucu tarafı onu
           `split_klines` ile ayıklıyordu, uygulama tarafı
           ayıklamıyordu: aynı kayıt iki motorda farklı
           sonuçlanıyordu. Ölçüldü — 600 kaydın 21'i (%3,5) farklı
           kapanıyor. */
        const result = await journal.evaluate(async (symbol, interval, limit) => {
            const candles = await binance.getKlines(
                symbol,
                interval,
                limit
            );

            return binance.splitKlines(
                candles,
                binance.exchangeNowMs()
            ).closed;
        });

        persistScorecard();

        return result;
    }

    /* Karne özeti cihaza yazılır (signals/scorecard.py). Orion'un
       denetim masası defteri ve bu özeti okur; ölçüm turu ve yeni
       kayıt sonrası tazelenir. */
    function persistScorecard() {
        if (!journal || !root.SBScorecard) return null;

        return root.SBScorecard.persist(
            journal.entries(),
            binance.exchangeNowMs()
        );
    }

    root.SBApi = {
        health: health,
        persistScorecard: persistScorecard,
        journalStats: () => (journal ? journal.stats() : null),

        /* Süzülmüş bir alt kümenin karnesi.

           İsabet ekranı süzgeç uygulayınca kartlar, grafikler ve
           listeler **aynı** veri anını ve kapsamı kullanmalı:
           ekran defteri bir kez okur, süzer ve ölçümü o alt küme
           üzerinden ister. */
        journalEntries: () => (journal ? journal.entries() : []),
        journalGroups: (entries) =>
            journal
                ? journal.groupSignals(entries || journal.entries())
                : [],
        journalStatsOf: (entries) =>
            journal ? journal.stats(entries || []) : null,

        /* Kağıt üzerinde al-sat: emir göndermez, defterden hesaplar.
           signals/paper.py -> ledger */
        paperLedger: (entries) =>
            journal && root.SBPaper
                ? root.SBPaper.ledger(entries || journal.entries())
                : null,

        /* Üç vadenin gölge hesabı: aynı defter, aynı maliyet; ayardaki
           vade değişmez, Trader'a aday gitmez. signals/paper.py -> compare_horizons */
        paperCompare: (entries) =>
            journal && root.SBPaper && root.SBPaper.compareHorizons
                ? root.SBPaper.compareHorizons(entries || journal.entries())
                : null,

        // Kayıt satırı da karneyle aynı mantığı okusun.
        wasEnterable: (entry) =>
            journal ? journal.wasEnterable(entry) : !!entry.entered,

        // Bir coinde botun geçmişi; odak ekranı için.
        symbolRecord: (symbol) =>
            journal ? journal.symbolRecord(journal.entries(), symbol) : null,
        evaluateJournal: evaluateJournal,
        clearJournal: () => (journal ? journal.clear() : null),
        startMarketStream: startMarketStream,
        startFocusStream: startFocusStream,
        tapeSummary: tapeSummary,
        stopFocusStream: stopFocusStream,
        streamStatus: streamStatus,
        onMarketMessage: onMarketMessage,
        market: () => marketSnapshot(false),
        coin: coinDetail,
        spark: spark,

        // Listede gösterilecek açık tahminler. Defter cihazda,
        // ağ isteği yok.
        openSignals: () => ({
            signals: journal.openSignals(),
            server_time: binance.exchangeNowMs(),
        }),

        /* Şu anda giriş bölgesinde olan coinler. Fiyatlar
           taramanın elindeki künyelerden gelir; ağa çıkılmaz. */
        enterableNow: () => {
            const prices = {};

            Object.keys(caches.tickerMap).forEach((symbol) => {
                prices[symbol] = caches.tickerMap[symbol].price;
            });

            return {
                coins: journal.enterableNow(journal.openSignals(), prices),
                pool: sweepPool(),
                server_time: binance.exchangeNowMs(),
            };
        },
        live: liveUpdate,
        book: bookUpdate,
        candles: candles,
        search: search,
        news: (symbol) =>
            engineNews ? engineNews.feed(symbol) : { items: [] },
        alerts: alerts,
        setWatchlist: setWatchlist,
        clearAlerts: clearAlerts,
        startScanner: startScanner,
        stopSweep: stopSweep,
        sweepPool: sweepPool,
        buildSweepPool: buildSweepPool,
        favoriteTickers: favoriteTickers,
        sweepDue: sweepDue,
        lastClosedOpen: lastClosedOpen,
        runScan: runScan,
        detectAlerts: detectAlerts,
        movementLabel: movementLabel,
        composeMarket: composeMarket,
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
