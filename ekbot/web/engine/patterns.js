/* Mum formasyonları — analysis/patterns.py portu.

   Formasyon tek başına sinyal değildir; öncesindeki eğilime göre
   ağırlıklandırılır. Düşüş sonrası çekiç, yükseliş ortasındaki
   çekiçten daha anlamlıdır. */

(function (root) {
    "use strict";

    const RECENCY_WEIGHTS = [1.0, 0.6, 0.35];

    const DOJI_BODY = 0.1;
    const WICK_RATIO = 2.0;
    const SMALL_WICK = 0.5;
    const STRONG_BODY = 0.5;

    /* Eğilim eşiği: mumun kendi tipik hareketinin kaç katı.

       Sabit bir yüzde kullanılamaz. On beş dakikalık mumda
       %0,6'lık bir hareket gerçek bir eğilimdir; günlük mumda
       gürültüdür. Sabit eşikle günlük seride "yatay" neredeyse
       hiç çıkmaz ve her formasyon eğilim içinde oluşmuş sayılıp
       güçlü ağırlık alır — oysa formasyonun anlamı tam da nerede
       oluştuğudur. */
    const TREND_NOISE_FACTOR = 1.5;

    /* Eşiğin inebileceği en düşük değer (%). Ölü bir piyasada
       gürültü ölçüsü sıfıra yaklaşır; her kıpırtı eğilim
       sayılmasın. */
    const TREND_MIN_PERCENT = 0.15;

    // Gürültü ölçüsü kaç mumdan okunur.
    const TREND_SAMPLE = 30;

    function clamp(value, low, high) {
        return Math.max(low, Math.min(high, value));
    }

    function median(values) {
        if (!values.length) return 0;

        const ordered = values.slice().sort((a, b) => a - b);
        const middle = Math.floor(ordered.length / 2);

        return ordered.length % 2
            ? ordered[middle]
            : (ordered[middle - 1] + ordered[middle]) / 2;
    }

    function shape(candle) {
        const high = candle.high;
        const low = candle.low;
        const openPrice = candle.open;
        const close = candle.close;

        const span = high - low;
        const body = Math.abs(close - openPrice);

        const bodyHigh = Math.max(openPrice, close);
        const bodyLow = Math.min(openPrice, close);

        return {
            span: span,
            body: body,
            upper: high - bodyHigh,
            lower: bodyLow - low,
            bullish: close >= openPrice,
            body_ratio: span > 0 ? body / span : 0,
            open: openPrice,
            close: close,
            high: high,
            low: low,
        };
    }

    /**
     * Eğilim sayılması için gereken en küçük hareket (%).
     *
     * Ölçü mumun kendi gürültüsüdür: son mumların tipik (medyan)
     * yüzde hareketi. Böylece aynı kural on beş dakikalık mumda
     * da günlük mumda da aynı **anlamı** taşır.
     */
    function trendThreshold(candles, index) {
        const start = Math.max(1, index - TREND_SAMPLE);
        const moves = [];

        for (let position = start; position < index; position += 1) {
            const previous = candles[position - 1].close;

            if (previous > 0) {
                moves.push(
                    (Math.abs(candles[position].close - previous) /
                        previous) *
                        100
                );
            }
        }

        if (!moves.length) return TREND_MIN_PERCENT;

        return Math.max(
            TREND_MIN_PERCENT,
            median(moves) * TREND_NOISE_FACTOR
        );
    }

    /* Eşik sabit değildir; mumun kendi gürültüsüne göre
       ölçeklenir. */
    function priorTrend(candles, index, window) {
        window = window || 5;

        const start = Math.max(0, index - window);
        const sample = candles.slice(start, index);

        if (sample.length < 2) return "flat";

        const first = sample[0].close;
        const last = sample[sample.length - 1].close;

        if (first <= 0) return "flat";

        const change = ((last - first) / first) * 100;
        const threshold = trendThreshold(candles, index);

        if (change >= threshold) return "up";
        if (change <= -threshold) return "down";

        return "flat";
    }

    function detectAt(candles, index) {
        const found = [];
        const current = shape(candles[index]);

        if (current.span <= 0) return found;

        const trend = priorTrend(candles, index);

        const previous = index >= 1 ? shape(candles[index - 1]) : null;
        const older = index >= 2 ? shape(candles[index - 2]) : null;

        if (current.body_ratio <= DOJI_BODY) {
            found.push({
                code: "doji",
                name: "Doji",
                direction: "neutral",
                strength: 0.3,
                note: "Alıcı ve satıcı dengede; kararsızlık.",
            });
        }

        if (
            current.body > 0 &&
            current.lower >= current.body * WICK_RATIO &&
            current.upper <= current.body * SMALL_WICK
        ) {
            found.push({
                code: "hammer",
                name: "Çekiç",
                direction: "up",
                strength: trend === "down" ? 0.8 : 0.4,
                note: "Uzun alt fitil: satıcılar aşağıda karşılık buldu.",
            });
        }

        if (
            current.body > 0 &&
            current.upper >= current.body * WICK_RATIO &&
            current.lower <= current.body * SMALL_WICK
        ) {
            found.push({
                code: "shooting_star",
                name: "Kayan yıldız",
                direction: "down",
                strength: trend === "up" ? 0.8 : 0.4,
                note: "Uzun üst fitil: yukarıda satış karşıladı.",
            });
        }

        if (previous) {
            if (
                current.bullish &&
                !previous.bullish &&
                current.close >= previous.open &&
                current.open <= previous.close &&
                current.body > previous.body
            ) {
                found.push({
                    code: "bullish_engulfing",
                    name: "Yutan boğa",
                    direction: "up",
                    strength: trend === "down" ? 0.8 : 0.55,
                    note: "Alıcı mum önceki satıcı mumu tamamen yuttu.",
                });
            }

            if (
                !current.bullish &&
                previous.bullish &&
                current.close <= previous.open &&
                current.open >= previous.close &&
                current.body > previous.body
            ) {
                found.push({
                    code: "bearish_engulfing",
                    name: "Yutan ayı",
                    direction: "down",
                    strength: trend === "up" ? 0.8 : 0.55,
                    note: "Satıcı mum önceki alıcı mumu tamamen yuttu.",
                });
            }

            if (
                current.high <= previous.high &&
                current.low >= previous.low
            ) {
                found.push({
                    code: "inside_bar",
                    name: "İç mum",
                    direction: "neutral",
                    strength: 0.3,
                    note: "Sıkışma; yön kırılımla belli olur.",
                });
            }
        }

        if (previous && older) {
            const middleSmall =
                previous.body <= older.body * 0.4 &&
                previous.body <= current.body * 0.6;

            const olderMid = (older.open + older.close) / 2;

            if (
                !older.bullish &&
                middleSmall &&
                current.bullish &&
                current.close >= olderMid
            ) {
                found.push({
                    code: "morning_star",
                    name: "Sabah yıldızı",
                    direction: "up",
                    strength: 0.85,
                    note: "Düşüş, kararsızlık, dönüş: dip formasyonu.",
                });
            }

            if (
                older.bullish &&
                middleSmall &&
                !current.bullish &&
                current.close <= olderMid
            ) {
                found.push({
                    code: "evening_star",
                    name: "Akşam yıldızı",
                    direction: "down",
                    strength: 0.85,
                    note: "Yükseliş, kararsızlık, dönüş: tepe formasyonu.",
                });
            }

            const strongBodies =
                older.body_ratio >= STRONG_BODY &&
                previous.body_ratio >= STRONG_BODY &&
                current.body_ratio >= STRONG_BODY;

            if (
                strongBodies &&
                older.bullish &&
                previous.bullish &&
                current.bullish &&
                previous.close > older.close &&
                current.close > previous.close
            ) {
                found.push({
                    code: "three_soldiers",
                    name: "Üç beyaz asker",
                    direction: "up",
                    strength: 0.8,
                    note: "Üst üste üç güçlü alıcı mum.",
                });
            }

            if (
                strongBodies &&
                !older.bullish &&
                !previous.bullish &&
                !current.bullish &&
                previous.close < older.close &&
                current.close < previous.close
            ) {
                found.push({
                    code: "three_crows",
                    name: "Üç siyah karga",
                    direction: "down",
                    strength: 0.8,
                    note: "Üst üste üç güçlü satıcı mum.",
                });
            }
        }

        found.forEach((item) => {
            item.index = index;
            item.trend = trend;
        });

        return found;
    }

    function detect(candles, lookback) {
        lookback = lookback || 3;

        if (!candles || candles.length < 3) {
            return { patterns: [], bias: 0, summary: "" };
        }

        const patterns = [];
        let bias = 0;

        const limit = Math.min(lookback, RECENCY_WEIGHTS.length);

        for (let offset = 0; offset < limit; offset += 1) {
            const index = candles.length - 1 - offset;

            if (index < 2) break;

            const weight = RECENCY_WEIGHTS[offset];

            detectAt(candles, index).forEach((item) => {
                item.age = offset;
                item.weight = weight;
                patterns.push(item);

                if (item.direction === "up") {
                    bias += item.strength * weight;
                } else if (item.direction === "down") {
                    bias -= item.strength * weight;
                }
            });
        }

        bias = clamp(bias, -1, 1);

        const summary = patterns.length
            ? "Son mumlarda: " +
              patterns
                  .slice(0, 3)
                  .map((item) => item.name)
                  .join(", ") +
              "."
            : "Son mumlarda belirgin formasyon yok.";

        return { patterns: patterns, bias: bias, summary: summary };
    }

    root.SBPatterns = {
        detect: detect,
        detectAt: detectAt,
        shape: shape,
        priorTrend: priorTrend,
        trendThreshold: trendThreshold,
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
