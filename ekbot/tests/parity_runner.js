/* Eşlik testi yardımcısı.

   stdin'den {mode, ...} JSON alır, motoru çalıştırır ve sonucu
   stdout'a JSON olarak yazar. Python tarafı aynı girdiyle kendi
   motorunu çalıştırıp sonuçları karşılaştırır. */

const fs = require("fs");
const path = require("path");
const vm = require("vm");

const ENGINE_DIR = path.join(__dirname, "..", "web", "engine");

// Basit depolama taklidi: defter modülü tarayıcıdaki gibi çalışsın.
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
    "binance.js",
    "lexicon.js",
    "translate.js",
    "journal.js",
    "paper.js",
    "scorecard.js",
].forEach((name) => {
    const file = path.join(ENGINE_DIR, name);

    if (fs.existsSync(file)) {
        vm.runInContext(fs.readFileSync(file, "utf8"), context, {
            filename: name,
        });
    }
});

const request = JSON.parse(fs.readFileSync(0, "utf8"));
const indicators = context.SBIndicators;

function indicatorReport(candles) {
    const closes = candles.map((candle) => candle.close);

    return {
        ema20: indicators.emaLast(closes, 20),
        ema50: indicators.emaLast(closes, 50),
        rsi: indicators.rsi(closes),
        stoch_rsi: indicators.stochasticRsi(closes),
        macd: indicators.macd(closes),
        atr: indicators.atr(candles),
        bollinger: indicators.bollinger(closes),
        squeeze: indicators.squeezeRatio(closes),
        adx: indicators.adx(candles),
        regression: indicators.linearRegression(closes.slice(-60)),
        volume_ratio: indicators.volumeRatio(candles),
        obv_trend: indicators.obvTrend(candles),
        taker: indicators.takerBuyRatio(candles),
        vwap: indicators.vwap(candles),
        profile: (function () {
            const profile = indicators.volumeProfile(candles);
            return {
                poc: profile.poc,
                value_high: profile.value_high,
                value_low: profile.value_low,
            };
        })(),
        swings: (function () {
            const swings = indicators.swingPoints(candles);
            return {
                highs: swings.highs.length,
                lows: swings.lows.length,
                clusters: indicators.clusterLevels(swings.highs).length,
            };
        })(),
        fibonacci: indicators.fibonacciLevels(candles).retracements,
        body: indicators.candleBodyStats(candles),
        support_resistance: indicators.supportResistance(candles),
    };
}

/* Sahte WebSocket ile bağlantı davranışını sınar:
   mesaj çözme, kapanınca yeniden bağlanma, kapatınca susma. */
function runConnection(request) {
    const stream = context.SBStream;
    const opened = [];
    const received = [];
    const statuses = [];

    let current = null;

    class FakeSocket {
        constructor(url) {
            this.url = url;
            this.readyState = 0;
            opened.push(url);
            current = this;
        }

        open() {
            this.readyState = 1;
            if (this.onopen) this.onopen();
        }

        push(payload) {
            if (this.onmessage) {
                this.onmessage({ data: JSON.stringify(payload) });
            }
        }

        drop() {
            this.readyState = 3;
            if (this.onclose) this.onclose();
        }

        close() {
            this.readyState = 3;
        }
    }

    context.WebSocket = FakeSocket;
    global.WebSocket = FakeSocket;

    const connection = stream.createConnection(
        request.streams,
        (message) => received.push(message),
        (state) => statuses.push(state)
    );

    current.open();
    request.messages.forEach((message) => current.push(message));

    const openBeforeDrop = connection.isOpen();

    // Bağlantı düşerse yeniden denenmeli.
    current.drop();

    const socketsAfterDrop = opened.length;

    connection.close();

    return {
        opened: opened,
        received: received,
        statuses: statuses,
        open_before_drop: openBeforeDrop,
        sockets_after_drop: socketsAfterDrop,
    };
}

function runStream(request) {
    const stream = context.SBStream;

    if (request.operation === "url") {
        return {
            single: stream.buildStreamUrl(request.streams, 0),
            combined: stream.buildStreamUrl(
                request.streams.concat(["extra@ticker"]),
                0
            ),
            rotated: stream.buildStreamUrl(request.streams, 1),
        };
    }

    if (request.operation === "ticker") {
        return stream.tickerFromStream(request.payload, request.meta);
    }

    if (request.operation === "candle") {
        return stream.candleFromStream(request.payload);
    }

    if (request.operation === "trade") {
        return stream.tradeFromStream(request.payload);
    }

    if (request.operation === "unwrap") {
        return stream.unwrap(request.payload);
    }

    if (request.operation === "picks") {
        return context.SBPicks.buildPicks(
            request.tickers,
            request.exclude || []
        );
    }

    if (request.operation === "flow") {
        return context.SBPicks.moneyFlow(request.tickers);
    }

    if (request.operation === "patterns") {
        return context.SBPatterns.detect(request.candles);
    }

    if (request.operation === "context") {
        return context.SBFutures.buildContext({
            premium: request.premium,
            openInterestHistory: request.open_interest_history,
            longShort: request.long_short,
            change24h: request.change_24h || 0,
        });
    }

    if (request.operation === "connection") {
        return runConnection(request);
    }

    if (request.operation === "merge") {
        const candles = request.candles.slice();

        request.updates.forEach((candle) => {
            stream.mergeCandle(candles, candle);
        });

        return { candles: candles, count: candles.length };
    }

    throw new Error("bilinmeyen akış işlemi: " + request.operation);
}

/* Akış toplayıcısı: derinlik görüntüleri ve işlemler sırayla
   verilir, sonunda ölçüm döner. */
function runTape(request) {
    const tape = context.SBTape;

    if (request.operation === "interpret") {
        return tape.interpret(request.metrics);
    }

    if (request.operation === "track") {
        const tracker = tape.createTracker(request.options || {});

        request.events.forEach((event) => {
            if (event.type === "depth") {
                tracker.pushDepth(event.book, event.at);
            } else {
                tracker.pushTrade(event.trade, event.at);
            }
        });

        const metrics = tracker.metrics(request.now);

        return {
            metrics: metrics,
            reading: tape.interpret(metrics),
        };
    }

    if (request.operation === "patterns") {
        return context.SBPatterns.detect(request.candles);
    }

    if (request.operation === "picks") {
        return context.SBPicks.buildPicks(
            request.tickers,
            request.exclude || []
        );
    }

    if (request.operation === "flow") {
        return context.SBPicks.moneyFlow(request.tickers);
    }

    if (request.operation === "quotes") {
        return context.SBQuotes.build(request.rows);
    }

    if (request.operation === "timeframes") {
        return context.SBTimeframes.build(
            request.candles_by_interval,
            request.order || null
        );
    }

    if (request.operation === "quote_symbol") {
        return {
            formatted: request.styles.map((style) =>
                context.SBQuotes.formatSymbol(request.symbol, style)
            ),
        };
    }

    throw new Error("bilinmeyen akış işlemi: " + request.operation);
}

function runJournal(request) {
    const journal = context.SBJournal;

    if (request.operation === "resolve") {
        return journal.resolve(
            request.entry,
            request.candles,
            request.now
        );
    }

    if (request.operation === "bucket") {
        return {
            buckets: request.values.map((value) =>
                journal.bucketOf(value)
            ),
        };
    }

    if (request.operation === "record") {
        journal.clear();

        const first = journal.record(request.detail, request.now);
        const second = journal.record(request.detail, request.now);

        return {
            first: first.length,
            second: second.length,
            entries: journal.entries(),
        };
    }

    if (request.operation === "covers") {
        return {
            covers: journal.coversWindow(
                request.entry,
                request.candles
            ),
        };
    }

    if (request.operation === "stats") {
        journal.clear();

        memoryStorage.setItem(
            "signalbot.journal",
            JSON.stringify(request.entries)
        );

        return journal.stats();
    }

    if (request.operation === "enterable_now") {
        return {
            coins: journal.enterableNow(
                request.signals,
                request.prices
            ),
        };
    }

    if (request.operation === "symbol_record") {
        journal.clear();

        memoryStorage.setItem(
            "signalbot.journal",
            JSON.stringify(request.entries)
        );

        return journal.symbolRecord(journal.entries(), request.symbol);
    }

    if (request.operation === "open_signals") {
        journal.clear();

        memoryStorage.setItem(
            "signalbot.journal",
            JSON.stringify(request.entries)
        );

        return journal.openSignals();
    }

    if (request.operation === "levels") {
        journal.clear();

        memoryStorage.setItem(
            "signalbot.journal",
            JSON.stringify(request.entries)
        );

        return { levels: journal.openLevels() };
    }

    if (request.operation === "level_alerts") {
        const seen = new Set(request.notified || []);

        return {
            alerts: journal.levelAlerts(
                request.levels,
                request.prices,
                request.now,
                seen
            ),
        };
    }

    throw new Error("bilinmeyen defter işlemi: " + request.operation);
}

function runClock(request) {
    const clock = context.SBClock;

    clock.reset();

    if (request.operation === "apply") {
        return {
            results: request.samples.map((sample) => {
                clock.reset();

                const state = clock.apply(
                    sample.server_ms,
                    sample.started_ms,
                    sample.finished_ms
                );

                return {
                    skew_ms: state.skew_ms,
                    measured: state.measured,
                };
            }),
        };
    }

    if (request.operation === "unmeasured_is_device_time") {
        return { same: clock.nowMs() - clock.deviceNowMs() };
    }

    throw new Error("bilinmeyen saat işlemi: " + request.operation);
}

function runTranslate(request) {
    const translate = context.SBTranslate;

    return {
        results: request.titles.map((title) => ({
            label: translate.label(title, request.tone || "").text,
            tone: translate.label(title, request.tone || "").tone,
            assets: translate.detectAssets(title),
            translated: translate.translate(title),
            glossed: translate.gloss(title),
        })),
    };
}

function runQuality(request) {
    const quality = context.SBQuality;

    if (request.operation === "confidence") {
        return quality.dataConfidence(
            request.reports,
            request.quotes || null,
            request.clock || null,
            request.order_book || null
        );
    }

    if (request.operation === "outliers") {
        return quality.trueRangeOutliers(request.candles);
    }

    if (request.operation === "robust_atr") {
        return {
            atr: context.SBIndicators.atr(request.candles),
            robust: quality.robustAtr(request.candles),
        };
    }

    if (request.operation === "repair") {
        const result = quality.repairCandles(request.candles);

        return {
            report: result.report,
            candles: result.candles,
        };
    }

    if (request.operation === "contiguous_tail") {
        const result = quality.contiguousTail(
            request.candles,
            request.step_ms,
            request.minimum
        );

        return {
            report: result.report,
            open_times: result.candles.map((candle) => candle.open_time),
        };
    }

    if (request.operation === "confidence") {
        return quality.dataConfidence(
            request.reports,
            request.quotes || null,
            request.clock || null
        );
    }

    if (request.operation === "ceilings") {
        return {
            confidence: request.scores.map((score) =>
                quality.confidenceCeiling(score)
            ),
            probability: request.scores.map((score) =>
                quality.probabilityCeiling(score)
            ),
        };
    }

    throw new Error("bilinmeyen kalite işlemi: " + request.operation);
}

let output;

if (request.mode === "indicators") {
    output = indicatorReport(request.candles);
} else if (request.mode === "forecast") {
    output = context.SBForecast.forecastAll({
        symbol: request.symbol || "TESTUSDT",
        candlesByInterval: request.candles_by_interval,
        orderBook: request.order_book || null,
        tradeSummary: request.trade_summary || null,
        change24h: request.change_24h || 0,
        futures: request.futures || null,
        tape: request.tape || null,
        horizons: request.horizons,
        horizonOrder: request.horizon_order,
        intervalMinutes: request.interval_minutes,
    });
} else if (request.mode === "rules") {
    output = context.SBRules.evaluate({
        ticker: request.ticker,
        forecast: request.forecast,
        orderBook: request.order_book || null,
        qualityReports: request.quality_reports || [],
        futures: request.futures || null,
        tape: request.tape || null,
        quotes: request.quotes || null,
        timeframes: request.timeframes || null,
        dataConfidence: request.data_confidence || null,
        config: request.config,
    });
} else if (request.mode === "confirmation") {
    output = { summary: context.SBRules.confirmationSummary(request.checks) };
} else if (request.mode === "stream") {
    output = runStream(request);
} else if (request.mode === "risk_reward") {
    output = {
        rows: request.rows.map((row) =>
            context.SBForecast.riskReward(
                row.price,
                row.target,
                row.invalidation
            )
        ),
    };
} else if (request.mode === "journal") {
    output = runJournal(request);
} else if (request.mode === "clock") {
    output = runClock(request);
} else if (request.mode === "translate") {
    output = runTranslate(request);
} else if (request.mode === "quality") {
    output = runQuality(request);
} else if (request.mode === "sanitize") {
    if (request.operation === "klines") {
        const candles = context.SBBinance.sanitizeKlines(request.rows);

        output = {
            kept: candles.length,
            dropped: candles.dropped || 0,
            open_times: candles.map((candle) => candle.open_time),
        };
    } else {
        const book = context.SBBinance.summarizeOrderBook(
            request.bids,
            request.asks
        );

        output = {
            best_bid: book.best_bid,
            best_ask: book.best_ask,
            spread_percent: book.spread_percent,
            imbalance: book.imbalance,
            crossed: book.crossed,
            dropped_levels: book.dropped_levels,
        };
    }
} else if (request.mode === "divergence") {
    output = context.SBIndicators.divergence(request.candles);
} else if (request.mode === "market_alignment") {
    output = context.SBIndicators.marketAlignment(
        request.candles,
        request.reference
    );
} else if (request.mode === "direction_label") {
    output = {
        labels: request.scores.map(
            (score) => context.SBForecast.directionLabel(score).label
        ),
    };
} else if (request.mode === "touch_probability") {
    output = {
        values: request.cases.map((item) =>
            context.SBForecast.touchProbability(
                item.distance,
                item.move,
                item.bias,
                item.direction,
                item.stop
            )
        ),
    };
} else if (request.mode === "market_structure") {
    output = context.SBIndicators.marketStructure(request.candles);
} else if (request.mode === "liquidity_sweep") {
    output = context.SBIndicators.liquiditySweep(request.candles);
} else if (request.mode === "picks") {
    let held = request.previous || null;
    const seen = [];

    request.rounds.forEach((tickers) => {
        held = context.SBPicks.buildPicks(
            tickers,
            request.exclude || [],
            held
        );

        seen.push({
            momentum: held.momentum ? held.momentum.symbol : null,
            risky: held.risky ? held.risky.symbol : null,
        });
    });

    output = { picks: seen };
} else if (request.mode === "sweep_pool") {
    output = {
        pool: context.SBApi.buildSweepPool(
            request.picks || null,
            request.watchlist || [],
            request.gainers || [],
            request.limit
        ),
    };
} else if (request.mode === "patterns") {
    output = {
        trends: request.indexes.map((index) =>
            context.SBPatterns.priorTrend(request.candles, index)
        ),
        thresholds: request.indexes.map((index) =>
            context.SBPatterns.trendThreshold(request.candles, index)
        ),
    };
} else if (request.mode === "scorecard") {
    output = context.SBScorecard.scorecard(request.entries, request.now);
} else if (request.mode === "paper") {
    output = context.SBPaper.ledger(request.entries, request.options || null);
} else if (request.mode === "paper_compare") {
    output = context.SBPaper.compareHorizons(request.entries, request.options || null);
} else if (request.mode === "tape") {
    output = runTape(request);
} else {
    throw new Error("bilinmeyen mod: " + request.mode);
}

process.stdout.write(JSON.stringify(output));
