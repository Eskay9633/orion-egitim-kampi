/* Emir akışı takibi ve manipülasyon okuması.

   Toplama burada yapılır: canlı derinlik görüntüleri ve
   gerçekleşen işlemler bir pencere boyunca biriktirilir, sonra
   ölçüme çevrilir. Yorum (signals/tape.py portu) aşağıda; iki
   motor aynı sayıya aynı yargıyı verir.

   Aranan kalıplar:
     emilim     — agresif taraf baskın ama fiyat kıpırdamıyor
     sahte duvar— büyük emir işlem görmeden kayboluyor
     buzdağı    — aynı seviye defalarca yeniden doluyor */

(function (root) {
    "use strict";

    const fixed = root.SBFormat.fixed;
    const roundTo = root.SBFormat.roundTo;

    const MIN_SAMPLES = 12;
    const MIN_TRADES = 40;
    const ABSORPTION_CVD = 15;
    const FLAT_PRICE = 0.05;
    const PASSIVE_DOMINANT = 60;
    const PULL_RATIO = 0.6;
    const ICEBERG_MIN = 2;

    const WINDOW_MS = 180000;
    const WALL_THRESHOLD = 2.5;
    const CONSUMED_SHARE = 0.4;
    const PRICE_TOLERANCE = 0.0005;

    function clamp(value, low, high) {
        return Math.max(low, Math.min(high, value));
    }

    function priceKey(price) {
        return Number(price).toPrecision(8);
    }

    // ------------------------------------------------------------
    // Toplayıcı
    // ------------------------------------------------------------

    function createTracker(options) {
        options = options || {};

        const windowMs = options.windowMs || WINDOW_MS;

        const state = {
            samples: 0,
            firstAt: 0,
            lastAt: 0,
            prices: [],
            trades: [],
            levels: {},
            walls: {},
            resolved: [],
        };

        function prune(now) {
            const limit = now - windowMs;

            state.prices = state.prices.filter(
                (point) => point.at >= limit
            );

            state.trades = state.trades.filter(
                (trade) => trade.at >= limit
            );

            state.resolved = state.resolved.filter(
                (wall) => wall.at >= limit
            );
        }

        function pushTrade(trade, now) {
            const at = now || trade.time || Date.now();

            state.trades.push({
                at: at,
                price: trade.price,
                quantity: trade.quantity,
                value: trade.quote_value,
                // side "buy" = agresif alıcı, karşısında pasif satıcı
                aggressive: trade.side,
            });

            const key = priceKey(trade.price);
            const level = state.levels[key] || {
                price: trade.price,
                displayedMax: 0,
                traded: 0,
                seen: 0,
            };

            level.traded += trade.quantity;
            state.levels[key] = level;

            state.prices.push({ at: at, price: trade.price });

            prune(at);
        }

        function tradedValueNear(price, since) {
            let total = 0;

            state.trades.forEach((trade) => {
                if (since && trade.at < since) return;

                const distance =
                    Math.abs(trade.price - price) / (price || 1);

                if (distance <= PRICE_TOLERANCE) {
                    total += trade.quantity;
                }
            });

            return total;
        }

        function pushDepth(book, now) {
            const at = now || Date.now();

            if (!book || !book.bids || !book.asks) return;

            state.samples += 1;
            state.lastAt = at;

            if (!state.firstAt) state.firstAt = at;

            const levels = book.bids.concat(book.asks);

            if (!levels.length) return;

            const average =
                levels.reduce((total, item) => total + item.value, 0) /
                levels.length;

            const present = {};

            const scan = (rows, side) => {
                rows.forEach((row) => {
                    const key = priceKey(row.price);
                    const levelKey = side + ":" + key;

                    const level = state.levels[key] || {
                        price: row.price,
                        displayedMax: 0,
                        traded: 0,
                        seen: 0,
                    };

                    level.displayedMax = Math.max(
                        level.displayedMax,
                        row.quantity
                    );

                    level.seen += 1;
                    level.side = side;
                    state.levels[key] = level;

                    if (average > 0 && row.value >= average * WALL_THRESHOLD) {
                        present[levelKey] = true;

                        const wall = state.walls[levelKey] || {
                            side: side,
                            price: row.price,
                            maxQuantity: 0,
                            firstAt: at,
                        };

                        wall.maxQuantity = Math.max(
                            wall.maxQuantity,
                            row.quantity
                        );

                        wall.lastAt = at;
                        state.walls[levelKey] = wall;
                    }
                });
            };

            scan(book.bids, "bid");
            scan(book.asks, "ask");

            // Kaybolan duvarlar: işlemle mi yendi, çekildi mi?
            Object.keys(state.walls).forEach((levelKey) => {
                if (present[levelKey]) return;

                const wall = state.walls[levelKey];

                const traded = tradedValueNear(wall.price, wall.firstAt);

                state.resolved.push({
                    at: at,
                    side: wall.side,
                    price: wall.price,
                    quantity: wall.maxQuantity,
                    consumed:
                        traded >= wall.maxQuantity * CONSUMED_SHARE,
                });

                delete state.walls[levelKey];
            });

            prune(at);
        }

        function metrics(now) {
            const at = now || Date.now();

            let buyValue = 0;
            let sellValue = 0;

            state.trades.forEach((trade) => {
                if (trade.aggressive === "buy") {
                    buyValue += trade.value;
                } else {
                    sellValue += trade.value;
                }
            });

            const totalValue = buyValue + sellValue;

            // Agresif alıcının karşısında pasif satıcı vardır.
            const passiveBuy = sellValue;
            const passiveSell = buyValue;

            const first = state.prices[0];
            const last = state.prices[state.prices.length - 1];

            const priceChange =
                first && last && first.price > 0
                    ? ((last.price - first.price) / first.price) * 100
                    : 0;

            let bidPulled = 0;
            let bidTotal = 0;
            let askPulled = 0;
            let askTotal = 0;

            state.resolved.forEach((wall) => {
                if (wall.side === "bid") {
                    bidTotal += 1;
                    if (!wall.consumed) bidPulled += 1;
                } else {
                    askTotal += 1;
                    if (!wall.consumed) askPulled += 1;
                }
            });

            let bidIceberg = 0;
            let askIceberg = 0;

            const icebergLevels = [];

            Object.keys(state.levels).forEach((key) => {
                const level = state.levels[key];

                if (!level.side || level.displayedMax <= 0) return;

                // Görünenin katı kadar işlem gördüyse arkada emir var.
                if (level.traded >= level.displayedMax * 2 && level.seen >= 3) {
                    icebergLevels.push({
                        price: level.price,
                        side: level.side,
                        displayed: level.displayedMax,
                        traded: level.traded,
                    });

                    if (level.side === "bid") {
                        bidIceberg += 1;
                    } else {
                        askIceberg += 1;
                    }
                }
            });

            icebergLevels.sort((a, b) => b.traded - a.traded);

            return {
                samples: state.samples,
                window_seconds: state.firstAt
                    ? Math.round((at - state.firstAt) / 1000)
                    : 0,
                trade_count: state.trades.length,
                buy_value: buyValue,
                sell_value: sellValue,
                cvd_value: buyValue - sellValue,
                cvd_percent: totalValue
                    ? ((buyValue - sellValue) / totalValue) * 100
                    : 0,
                price_change_percent: priceChange,
                passive_buy_percent: totalValue
                    ? (passiveBuy / (passiveBuy + passiveSell)) * 100
                    : 50,
                wall_samples: bidTotal + askTotal,
                bid_pull_ratio: bidTotal ? bidPulled / bidTotal : 0,
                ask_pull_ratio: askTotal ? askPulled / askTotal : 0,
                bid_iceberg: bidIceberg,
                ask_iceberg: askIceberg,
                iceberg_levels: icebergLevels.slice(0, 4),
            };
        }

        function reset() {
            state.samples = 0;
            state.firstAt = 0;
            state.lastAt = 0;
            state.prices = [];
            state.trades = [];
            state.levels = {};
            state.walls = {};
            state.resolved = [];
        }

        return {
            pushDepth: pushDepth,
            pushTrade: pushTrade,
            metrics: metrics,
            reset: reset,
            state: state,
        };
    }

    // ------------------------------------------------------------
    // Yorum — signals/tape.py ile birebir aynı
    // ------------------------------------------------------------

    function empty(reason) {
        return {
            available: false,
            reason: reason || "Akış verisi henüz toplanmadı.",
            score: 0,
            code: "unknown",
            label: "AKIŞ BEKLENİYOR",
            tone: "neutral",
            notes: [],
        };
    }

    function interpret(metrics) {
        if (!metrics) return empty();

        const samples = Number(metrics.samples || 0);
        const tradeCount = Number(metrics.trade_count || 0);

        // Emilim okuması işlemlerle hemen olgunlaşır; duvar ve
        // buzdağı okuması defterin zaman içindeki değişimini ister.
        const flowReady = tradeCount >= MIN_TRADES && samples >= 1;
        const bookReady = samples >= MIN_SAMPLES;

        if (!flowReady && !bookReady) {
            return empty(
                "Akış toplanıyor (" +
                    tradeCount +
                    "/" +
                    MIN_TRADES +
                    " işlem, " +
                    samples +
                    "/" +
                    MIN_SAMPLES +
                    " defter görüntüsü)."
            );
        }

        const cvd = Number(metrics.cvd_percent || 0);
        const move = Number(metrics.price_change_percent || 0);

        const passiveBuy =
            metrics.passive_buy_percent === undefined
                ? 50
                : Number(metrics.passive_buy_percent);

        const bidPull = Number(metrics.bid_pull_ratio || 0);
        const askPull = Number(metrics.ask_pull_ratio || 0);
        const wallSamples = Number(metrics.wall_samples || 0);

        const bidIceberg = Number(metrics.bid_iceberg || 0);
        const askIceberg = Number(metrics.ask_iceberg || 0);

        let score = 0;
        const notes = [];

        if (cvd >= ABSORPTION_CVD && move <= FLAT_PRICE) {
            score -= 0.4;
            notes.push(
                "Agresif alım baskın (%" +
                    fixed(cvd, 0) +
                    ") ama fiyat %" +
                    fixed(move, 2) +
                    " kıpırdadı: alımlar emiliyor, karşıda satan var."
            );
        } else if (cvd <= -ABSORPTION_CVD && move >= -FLAT_PRICE) {
            score += 0.4;
            notes.push(
                "Agresif satış baskın (%" +
                    fixed(Math.abs(cvd), 0) +
                    ") ama fiyat %" +
                    fixed(move, 2) +
                    " düşmedi: satışlar emiliyor, karşıda alan var."
            );
        }

        if (passiveBuy >= PASSIVE_DOMINANT && move <= FLAT_PRICE) {
            score += 0.2;
            notes.push(
                "Likiditenin %" +
                    fixed(passiveBuy, 0) +
                    "'i alış tarafından veriliyor: sessiz toplama."
            );
        } else if (
            passiveBuy <= 100 - PASSIVE_DOMINANT &&
            move >= -FLAT_PRICE
        ) {
            score -= 0.2;
            notes.push(
                "Likiditenin %" +
                    fixed(100 - passiveBuy, 0) +
                    "'i satış tarafından veriliyor: sessiz dağıtım."
            );
        }

        if (bookReady && wallSamples >= 3) {
            if (askPull >= PULL_RATIO) {
                score += 0.2;
                notes.push(
                    "Satış duvarlarının %" +
                        fixed(askPull * 100, 0) +
                        "'i işlem görmeden çekildi: direnç sahte."
                );
            }

            if (bidPull >= PULL_RATIO) {
                score -= 0.2;
                notes.push(
                    "Alış duvarlarının %" +
                        fixed(bidPull * 100, 0) +
                        "'i işlem görmeden çekildi: destek sahte."
                );
            }
        }

        if (bookReady && bidIceberg >= ICEBERG_MIN) {
            score += 0.25;
            notes.push(
                bidIceberg +
                    " alış seviyesi tekrar tekrar dolduruldu: gizli alıcı."
            );
        }

        if (bookReady && askIceberg >= ICEBERG_MIN) {
            score -= 0.25;
            notes.push(
                askIceberg +
                    " satış seviyesi tekrar tekrar dolduruldu: gizli satıcı."
            );
        }

        score = clamp(score, -1, 1);

        let code;
        let label;
        let tone;

        if (score >= 0.35) {
            code = "accumulation";
            label = "GİZLİ ALIM";
            tone = "positive";
        } else if (score <= -0.35) {
            code = "distribution";
            label = "GİZLİ SATIŞ";
            tone = "danger";
        } else if (bookReady && askPull >= PULL_RATIO && wallSamples >= 3) {
            code = "fake_resistance";
            label = "SAHTE DİRENÇ";
            tone = "warning";
        } else if (bookReady && bidPull >= PULL_RATIO && wallSamples >= 3) {
            code = "fake_support";
            label = "SAHTE DESTEK";
            tone = "warning";
        } else {
            code = "normal";
            label = "AKIŞ NORMAL";
            tone = "neutral";
        }

        if (!notes.length) {
            notes.push(
                "Görünen defter ile gerçekleşen işlemler uyumlu; " +
                    "belirgin bir oyun yok."
            );
        }

        return {
            available: true,
            score: score,
            code: code,
            label: label,
            tone: tone,
            notes: notes,
            samples: samples,
            trade_count: tradeCount,
            book_ready: bookReady,
            cvd_percent: cvd,
            price_change_percent: move,
            passive_buy_percent: passiveBuy,
        };
    }

    root.SBTape = {
        createTracker: createTracker,
        interpret: interpret,
        empty: empty,
        MIN_SAMPLES: MIN_SAMPLES,
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
