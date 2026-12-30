/* Hedef bölgesi tahmin motoru — signals/forecast.py portu.

   Mum yapısı + hacim + emir defterini birlikte değerlendirir ve
   her vade için yön olasılığı, hedef bölgeleri, senaryo sınırı ve
   güven skoru üretir. */

(function (root) {
    "use strict";

    const indicators = root.SBIndicators;
    const patterns = root.SBPatterns;
    const fixed = root.SBFormat.fixed;

    const roundTo = root.SBFormat.roundTo;

    const MIN_CANDLES = 60;

    function clamp(value, low, high) {
        return Math.max(low, Math.min(high, value));
    }

    function erf(value) {
        // Abramowitz & Stegun 7.1.26 — Python'un math.erf'i ile
        // 1e-7 mertebesinde uyumlu.
        const sign = value < 0 ? -1 : 1;
        const x = Math.abs(value);

        const t = 1 / (1 + 0.3275911 * x);

        const y =
            1 -
            ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t -
                0.284496736) *
                t +
                0.254829592) *
                t *
                Math.exp(-x * x);

        return sign * y;
    }

    function normalCdf(value) {
        return 0.5 * (1 + erf(value / Math.sqrt(2)));
    }

    /* Tek bir bariyere vade içinde dokunma olasılığı.

       Sürüklenmeli Brown hareketinin tepe dağılımı:
       1 - Φ((d-μ)/σ) + exp(2μd/σ²)·Φ((-d-μ)/σ)

       signals/forecast.py -> barrier_touch */
    function barrierTouch(distancePercent, expectedMovePercent, driftPercent) {
        if (expectedMovePercent <= 0) return 0;
        if (distancePercent <= 0) return 1;

        const sigma = expectedMovePercent;

        const first =
            1 - normalCdf((distancePercent - driftPercent) / sigma);

        // Üstel taşmayı engelle; o uçta ikinci terim baskındır.
        const power = clamp(
            (2 * driftPercent * distancePercent) / (sigma * sigma),
            -60,
            60
        );

        const second =
            Math.exp(power) *
            normalCdf((-distancePercent - driftPercent) / sigma);

        return clamp(first + second, 0, 1);
    }

    /* Hedefe geçersizlemeden önce varma payı (kumarbazın iflası).
       signals/forecast.py -> race_share */
    function raceShare(targetPercent, stopPercent, theta) {
        if (targetPercent <= 0) return 1;
        if (stopPercent <= 0) return 0;

        if (Math.abs(theta) < 1e-9) {
            return stopPercent / (targetPercent + stopPercent);
        }

        // Üstel taşmayı engelle: uçlarda sonuç zaten oturur.
        const up = clamp(-theta * targetPercent, -30, 30);
        const down = clamp(theta * stopPercent, -30, 30);

        const denominator = Math.exp(up) - Math.exp(down);

        if (Math.abs(denominator) < 1e-12) {
            return stopPercent / (targetPercent + stopPercent);
        }

        return clamp((1 - Math.exp(down)) / denominator, 0, 1);
    }

    /* Hedefe **geçersizlemeden önce** ulaşma olasılığı.

       Eskiden yalnızca "hedefe dokunulur mu" ölçülüyordu; oysa
       defter bir yarış görür (journal.resolve): sınır önce
       kırılırsa kayıt tutmadı sayılır. Tek bariyerli olasılık her
       zaman bu yarıştan büyüktür — bot ölçüldüğünden başka bir
       sayı söylüyordu.

       signals/forecast.py -> touch_probability */
    function touchProbability(
        distancePercent,
        expectedMovePercent,
        bias,
        direction,
        stopPercent
    ) {
        stopPercent = stopPercent || 0;

        if (expectedMovePercent <= 0) return 0;
        if (distancePercent <= 0) return 95;

        let drift = expectedMovePercent * (bias / 100) * 0.5;

        if (direction === "down") drift = -drift;

        const reach = barrierTouch(
            distancePercent,
            expectedMovePercent,
            drift
        );

        if (stopPercent <= 0) {
            return roundTo(clamp(reach * 100, 3, 95), 1);
        }

        const theta =
            (2 * drift) / (expectedMovePercent * expectedMovePercent);

        const share = raceShare(distancePercent, stopPercent, theta);

        /* İki **gerçek üst sınırın** küçüğü: hedefe hiç
           dokunulmuyorsa önce de dokunulamaz; sınırsız sürede
           bile hedefe önce varma payı bu kadardır. */
        return roundTo(clamp(Math.min(reach, share) * 100, 3, 95), 1);
    }

    function horizonDurationText(interval, horizon, intervalMinutes) {
        const minutes = (intervalMinutes[interval] || 15) * horizon;

        if (minutes < 60) return "~" + minutes + " dakika";

        const hours = minutes / 60;

        if (hours < 48) return "~" + fixed(hours, 0) + " saat";

        return "~" + fixed(hours / 24, 0) + " gün";
    }

    // ------------------------------------------------------------
    // Seviye toplama
    // ------------------------------------------------------------

    function mergeLevels(levels, tolerancePercent) {
        tolerancePercent =
            tolerancePercent === undefined ? 0.45 : tolerancePercent;

        if (!levels.length) return [];

        const ordered = levels.slice().sort((a, b) => a.price - b.price);
        const merged = [];

        ordered.forEach((level) => {
            if (merged.length) {
                const current = merged[merged.length - 1];

                if (
                    current.price > 0 &&
                    (Math.abs(level.price - current.price) /
                        current.price) *
                        100 <=
                        tolerancePercent
                ) {
                    const totalStrength =
                        current.strength + level.strength;

                    current.price =
                        (current.price * current.strength +
                            level.price * level.strength) /
                        (totalStrength || 1);

                    current.strength = totalStrength;

                    const sources = new Set(
                        current.sources.concat(level.sources)
                    );

                    current.sources = Array.from(sources).sort();

                    return;
                }
            }

            merged.push({
                price: level.price,
                strength: level.strength,
                sources: level.sources.slice(),
            });
        });

        return merged;
    }

    function collectLevels(candles, price, orderBook, orderbookWeight) {
        const levels = [];

        const swings = indicators.swingPoints(candles, 3);

        indicators.clusterLevels(swings.highs).forEach((cluster) => {
            levels.push({
                price: cluster.price,
                strength: 1 + 0.5 * (cluster.touches - 1),
                sources: ["Tepe bölgesi"],
            });
        });

        indicators.clusterLevels(swings.lows).forEach((cluster) => {
            levels.push({
                price: cluster.price,
                strength: 1 + 0.5 * (cluster.touches - 1),
                sources: ["Dip bölgesi"],
            });
        });

        const profile = indicators.volumeProfile(candles);

        levels.push({
            price: profile.poc,
            strength: 2,
            sources: ["Hacim yoğunluğu (POC)"],
        });

        levels.push({
            price: profile.value_high,
            strength: 1.4,
            sources: ["Değer alanı tavanı"],
        });

        levels.push({
            price: profile.value_low,
            strength: 1.4,
            sources: ["Değer alanı tabanı"],
        });

        const bands = indicators.bollinger(
            candles.map((candle) => candle.close)
        );

        levels.push({
            price: bands.upper,
            strength: 0.9,
            sources: ["Bollinger üst bant"],
        });

        levels.push({
            price: bands.lower,
            strength: 0.9,
            sources: ["Bollinger alt bant"],
        });

        const fibonacci = indicators.fibonacciLevels(candles);

        Object.keys(fibonacci.retracements || {}).forEach((name) => {
            levels.push({
                price: fibonacci.retracements[name],
                strength: 0.8,
                sources: ["Fib " + name],
            });
        });

        Object.keys(fibonacci.extensions || {}).forEach((name) => {
            levels.push({
                price: fibonacci.extensions[name],
                strength: 0.7,
                sources: ["Fib uzantı " + name],
            });
        });

        if (fibonacci.high) {
            levels.push({
                price: fibonacci.high,
                strength: 1.6,
                sources: ["Dönem zirvesi"],
            });
        }

        if (fibonacci.low) {
            levels.push({
                price: fibonacci.low,
                strength: 1.6,
                sources: ["Dönem dibi"],
            });
        }

        if (orderBook && orderbookWeight > 0) {
            (orderBook.ask_walls || []).forEach((wall) => {
                levels.push({
                    price: wall.price,
                    strength:
                        clamp(wall.ratio * 0.6, 0.5, 3) * orderbookWeight,
                    sources: ["Satış duvarı"],
                });
            });

            (orderBook.bid_walls || []).forEach((wall) => {
                levels.push({
                    price: wall.price,
                    strength:
                        clamp(wall.ratio * 0.6, 0.5, 3) * orderbookWeight,
                    sources: ["Alış duvarı"],
                });
            });
        }

        const merged = mergeLevels(
            levels.filter((level) => level.price > 0)
        );

        const above = merged
            .filter((level) => level.price > price * 1.0005)
            .sort((a, b) => a.price - b.price);

        const below = merged
            .filter((level) => level.price < price * 0.9995)
            .sort((a, b) => b.price - a.price);

        return {
            above: above,
            below: below,
            profile: profile,
            bands: bands,
            fibonacci: fibonacci,
        };
    }

    // ------------------------------------------------------------
    // Yön eğilimi
    // ------------------------------------------------------------

    function buildBias(options) {
        const candles = options.candles;
        const price = options.price;
        const orderBook = options.orderBook;
        const tradeSummary = options.tradeSummary;
        const orderbookWeight = options.orderbookWeight;
        const change24h = options.change24h;
        const profile = options.profile;
        const bands = options.bands;
        const futures = options.futures;
        const tape = options.tape;
        const market = options.market;

        const closes = candles.map((candle) => candle.close);

        const ema20 = indicators.emaLast(closes, 20);
        const ema50 = indicators.emaLast(closes, 50);

        const ema200 = indicators.emaLast(
            closes,
            Math.min(200, Math.max(50, Math.floor(closes.length / 2)))
        );

        const rsiValue = indicators.rsi(closes);
        const stoch = indicators.stochasticRsi(closes);
        const macdValues = indicators.macd(closes);
        const trendStrength = indicators.adx(candles);
        const regression = indicators.linearRegression(closes.slice(-60));
        const volumeStrength = indicators.volumeRatio(candles);
        const obv = indicators.obvTrend(candles);
        const taker = indicators.takerBuyRatio(candles);
        const vwapValue = indicators.vwap(candles);
        const body = indicators.candleBodyStats(candles);
        const squeeze = indicators.squeezeRatio(closes);

        const imbalance = orderBook ? orderBook.imbalance || 0 : 0;
        const pressure = tradeSummary ? tradeSummary.pressure || 0 : 0;

        const factors = [];

        function add(name, value, weight, noteUp, noteDown) {
            const bounded = clamp(value, -1, 1);

            factors.push({
                name: name,
                value: bounded,
                weight: weight,
                score: bounded * weight,
                note: bounded >= 0 ? noteUp : noteDown,
            });
        }

        let alignment = 0;

        alignment += price > ema20 ? 0.3 : -0.3;
        alignment += ema20 > ema50 ? 0.35 : -0.35;
        alignment += ema50 > ema200 ? 0.35 : -0.35;

        add(
            "Trend dizilimi",
            alignment,
            18,
            "EMA dizilimi yukarı yönü destekliyor.",
            "EMA dizilimi aşağı yönü destekliyor."
        );

        add(
            "Fiyat eğimi",
            regression.slope_percent * 6 * (0.4 + regression.r2),
            12,
            "Fiyat kanalı yukarı eğimli.",
            "Fiyat kanalı aşağı eğimli."
        );

        const macdScale = Math.max(price * 0.004, 1e-9);

        add(
            "MACD momentumu",
            (macdValues.histogram + macdValues.slope * 0.5) / macdScale,
            10,
            "MACD momentumu pozitif.",
            "MACD momentumu negatif."
        );

        let rsiScore;
        let rsiUp;
        let rsiDown;

        if (rsiValue >= 78) {
            rsiScore = -0.6;
            rsiUp = "RSI aşırı alımda, yukarı alan daralıyor.";
            rsiDown = rsiUp;
        } else if (rsiValue <= 22) {
            rsiScore = 0.5;
            rsiUp = "RSI aşırı satımda, tepki ihtimali var.";
            rsiDown = rsiUp;
        } else {
            rsiScore = (rsiValue - 50) / 25;
            rsiUp = "RSI 50 üzerinde.";
            rsiDown = "RSI 50 altında.";
        }

        add("RSI", rsiScore, 9, rsiUp, rsiDown);

        add(
            "Stokastik RSI",
            ((stoch - 50) / 50) * 0.6,
            4,
            "Stokastik RSI üst yarıda.",
            "Stokastik RSI alt yarıda."
        );

        const lastCandle = candles[candles.length - 1];

        const lastDirection =
            lastCandle.close >= lastCandle.open ? 1 : -1;

        add(
            "Hacim onayı",
            (volumeStrength - 1) * 0.8 * lastDirection,
            8,
            "Hareket hacimle destekleniyor.",
            "Satış tarafı hacimle destekleniyor."
        );

        add(
            "OBV birikimi",
            obv * 2.5,
            9,
            "Hacim birikimi alıcı tarafta.",
            "Hacim birikimi satıcı tarafta."
        );

        add(
            "Agresif alıcı",
            (taker - 0.5) * 12,
            8,
            "Piyasa emirleri alış tarafında yoğun.",
            "Piyasa emirleri satış tarafında yoğun."
        );

        add(
            "VWAP konumu",
            ((price - vwapValue) / Math.max(vwapValue, 1e-9)) * 40,
            6,
            "Fiyat VWAP üzerinde.",
            "Fiyat VWAP altında."
        );

        const poc = profile.poc || price;

        add(
            "Hacim profili",
            ((price - poc) / Math.max(poc, 1e-9)) * 25,
            6,
            "Fiyat hacim yoğunluğunun üzerinde.",
            "Fiyat hacim yoğunluğunun altında."
        );

        add(
            "Bant konumu",
            (0.5 - (bands.position === undefined ? 0.5 : bands.position)) *
                1.2,
            5,
            "Fiyat bandın alt yarısında, tepki alanı var.",
            "Fiyat bandın üst yarısında, geri çekilme riski var."
        );

        add(
            "Mum karakteri",
            (body.bullish_ratio - 0.5) * 2.4 +
                (body.lower_wick_ratio - body.upper_wick_ratio) * 1.5,
            6,
            "Mum gövdeleri ve fitiller alıcı lehine.",
            "Mum gövdeleri ve fitiller satıcı lehine."
        );

        if (orderbookWeight > 0 && orderBook) {
            add(
                "Order book dengesi",
                imbalance * 2.2,
                10 * orderbookWeight,
                "Emir defterinde alış derinliği baskın.",
                "Emir defterinde satış derinliği baskın."
            );

            add(
                "İşlem baskısı",
                pressure * 1.8,
                6 * orderbookWeight,
                "Son işlemlerde alıcı baskısı var.",
                "Son işlemlerde satıcı baskısı var."
            );
        }

        // Vadeli piyasa konumlanması (varsa)
        if (futures && futures.available) {
            add(
                "Vadeli konumlanma",
                Number(futures.bias || 0),
                9,
                "Vadeli taraf yukarı yönü destekliyor.",
                "Vadeli taraf aşağı yönü destekliyor."
            );
        }

        // Mum formasyonları
        const formations = patterns
            ? patterns.detect(candles)
            : { patterns: [], bias: 0, summary: "" };

        if (formations.patterns.length) {
            add(
                "Mum formasyonu",
                Number(formations.bias || 0),
                7,
                formations.summary,
                formations.summary
            );
        }

        // Emir akışı: görünen ile gerçekleşen ayrışması
        if (tape && tape.available) {
            add(
                "Emir akışı",
                Number(tape.score || 0),
                10,
                "Akış gizli alım gösteriyor.",
                "Akış gizli satış gösteriyor."
            );
        }

        /* Fiyat / momentum ayrışması.

           Fiyat yeni tepe yapıyor ama RSI ve MACD onu
           doğrulamıyorsa yükseliş kendi içinde zayıflıyor
           demektir. Göstergenin kendi değerinden ayrı bir
           bilgidir. */
        const split = indicators.divergence(candles);

        if (split.direction) {
            add(
                "Ayrışma",
                split.direction * split.strength,
                9,
                split.text,
                split.text
            );
        }

        /* Piyasa lokomotifi (BTC).

           Altcoinin kendi grafiği ne söylerse söylesin, BTC sert
           hareket ettiğinde çoğu parite onu takip eder.
           Korelasyon zayıfsa bu faktör hiç girmez — zorlama bir
           yön dayatılmaz. */
        if (market && market.direction) {
            add(
                "Piyasa lokomotifi",
                market.direction * market.strength,
                11,
                market.text,
                market.text
            );
        }

        /* Piyasa yapısı (HH/HL - LH/LL ve yapı kırılımı).

           Göstergeler fiyatın değerini okur; yapı fiyatın
           davranışını okur. Kırılım dönüşün en erken
           işaretidir. */
        const structure = indicators.marketStructure(candles);

        if (structure.direction) {
            add(
                "Piyasa yapısı",
                structure.direction * structure.strength,
                14,
                structure.text,
                structure.text
            );
        }

        /* Likidite süpürmesi.

           Seviyenin altına inip kapanışla geri dönen mum,
           "destek kırıldı" okumasının tam tersini söyler. */
        const swept = indicators.liquiditySweep(candles);

        if (swept.direction) {
            add(
                "Likidite süpürmesi",
                swept.direction * swept.strength,
                7,
                swept.text,
                swept.text
            );
        }

        if (Math.abs(change24h) >= 12) {
            add(
                "24s uzama",
                change24h > 0 ? -0.8 : 0.5,
                8,
                "24 saatlik hareket aşırı uzamış.",
                "24 saatlik düşüş aşırı uzamış, tepki gelebilir."
            );
        }

        const totalWeight =
            factors.reduce((total, factor) => total + factor.weight, 0) || 1;

        const rawScore = factors.reduce(
            (total, factor) => total + factor.score,
            0
        );

        const bias = clamp((rawScore / totalWeight) * 100 * 1.35, -100, 100);

        return {
            bias: bias,
            factors: factors,
            indicators: {
                ema20: ema20,
                ema50: ema50,
                ema200: ema200,
                rsi: rsiValue,
                stoch_rsi: stoch,
                macd: macdValues.macd,
                macd_signal: macdValues.signal,
                macd_histogram: macdValues.histogram,
                adx: trendStrength.adx,
                plus_di: trendStrength.plus_di,
                minus_di: trendStrength.minus_di,
                atr: indicators.atr(candles),
                // Yalnız kalan aykırı baskının katlayamadığı ATR;
                // beklenen hareket bunun üstüne kurulur.
                robust_atr: root.SBQuality.robustAtr(candles),
                volume_ratio: volumeStrength,
                obv_trend: obv,
                taker_buy_ratio: taker,
                vwap: vwapValue,
                regression_slope: regression.slope_percent,
                regression_r2: regression.r2,
                squeeze_ratio: squeeze,
                bollinger_position:
                    bands.position === undefined ? 0.5 : bands.position,
                orderbook_imbalance: imbalance,
                trade_pressure: pressure,
                body: body,
                patterns: formations,
                structure: structure,
                liquidity: swept,
            },
        };
    }

    // ------------------------------------------------------------
    // Beklenen hareket ve hedefler
    // ------------------------------------------------------------

    function expectedMovePercent(candles, price, horizon, squeeze) {
        // Klasik ATR aritmetik ortalamadır: tek bir hatalı
        // baskı onu katlar ve beklenen aralığı şişirir. Dayanıklı
        // ölçü gerçek oynaklık patlamasında yükselir, yalnız
        // uçukta yükselmez.
        const atrPercent = price
            ? (root.SBQuality.robustAtr(candles) / price) * 100
            : 0;

        const closes = candles
            .slice(-60)
            .map((candle) => candle.close);

        const returns = [];

        for (let index = 1; index < closes.length; index += 1) {
            if (closes[index - 1] > 0) {
                returns.push(
                    ((closes[index] - closes[index - 1]) /
                        closes[index - 1]) *
                        100
                );
            }
        }

        let sigma;

        if (returns.length) {
            const mean =
                returns.reduce((total, value) => total + value, 0) /
                returns.length;

            sigma = Math.sqrt(
                returns.reduce(
                    (total, value) => total + Math.pow(value - mean, 2),
                    0
                ) / returns.length
            );

            // Standart sapma da tek bir uçuk getiriden savrulur.
            // Medyan mutlak sapma savrulmaz; ikisinin küçüğü
            // alınır ki şişme değil, gerçek oynaklık okunsun.
            const robustSigma =
                root.SBQuality.medianAbsoluteDeviation(returns) *
                root.SBQuality.MAD_TO_SIGMA;

            if (robustSigma > 0) {
                sigma = Math.min(sigma, robustSigma);
            }
        } else {
            sigma = atrPercent;
        }

        const perCandle = Math.max(atrPercent * 0.75, sigma);

        let scaled = perCandle * Math.sqrt(Math.max(horizon, 1));

        if (squeeze < 0.7) {
            scaled *= 1.2;
        } else if (squeeze > 1.5) {
            scaled *= 0.9;
        }

        return Math.max(scaled, 0.3);
    }

    /**
     * Bu fiyattan girilirse ne kadar riske ne kadar ödül düşer?
     *
     * Senaryo şeridi fiyatın **nerede** olduğunu gösterir;
     * oranın kendisini göstermez. Aynı tahmin doğduğu anda 2,4:1
     * olabilir, fiyat hedefe yaklaştığında 0,6:1'e düşer —
     * tahmin hâlâ "geçerli" görünürken artık alınmaya değmez.
     *
     * Bot tahminini değiştirmez; aynı tahminin farklı anlarda
     * farklı bir işlem olduğunu söyler.
     */
    function riskReward(price, target, invalidation) {
        const empty = {
            risk_percent: 0,
            reward_percent: 0,
            ratio: null,
            position: null,
            tone: "neutral",
        };

        if (!(price > 0) || !(target > 0) || !(invalidation > 0)) {
            return empty;
        }

        const span = target - invalidation;

        if (span === 0) return empty;

        const risk = (Math.abs(price - invalidation) / price) * 100;
        const reward = (Math.abs(target - price) / price) * 100;

        const ratio = risk > 0 ? reward / risk : null;

        /* Fiyatın geçersizleme ile hedef arasındaki yeri (0–1).
           Şeridin dışına taşabilir: fiyat hedefi geçmiş ya da
           geçersizlemenin ötesine düşmüş olabilir; kırpılmaz,
           ekranda öyle görünmelidir. */
        const position = (price - invalidation) / span;

        let tone;

        if (ratio === null) {
            tone = "neutral";
        } else if (ratio >= root.SBConfig.riskRewardGood) {
            tone = "positive";
        } else if (ratio < 1) {
            tone = "danger";
        } else {
            tone = "neutral";
        }

        return {
            risk_percent: Math.round(risk * 1000) / 1000,
            reward_percent: Math.round(reward * 1000) / 1000,
            ratio: ratio === null ? null : Math.round(ratio * 100) / 100,
            position: Math.round(position * 10000) / 10000,
            tone: tone,
        };
    }

    function buildTargets(options) {
        const price = options.price;
        const levels = options.levels;
        const direction = options.direction;
        const movePercent = options.movePercent;
        const bias = options.bias;
        const atrValue = options.atrValue;
        const stopPercent = options.stopPercent || 0;

        const sign = direction === "up" ? 1 : -1;
        const maximumDistance = movePercent * root.SBConfig.targetMaxReach;

        /* Hedef, o vadede beklenen tipik hareketin anlamlı bir
           bölümü kadar uzakta olmalı.

           Taban eskiden beklenen hareketin %15'iydi ve en yakın
           yapısal seviye hedef sayılıyordu: on günlük bir
           sinyalin ilk hedefi %1,65 uzakta çıkıyor, o mesafe
           saatler içinde geçiliyor ve karne %100 isabet
           gösteriyordu. Beklenen hareket vadeye göre karekökle
           ölçekleniyor; taban da onunla ölçeklenince kısa, orta
           ve uzun vade birbirinden ayrışır. */
        const minimumDistance = Math.max(
            0.15,
            movePercent * root.SBConfig.targetMinReach
        );

        // İki hedef birbirine yapışmasın; açıklık da vadeyle
        // ölçeklenir. Sabit %0,3 eşiği uzun vadede iki hedefi
        // ayırt edilemez yapıyordu.
        const gap = Math.max(0.1, movePercent * root.SBConfig.targetGap);

        const spaced = (distance, chosen) =>
            chosen.every(
                (item) =>
                    Math.abs(item.distance_percent - distance) >= gap
            );

        const candidates = [];

        for (let index = 0; index < levels.length; index += 1) {
            const level = levels[index];

            const distance =
                ((level.price - price) / price) * 100 * sign;

            if (distance < minimumDistance || distance > maximumDistance) {
                continue;
            }

            if (!spaced(distance, candidates)) continue;

            candidates.push({
                price: level.price,
                distance_percent: distance,
                strength: level.strength,
                sources: level.sources,
            });

            if (candidates.length >= 3) break;
        }

        // Katsayılar tabanın altına inmemeli, yoksa projeksiyon
        // eleneni geri getirirdi.
        const projections = [
            root.SBConfig.targetMinReach,
            root.SBConfig.targetMinReach + root.SBConfig.targetGap * 2,
            root.SBConfig.targetMinReach + root.SBConfig.targetGap * 4,
        ];

        let projectionIndex = 0;

        while (
            candidates.length < 3 &&
            projectionIndex < projections.length
        ) {
            const distance = movePercent * projections[projectionIndex];
            projectionIndex += 1;

            if (
                distance > maximumDistance ||
                !spaced(distance, candidates)
            ) {
                continue;
            }

            candidates.push({
                price: price * (1 + (sign * distance) / 100),
                distance_percent: distance,
                strength: 0.6,
                sources: ["ATR projeksiyonu"],
            });
        }

        candidates.sort(
            (a, b) => a.distance_percent - b.distance_percent
        );

        const band = Math.max(atrValue * 0.35, price * 0.0015);

        return candidates.slice(0, 3).map((candidate, index) => ({
            rank: index + 1,
            label: "T" + (index + 1),
            price: candidate.price,
            zone_low: candidate.price - band,
            zone_high: candidate.price + band,
            distance_percent: candidate.distance_percent,
            probability: touchProbability(
                candidate.distance_percent,
                movePercent,
                bias,
                direction,
                stopPercent
            ),
            strength: roundTo(candidate.strength, 2),
            sources: candidate.sources,
        }));
    }

    /**
     * İşlemin açılabileceği fiyat aralığı.
     *
     * Hedef "nereye kadar gider" sorusunu yanıtlar; bu ise
     * "nereden girilir" sorusunu. Trader fiyatın peşinden koşmaz,
     * geri çekilmeyi bekler: yukarı senaryoda bölge fiyatın biraz
     * altında, aşağı senaryoda biraz üstündedir.
     *
     * Bölge üç şeyle sınırlanır: oynaklık (ATR), en yakın
     * destek/direnç ve senaryo sınırı.
     */
    function buildEntryZone(options) {
        const price = options.price;
        const direction = options.direction;
        const atrValue = options.atrValue;
        const invalidation = options.invalidation;
        const limits = root.SBConfig.entryZone;

        if (price <= 0 || atrValue <= 0) {
            return {
                low: price,
                high: price,
                width_percent: 0,
                text: "Giriş bölgesi hesaplanamadı.",
            };
        }

        const reach = atrValue * limits.atr;
        const edge = atrValue * limits.edge;

        let low;
        let high;

        if (direction === "up") {
            high = price + edge;
            low = price - reach;

            const nearest = (options.levelsBelow || []).find(
                (level) => level.price < price
            );

            if (nearest) low = Math.max(low, nearest.price);

            // Senaryo sınırının içine taşmaz.
            low = Math.max(low, invalidation * (1 + limits.margin));
            low = Math.min(low, price);
        } else {
            low = price - edge;
            high = price + reach;

            const nearest = (options.levelsAbove || []).find(
                (level) => level.price > price
            );

            if (nearest) high = Math.min(high, nearest.price);

            high = Math.min(high, invalidation * (1 - limits.margin));
            high = Math.max(high, price);
        }

        if (high < low) {
            const swap = low;
            low = high;
            high = swap;
        }

        const width = price ? ((high - low) / price) * 100 : 0;
        const label = direction === "up" ? "alım" : "satış";

        return {
            low: low,
            high: high,
            width_percent: roundTo(width, 3),
            text:
                "Bu aralık " +
                label +
                " için beklenebilecek bölge; fiyatın peşinden " +
                "koşmak yerine buraya gelmesi beklenir.",
        };
    }

    function buildInvalidation(options) {
        const price = options.price;
        const levelsBelow = options.levelsBelow;
        const levelsAbove = options.levelsAbove;
        const direction = options.direction;
        const atrValue = options.atrValue;
        const movePercent = options.movePercent || 0;

        const limit = (Math.max(movePercent * 1.5, 1) / 100) * price;

        function nearest(levels) {
            for (let index = 0; index < levels.length; index += 1) {
                if (Math.abs(levels[index].price - price) <= limit) {
                    return levels[index].price;
                }
            }

            return null;
        }

        if (direction === "up") {
            let reference = nearest(levelsBelow);

            if (reference === null) {
                reference = price - Math.max(atrValue * 1.5, limit * 0.6);
            }

            const level = reference - atrValue * 0.6;

            return {
                price: level,
                distance_percent: ((level - price) / price) * 100,
                text:
                    "Bu seviyenin altında kapanış olursa yukarı " +
                    "senaryo geçersiz sayılmalı.",
            };
        }

        let reference = nearest(levelsAbove);

        if (reference === null) {
            reference = price + Math.max(atrValue * 1.5, limit * 0.6);
        }

        const level = reference + atrValue * 0.6;

        return {
            price: level,
            distance_percent: ((level - price) / price) * 100,
            text:
                "Bu seviyenin üzerinde kapanış olursa aşağı " +
                "senaryo geçersiz sayılmalı.",
        };
    }

    function confidenceScore(options) {
        const bias = options.bias;
        const factors = options.factors;
        const indicatorValues = options.indicators;
        const candleCount = options.candleCount;
        const horizonConfig = options.horizonConfig;
        const hasOrderBook = options.hasOrderBook;

        const positive = factors
            .filter((factor) => factor.value > 0.05)
            .reduce((total, factor) => total + factor.weight, 0);

        const negative = factors
            .filter((factor) => factor.value < -0.05)
            .reduce((total, factor) => total + factor.weight, 0);

        const total = positive + negative;

        const agreement = total ? Math.abs(positive - negative) / total : 0;

        let score = 25;

        score += agreement * 30;
        score += (Math.min(Math.abs(bias), 60) / 60) * 20;
        score += (Math.min(indicatorValues.adx, 40) / 40) * 10;
        score += indicatorValues.regression_r2 * 8;

        if (indicatorValues.volume_ratio >= 1.2) score += 4;

        if (candleCount < horizonConfig.lookback * 0.6) score -= 12;

        if (hasOrderBook && horizonConfig.orderbook_weight >= 0.5) {
            score += 3;
        }

        return Math.trunc(clamp(score, 5, 95));
    }

    /* Yön eşikleri **eğilim puanı** üzerinde tanımlıdır.

       Eskiden puan `50 + bias * 0.42` ile bir "yüzde"ye
       çevriliyor ve eşikler orada uygulanıyordu. O yüzde hiçbir
       yerde ölçülmüyordu: deftere yazılmıyor, kalibrasyona
       girmiyor, dolayısıyla doğrulanamıyordu. Kaldırıldı —
       eşikler birebir aynı yerde kalsın diye eski karşılıkları
       puan olarak yazılı.
       signals/forecast.py -> DIRECTION_STRONG / DIRECTION_LEAN */
    const DIRECTION_STRONG = 16 / 0.42; // eski %66 / %34 sınırı
    const DIRECTION_LEAN = 6 / 0.42; // eski %56 / %44 sınırı

    function directionLabel(score) {
        if (score >= DIRECTION_STRONG) {
            return { direction: "up", label: "YUKARI", tone: "positive" };
        }

        if (score >= DIRECTION_LEAN) {
            return {
                direction: "up",
                label: "YUKARI EĞİLİMLİ",
                tone: "positive",
            };
        }

        if (score <= -DIRECTION_STRONG) {
            return { direction: "down", label: "AŞAĞI", tone: "danger" };
        }

        if (score <= -DIRECTION_LEAN) {
            return {
                direction: "down",
                label: "AŞAĞI EĞİLİMLİ",
                tone: "danger",
            };
        }

        return {
            direction: "neutral",
            label: "YATAY / KARARSIZ",
            tone: "neutral",
        };
    }

    function formatNumber(value) {
        // Python'daki "%.6g" ile aynı çıktı.
        if (!isFinite(value)) return String(value);

        let text = value.toPrecision(6);

        if (text.indexOf("e") === -1 && text.indexOf(".") !== -1) {
            text = text.replace(/0+$/, "").replace(/\.$/, "");
        } else if (text.indexOf("e") !== -1) {
            const parts = text.split("e");
            let mantissa = parts[0];

            if (mantissa.indexOf(".") !== -1) {
                mantissa = mantissa.replace(/0+$/, "").replace(/\.$/, "");
            }

            const exponent = Number(parts[1]);
            const sign = exponent < 0 ? "-" : "+";
            const absolute = Math.abs(exponent);

            text =
                mantissa +
                "e" +
                sign +
                (absolute < 10 ? "0" + absolute : String(absolute));
        }

        return text;
    }

    function buildSummary(options) {
        const title = options.title;
        const duration = options.duration;
        const outlook = options.outlook;
        const score = options.score;
        const targets = options.targets;
        const movePercent = options.movePercent;

        /* Yön bir **puanla** anlatılır, yüzdeyle değil: bot
           yalnızca ölçtüğü olayın olasılığını söyler, o da
           hedefin kendisidir.

           İşaret değerden okunur, metinden değil: `fixed` eksi
           sıfırı "0" diye yazar, Python ise "-0". */
        const signedScore = (value) => {
            const text = fixed(value, 0);

            if (text.charAt(0) === "-") return text;

            return (value < 0 ? "-" : "+") + text;
        };

        let side;

        if (outlook.direction === "up") {
            side =
                "yukarı yön ağır basıyor (eğilim " +
                signedScore(score) +
                ")";
        } else if (outlook.direction === "down") {
            side =
                "aşağı yön ağır basıyor (eğilim " +
                signedScore(score) +
                ")";
        } else {
            side = "iki yön dengede (eğilim " + signedScore(score) + ")";
        }

        let targetText = "";

        if (targets.length) {
            const first = targets[0];

            targetText =
                " İlk hedef bölgesi " +
                formatNumber(first.zone_low) +
                " – " +
                formatNumber(first.zone_high) +
                " (%" +
                fixed(first.distance_percent, 2) +
                " uzakta, geçersizlemeden önce varma olasılığı %" +
                fixed(first.probability, 0) +
                ").";
        }

        return (
            title +
            " (" +
            duration +
            "): " +
            side +
            ". Beklenen tipik hareket %" +
            fixed(movePercent, 2) +
            "." +
            targetText
        );
    }

    function forecastHorizon(options) {
        const symbol = options.symbol;
        const horizonConfig = options.horizonConfig;
        const candles = options.candles;
        const orderBook = options.orderBook || null;
        const tradeSummary = options.tradeSummary || null;
        const change24h = options.change24h || 0;
        const intervalMinutes = options.intervalMinutes;
        const futures = options.futures || null;
        const tape = options.tape || null;
        const dataConfidence = options.dataConfidence || null;
        const market = options.market || null;

        if (candles.length < MIN_CANDLES) {
            throw new Error(
                horizonConfig.title + " için yeterli mum verisi yok."
            );
        }

        const sample = candles.slice(-horizonConfig.lookback);
        const price = sample[sample.length - 1].close;

        const orderbookWeight = horizonConfig.orderbook_weight;

        const structure = collectLevels(
            sample,
            price,
            orderBook,
            orderbookWeight
        );

        const biasResult = buildBias({
            candles: sample,
            price: price,
            orderBook: orderBook,
            tradeSummary: tradeSummary,
            orderbookWeight: orderbookWeight,
            change24h: change24h,
            profile: structure.profile,
            bands: structure.bands,
            futures: futures,
            tape: tape,
            market: market,
        });

        const bias = biasResult.bias;
        const indicatorValues = biasResult.indicators;

        const movePercent = expectedMovePercent(
            sample,
            price,
            horizonConfig.horizon,
            indicatorValues.squeeze_ratio
        );

        const outlook = directionLabel(bias);

        const atrValue = Math.max(indicatorValues.atr, price * 0.002);

        const primaryDirection =
            outlook.direction !== "neutral"
                ? outlook.direction
                : bias >= 0
                ? "up"
                : "down";

        /* Geçersizleme hedeflerden **önce** kurulur: hedefin
           olasılığı, o sınıra çarpmadan hedefe varma yarışıdır. */
        const upInvalidation = buildInvalidation({
            price: price,
            levelsBelow: structure.below,
            levelsAbove: structure.above,
            direction: "up",
            atrValue: atrValue,
            movePercent: movePercent,
        });

        const downInvalidation = buildInvalidation({
            price: price,
            levelsBelow: structure.below,
            levelsAbove: structure.above,
            direction: "down",
            atrValue: atrValue,
            movePercent: movePercent,
        });

        const upTargets = buildTargets({
            price: price,
            levels: structure.above,
            direction: "up",
            movePercent: movePercent,
            bias: bias,
            atrValue: atrValue,
            stopPercent: Math.abs(upInvalidation.distance_percent),
        });

        const downTargets = buildTargets({
            price: price,
            levels: structure.below,
            direction: "down",
            movePercent: movePercent,
            bias: bias,
            atrValue: atrValue,
            stopPercent: Math.abs(downInvalidation.distance_percent),
        });

        const primaryTargets =
            primaryDirection === "up" ? upTargets : downTargets;

        const invalidation =
            primaryDirection === "up" ? upInvalidation : downInvalidation;

        const entryZone = buildEntryZone({
            price: price,
            direction: primaryDirection,
            atrValue: atrValue,
            levelsBelow: structure.below,
            levelsAbove: structure.above,
            invalidation: invalidation.price,
        });

        const skew = (bias / 100) * 0.45;

        const expectedRange = {
            low: price * (1 - (movePercent * (1 - skew)) / 100),
            high: price * (1 + (movePercent * (1 + skew)) / 100),
            move_percent: movePercent,
        };

        const orderedFactors = biasResult.factors
            .slice()
            .sort((a, b) => Math.abs(b.score) - Math.abs(a.score));

        const drivers = orderedFactors.slice(0, 5).map((factor) => ({
            name: factor.name,
            note: factor.note,
            impact: roundTo(factor.score, 2),
        }));

        // Ekranda kararın bütün gerekçeleri gösterilir (Python: factor_list).
        // Katkı yuvarlanmaz; yuvarlama yalnız ekranda.
        const factorList = orderedFactors.map((factor) => ({
            name: factor.name,
            note: factor.note,
            impact: factor.score,
        }));

        const risks = [];

        if (indicatorValues.adx < 15) {
            risks.push("Trend gücü zayıf; fiyat bant içinde sıkışabilir.");
        }

        if (indicatorValues.volume_ratio < 0.7) {
            risks.push(
                "Hacim ortalamanın altında; hareketler güvenilir değil."
            );
        }

        if (indicatorValues.squeeze_ratio < 0.7) {
            risks.push(
                "Volatilite sıkışmış; ani ve iki yönlü hareket gelebilir."
            );
        }

        if (Math.abs(change24h) >= 15) {
            risks.push(
                "24 saatlik hareket aşırı uzamış; geri çekilme riski yüksek."
            );
        }

        if (orderBook && (orderBook.spread_percent || 0) > 0.35) {
            risks.push("Makas geniş; giriş ve çıkış maliyeti artabilir.");
        }

        const durationText = horizonDurationText(
            horizonConfig.interval,
            horizonConfig.horizon,
            intervalMinutes
        );

        const rawConfidence = confidenceScore({
            bias: bias,
            factors: biasResult.factors,
            indicators: indicatorValues,
            candleCount: candles.length,
            horizonConfig: horizonConfig,
            hasOrderBook: Boolean(orderBook),
        });

        // Bot kendi verisinden daha emin olamaz: veri güveni
        // tahminin güvenine ve hedef olasılıklarına tavan koyar.
        // Sinyal susturulmaz, yalnızca iddiası dayanağına çekilir.
        const trust = dataConfidence
            ? dataConfidence.score === undefined
                ? 100
                : dataConfidence.score
            : 100;

        const confidence = Math.min(
            rawConfidence,
            root.SBQuality.confidenceCeiling(trust)
        );

        const ceiling = root.SBQuality.probabilityCeiling(trust);

        [upTargets, downTargets].forEach((list) => {
            list.forEach((target) => {
                if (target.probability > ceiling) {
                    target.probability = roundTo(ceiling, 1);
                }
            });
        });

        return {
            key: horizonConfig.key,
            title: horizonConfig.title,
            symbol: symbol,
            interval: horizonConfig.interval,
            horizon_candles: horizonConfig.horizon,
            duration_text: durationText,
            price: price,
            bias: roundTo(bias, 1),
            // Yön bir puandır, olasılık değil: ölçülen tek
            // olasılık hedefin kendisininkidir.
            direction_score: roundTo(bias, 1),
            direction: outlook.direction,
            direction_label: outlook.label,
            tone: outlook.tone,
            confidence: confidence,
            raw_confidence: rawConfidence,
            data_trust: trust,
            expected_range: expectedRange,
            up_targets: upTargets,
            down_targets: downTargets,
            primary_direction: primaryDirection,
            primary_targets: primaryTargets,
            entry_zone: entryZone,
            invalidation: invalidation,
            /* Karşı yönün geçersizlemesi de dışarı verilir.

               Grafik karşı senaryoyu ayrı bir denetimle
               açabiliyor; açtığında o senaryonun sınırı da
               görünmeli. Sınır zaten yukarıda hesaplanıyordu
               ama dışarı verilmiyordu, o yüzden karşı senaryo
               "sınırsız" görünüyordu. Uydurma değil, aynı
               hesabın öbür yarısı. */
            counter_direction:
                primaryDirection === "up" ? "down" : "up",
            counter_targets:
                primaryDirection === "up" ? downTargets : upTargets,
            counter_invalidation:
                primaryDirection === "up"
                    ? downInvalidation
                    : upInvalidation,
            levels: {
                above: structure.above.slice(0, 6),
                below: structure.below.slice(0, 6),
                poc: structure.profile.poc,
                value_high: structure.profile.value_high,
                value_low: structure.profile.value_low,
            },
            volume_profile: structure.profile.bins,
            indicators: indicatorValues,
            drivers: drivers,
            factor_list: factorList,
            risks: risks,
            summary: buildSummary({
                title: horizonConfig.title,
                duration: durationText,
                outlook: outlook,
                score: bias,
                targets: primaryTargets,
                movePercent: movePercent,
            }),
        };
    }

    function buildConsensus(horizons, horizonOrder) {
        const available = horizonOrder
            .filter((key) => horizons[key] && !horizons[key].error)
            .map((key) => horizons[key]);

        if (!available.length) {
            return {
                direction: "neutral",
                label: "VERİ YOK",
                tone: "neutral",
                score: 0,
                agreement: 0,
                text: "Yeterli veri bulunamadı.",
            };
        }

        const weights = { short: 0.45, medium: 0.35, long: 0.2 };

        let weighted = 0;
        let totalWeight = 0;

        available.forEach((item) => {
            const weight =
                weights[item.key] === undefined ? 0.3 : weights[item.key];

            weighted += item.bias * weight;
            totalWeight += weight;
        });

        const score = totalWeight ? weighted / totalWeight : 0;

        const directions = available.map((item) => item.primary_direction);

        const counts = {};

        directions.forEach((value) => {
            counts[value] = (counts[value] || 0) + 1;
        });

        let agreement = 0;

        Object.keys(counts).forEach((key) => {
            if (counts[key] > agreement) agreement = counts[key];
        });

        let label;
        let tone;
        let direction;

        if (score >= 25) {
            label = "GÜÇLÜ YUKARI";
            tone = "positive";
            direction = "up";
        } else if (score >= 8) {
            label = "YUKARI EĞİLİMLİ";
            tone = "positive";
            direction = "up";
        } else if (score <= -25) {
            label = "GÜÇLÜ AŞAĞI";
            tone = "danger";
            direction = "down";
        } else if (score <= -8) {
            label = "AŞAĞI EĞİLİMLİ";
            tone = "danger";
            direction = "down";
        } else {
            label = "KARARSIZ";
            tone = "neutral";
            direction = "neutral";
        }

        let text;

        if (agreement === available.length && available.length >= 2) {
            text = "Üç vade de aynı yönü gösteriyor; senaryo tutarlı.";
        } else if (agreement >= 2) {
            text = "Vadelerin çoğunluğu aynı yönde, biri ayrışıyor.";
        } else {
            text = "Vadeler farklı yönleri gösteriyor; acele edilmemeli.";
        }

        return {
            direction: direction,
            label: label,
            tone: tone,
            score: roundTo(score, 1),
            agreement: agreement,
            horizon_count: available.length,
            text: text,
        };
    }

    function forecastAll(options) {
        const horizonConfigs = options.horizons;
        const horizonOrder = options.horizonOrder;
        const intervalMinutes = options.intervalMinutes;

        const horizons = {};

        horizonOrder.forEach((key) => {
            const config = horizonConfigs[key];

            const candles =
                options.candlesByInterval[config.interval] || [];

            try {
                horizons[key] = forecastHorizon({
                    symbol: options.symbol,
                    horizonConfig: config,
                    candles: candles,
                    orderBook: options.orderBook,
                    tradeSummary: options.tradeSummary,
                    change24h: options.change24h,
                    intervalMinutes: intervalMinutes,
                    futures: options.futures || null,
                    tape: options.tape || null,
                    dataConfidence: options.dataConfidence || null,
                    market: options.market || null,
                });
            } catch (error) {
                horizons[key] = {
                    key: key,
                    title: config.title,
                    interval: config.interval,
                    error: error.message,
                };
            }
        });

        return {
            symbol: options.symbol,
            horizons: horizons,
            consensus: buildConsensus(horizons, horizonOrder),
        };
    }

    root.SBForecast = {
        clamp: clamp,
        formatSixSignificant: formatNumber,
        normalCdf: normalCdf,
        touchProbability: touchProbability,
        directionLabel: directionLabel,
        mergeLevels: mergeLevels,
        collectLevels: collectLevels,
        expectedMovePercent: expectedMovePercent,
        buildTargets: buildTargets,
        riskReward: riskReward,
        buildInvalidation: buildInvalidation,
        forecastHorizon: forecastHorizon,
        buildConsensus: buildConsensus,
        forecastAll: forecastAll,
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
