/* Gösterge kütüphanesi — analysis/indicators.py portu.
   Python sürümüyle sayısal olarak aynı sonucu vermelidir;
   tests/test_parity.py bunu her iki motoru çalıştırıp doğrular. */

(function (root) {
    "use strict";

    // Python tarafındaki round() ile aynı basamağa yuvarlar.
    function roundTo(value, digits) {
        const factor = Math.pow(10, digits);

        return Math.round(value * factor) / factor;
    }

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

    function emaLast(values, period) {
        const series = emaSeries(values, period);
        return series.length ? series[series.length - 1] : 0;
    }

    function sma(values, period) {
        if (!values.length) return 0;

        const sample = values.slice(-period);

        return sample.reduce((total, value) => total + value, 0) /
            sample.length;
    }

    function standardDeviation(values) {
        if (values.length < 2) return 0;

        const mean =
            values.reduce((total, value) => total + value, 0) /
            values.length;

        const variance =
            values.reduce(
                (total, value) => total + Math.pow(value - mean, 2),
                0
            ) / values.length;

        return Math.sqrt(variance);
    }

    // ------------------------------------------------------------
    // Momentum
    // ------------------------------------------------------------

    function rsiSeries(values, period) {
        period = period || 14;

        if (values.length <= period) {
            return values.map(() => 50);
        }

        const gains = [];
        const losses = [];

        for (let index = 1; index < values.length; index += 1) {
            const change = values[index] - values[index - 1];
            gains.push(Math.max(change, 0));
            losses.push(Math.abs(Math.min(change, 0)));
        }

        let averageGain =
            gains.slice(0, period).reduce((a, b) => a + b, 0) / period;

        let averageLoss =
            losses.slice(0, period).reduce((a, b) => a + b, 0) / period;

        const toRsi = (gain, loss) =>
            loss === 0 ? 100 : 100 - 100 / (1 + gain / loss);

        const result = [];

        for (let index = 0; index <= period; index += 1) {
            result.push(50);
        }

        result.push(toRsi(averageGain, averageLoss));

        for (let index = period; index < gains.length; index += 1) {
            averageGain =
                (averageGain * (period - 1) + gains[index]) / period;

            averageLoss =
                (averageLoss * (period - 1) + losses[index]) / period;

            result.push(toRsi(averageGain, averageLoss));
        }

        return result.slice(0, values.length);
    }

    function rsi(values, period) {
        const series = rsiSeries(values, period);
        return series.length ? series[series.length - 1] : 50;
    }

    function stochasticRsi(values, period) {
        period = period || 14;

        const series = rsiSeries(values, period);
        const sample = series.slice(-period);

        if (sample.length < 2) return 50;

        const lowest = Math.min.apply(null, sample);
        const highest = Math.max.apply(null, sample);

        if (highest - lowest === 0) return 50;

        return (
            ((sample[sample.length - 1] - lowest) / (highest - lowest)) * 100
        );
    }

    function macd(values) {
        const fast = emaSeries(values, 12);
        const slow = emaSeries(values, 26);

        const macdLine = [];
        const count = Math.min(fast.length, slow.length);

        for (let index = 0; index < count; index += 1) {
            macdLine.push(fast[index] - slow[index]);
        }

        if (!macdLine.length) {
            return { macd: 0, signal: 0, histogram: 0, slope: 0 };
        }

        const signalLine = emaSeries(macdLine, 9);
        const histogram = [];

        for (let index = 0; index < macdLine.length; index += 1) {
            histogram.push(macdLine[index] - signalLine[index]);
        }

        const last = histogram.length - 1;

        return {
            macd: macdLine[macdLine.length - 1],
            signal: signalLine[signalLine.length - 1],
            histogram: histogram[last],
            slope:
                histogram.length >= 4
                    ? histogram[last] - histogram[last - 3]
                    : 0,
        };
    }

    // ------------------------------------------------------------
    // Volatilite
    // ------------------------------------------------------------

    function trueRanges(candles) {
        const ranges = [];

        for (let index = 1; index < candles.length; index += 1) {
            const current = candles[index];
            const previous = candles[index - 1];

            ranges.push(
                Math.max(
                    current.high - current.low,
                    Math.abs(current.high - previous.close),
                    Math.abs(current.low - previous.close)
                )
            );
        }

        return ranges;
    }

    function atr(candles, period) {
        if (candles.length < 2) return 0;

        return sma(trueRanges(candles), period || 14);
    }

    function bollinger(values, period, deviations) {
        period = period || 20;
        deviations = deviations === undefined ? 2 : deviations;

        const sample = values.slice(-period);

        if (!sample.length) {
            return {
                middle: 0,
                upper: 0,
                lower: 0,
                width_percent: 0,
                position: 0.5,
            };
        }

        const middle =
            sample.reduce((total, value) => total + value, 0) /
            sample.length;

        const spread = standardDeviation(sample) * deviations;

        const upper = middle + spread;
        const lower = middle - spread;

        const last = values[values.length - 1];

        return {
            middle: middle,
            upper: upper,
            lower: lower,
            width_percent: middle ? ((upper - lower) / middle) * 100 : 0,
            position:
                upper > lower ? (last - lower) / (upper - lower) : 0.5,
        };
    }

    function squeezeRatio(values, period, lookback) {
        period = period || 20;
        lookback = lookback || 60;

        if (values.length < period + lookback) return 1;

        const widths = [];

        for (
            let index = values.length - lookback;
            index < values.length;
            index += 1
        ) {
            widths.push(
                bollinger(values.slice(0, index + 1), period).width_percent
            );
        }

        const average =
            widths.reduce((total, value) => total + value, 0) / widths.length;

        if (average <= 0) return 1;

        return widths[widths.length - 1] / average;
    }

    // ------------------------------------------------------------
    // Trend gücü
    // ------------------------------------------------------------

    function adx(candles, period) {
        period = period || 14;

        if (candles.length < period + 2) {
            return { adx: 0, plus_di: 0, minus_di: 0 };
        }

        const plusDm = [];
        const minusDm = [];

        for (let index = 1; index < candles.length; index += 1) {
            const upMove = candles[index].high - candles[index - 1].high;
            const downMove = candles[index - 1].low - candles[index].low;

            plusDm.push(upMove > downMove && upMove > 0 ? upMove : 0);
            minusDm.push(downMove > upMove && downMove > 0 ? downMove : 0);
        }

        const averageRange = sma(trueRanges(candles), period);

        if (averageRange === 0) {
            return { adx: 0, plus_di: 0, minus_di: 0 };
        }

        const plusDi = (sma(plusDm, period) / averageRange) * 100;
        const minusDi = (sma(minusDm, period) / averageRange) * 100;

        const total = plusDi + minusDi;

        return {
            adx: total ? (Math.abs(plusDi - minusDi) / total) * 100 : 0,
            plus_di: plusDi,
            minus_di: minusDi,
        };
    }

    function linearRegression(values) {
        const count = values.length;

        if (count < 3) {
            return { slope: 0, slope_percent: 0, r2: 0, forecast: 0 };
        }

        const meanX = (count - 1) / 2;

        const meanY =
            values.reduce((total, value) => total + value, 0) / count;

        let covariance = 0;
        let varianceX = 0;

        for (let index = 0; index < count; index += 1) {
            covariance += (index - meanX) * (values[index] - meanY);
            varianceX += Math.pow(index - meanX, 2);
        }

        const slope = varianceX ? covariance / varianceX : 0;
        const intercept = meanY - slope * meanX;

        let totalVariance = 0;
        let residual = 0;

        for (let index = 0; index < count; index += 1) {
            totalVariance += Math.pow(values[index] - meanY, 2);
            residual += Math.pow(
                values[index] - (slope * index + intercept),
                2
            );
        }

        const r2 = totalVariance > 0 ? 1 - residual / totalVariance : 0;

        return {
            slope: slope,
            slope_percent: meanY ? (slope / meanY) * 100 : 0,
            r2: Math.max(0, Math.min(1, r2)),
            forecast: slope * (count - 1) + intercept,
        };
    }

    // ------------------------------------------------------------
    // Hacim
    // ------------------------------------------------------------

    function volumeRatio(candles, period) {
        period = period || 20;

        const volumes = candles.map((candle) => candle.volume);

        if (volumes.length < 2) return 1;

        const previousAverage = sma(volumes.slice(0, -1), period);
        const current = volumes[volumes.length - 1];

        if (previousAverage === 0) return 1;

        return current / previousAverage;
    }

    function onBalanceVolume(candles) {
        const result = [0];

        for (let index = 1; index < candles.length; index += 1) {
            const change =
                candles[index].close - candles[index - 1].close;

            const volume = candles[index].volume;
            const previous = result[index - 1];

            if (change > 0) {
                result.push(previous + volume);
            } else if (change < 0) {
                result.push(previous - volume);
            } else {
                result.push(previous);
            }
        }

        return result;
    }

    function obvTrend(candles, window) {
        window = window || 20;

        const series = onBalanceVolume(candles);

        if (series.length < window + 1) return 0;

        const change =
            series[series.length - 1] - series[series.length - 1 - window];

        const totalVolume = candles
            .slice(-window)
            .reduce((total, candle) => total + candle.volume, 0);

        if (totalVolume === 0) return 0;

        return Math.max(-1, Math.min(1, change / totalVolume));
    }

    function takerBuyRatio(candles, window) {
        window = window || 20;

        const sample = candles.slice(-window);

        const total = sample.reduce(
            (sum, candle) => sum + (candle.quote_volume || 0),
            0
        );

        if (total <= 0) return 0.5;

        const takerBuy = sample.reduce(
            (sum, candle) => sum + (candle.taker_buy_quote || 0),
            0
        );

        return Math.max(0, Math.min(1, takerBuy / total));
    }

    function vwap(candles, window) {
        window = window || 48;

        const sample = candles.slice(-window);

        const totalVolume = sample.reduce(
            (total, candle) => total + candle.volume,
            0
        );

        if (totalVolume <= 0) {
            return sample.length ? sample[sample.length - 1].close : 0;
        }

        const weighted = sample.reduce(
            (total, candle) =>
                total +
                ((candle.high + candle.low + candle.close) / 3) *
                    candle.volume,
            0
        );

        return weighted / totalVolume;
    }

    function volumeProfile(candles, bins, valueArea) {
        bins = bins || 24;
        valueArea = valueArea === undefined ? 0.68 : valueArea;

        if (!candles.length) {
            return { poc: 0, value_high: 0, value_low: 0, bins: [] };
        }

        let lowest = candles[0].low;
        let highest = candles[0].high;

        candles.forEach((candle) => {
            if (candle.low < lowest) lowest = candle.low;
            if (candle.high > highest) highest = candle.high;
        });

        if (highest <= lowest) {
            return {
                poc: highest,
                value_high: highest,
                value_low: lowest,
                bins: [],
            };
        }

        const step = (highest - lowest) / bins;
        const buckets = new Array(bins).fill(0);

        candles.forEach((candle) => {
            const typical =
                (candle.high + candle.low + candle.close) / 3;

            let index = Math.floor((typical - lowest) / step);
            index = Math.max(0, Math.min(bins - 1, index));

            buckets[index] += candle.volume;
        });

        const totalVolume = buckets.reduce((a, b) => a + b, 0);

        if (totalVolume <= 0) {
            return {
                poc: (highest + lowest) / 2,
                value_high: highest,
                value_low: lowest,
                bins: [],
            };
        }

        const pocIndex = buckets.indexOf(Math.max.apply(null, buckets));

        let covered = buckets[pocIndex];
        let lowIndex = pocIndex;
        let highIndex = pocIndex;

        while (covered < totalVolume * valueArea) {
            const nextLow = lowIndex > 0 ? buckets[lowIndex - 1] : -1;
            const nextHigh =
                highIndex < bins - 1 ? buckets[highIndex + 1] : -1;

            if (nextLow < 0 && nextHigh < 0) break;

            if (nextHigh >= nextLow) {
                highIndex += 1;
                covered += Math.max(nextHigh, 0);
            } else {
                lowIndex -= 1;
                covered += Math.max(nextLow, 0);
            }
        }

        const binPrice = (index) => lowest + step * (index + 0.5);

        return {
            poc: binPrice(pocIndex),
            value_high: lowest + step * (highIndex + 1),
            value_low: lowest + step * lowIndex,
            bins: buckets.map((volume, index) => ({
                price: binPrice(index),
                volume: volume,
                share: volume / totalVolume,
            })),
        };
    }

    // ------------------------------------------------------------
    // Yapı
    // ------------------------------------------------------------

    function supportResistance(candles, window) {
        window = window || 40;

        const sample = candles.slice(-window).length
            ? candles.slice(-window)
            : candles;

        return {
            support: Math.min.apply(
                null,
                sample.map((candle) => candle.low)
            ),
            resistance: Math.max.apply(
                null,
                sample.map((candle) => candle.high)
            ),
        };
    }

    function swingPoints(candles, strength) {
        strength = strength || 3;

        const highs = [];
        const lows = [];

        for (
            let index = strength;
            index < candles.length - strength;
            index += 1
        ) {
            const window = candles.slice(
                index - strength,
                index + strength + 1
            );

            const candle = candles[index];

            const windowHigh = Math.max.apply(
                null,
                window.map((item) => item.high)
            );

            const windowLow = Math.min.apply(
                null,
                window.map((item) => item.low)
            );

            if (candle.high >= windowHigh) {
                highs.push({
                    price: candle.high,
                    index: index,
                    time: candle.open_time,
                });
            }

            if (candle.low <= windowLow) {
                lows.push({
                    price: candle.low,
                    index: index,
                    time: candle.open_time,
                });
            }
        }

        return { highs: highs, lows: lows };
    }

    function clusterLevels(points, tolerancePercent) {
        tolerancePercent =
            tolerancePercent === undefined ? 0.6 : tolerancePercent;

        if (!points.length) return [];

        const ordered = points
            .slice()
            .sort((a, b) => a.price - b.price);

        const clusters = [];

        ordered.forEach((point) => {
            if (clusters.length) {
                const current = clusters[clusters.length - 1];
                const reference = current.price;

                if (
                    reference > 0 &&
                    (Math.abs(point.price - reference) / reference) * 100 <=
                        tolerancePercent
                ) {
                    current.prices.push(point.price);

                    current.price =
                        current.prices.reduce((a, b) => a + b, 0) /
                        current.prices.length;

                    current.touches += 1;

                    current.last_index = Math.max(
                        current.last_index,
                        point.index || 0
                    );

                    return;
                }
            }

            clusters.push({
                price: point.price,
                prices: [point.price],
                touches: 1,
                last_index: point.index || 0,
            });
        });

        return clusters.map((cluster) => ({
            price: cluster.price,
            touches: cluster.touches,
            last_index: cluster.last_index,
        }));
    }

    function fibonacciLevels(candles, window) {
        window = window || 120;

        const sample = candles.slice(-window).length
            ? candles.slice(-window)
            : candles;

        if (!sample.length) {
            return { retracements: {}, extensions: {} };
        }

        const highest = Math.max.apply(
            null,
            sample.map((candle) => candle.high)
        );

        const lowest = Math.min.apply(
            null,
            sample.map((candle) => candle.low)
        );

        const span = highest - lowest;

        if (span <= 0) {
            return { retracements: {}, extensions: {} };
        }

        return {
            high: highest,
            low: lowest,
            retracements: {
                "0.236": highest - span * 0.236,
                "0.382": highest - span * 0.382,
                "0.5": highest - span * 0.5,
                "0.618": highest - span * 0.618,
                "0.786": highest - span * 0.786,
            },
            extensions: {
                "1.272": lowest + span * 1.272,
                "1.618": lowest + span * 1.618,
            },
        };
    }

    /**
     * Fiyat ile momentum ayrışması.
     *
     * Fiyat yeni bir tepe yapıyor ama RSI ve MACD onu
     * doğrulamıyorsa yükseliş kendi içinde zayıflıyor demektir.
     * Bu, göstergenin kendi değerinden ayrı bir bilgidir: RSI 62
     * olabilir ve yine de bir önceki tepesinin altında kalabilir.
     *
     * Yalnızca son iki salınım karşılaştırılır. Daha eskisine
     * bakmak ayrışmayı "bir yerde mutlaka bulunur" hâline
     * getirir.
     */
    function divergence(candles, strength, lookback) {
        strength = strength || 3;
        lookback = lookback || 60;

        const empty = {
            direction: 0,
            strength: 0,
            kind: "",
            text: "",
            sources: [],
        };

        if (candles.length < lookback) return empty;

        const window = candles.slice(-lookback);
        const closes = window.map((candle) => candle.close);

        const rsiValues = rsiSeries(closes, 14);

        const fast = emaSeries(closes, 12);
        const slow = emaSeries(closes, 26);

        const macdLine = fast.map(
            (value, index) => value - slow[index]
        );

        if (
            rsiValues.length !== window.length ||
            macdLine.length !== window.length
        ) {
            return empty;
        }

        const swings = swingPoints(window, strength);

        const compare = (points, bearish) => {
            if (points.length < 2) return [];

            const previous = points[points.length - 2];
            const last = points[points.length - 1];

            // Aynı mumu iki kez okumak ayrışma değildir.
            if (last.index <= previous.index) return [];

            if (bearish) {
                if (last.price <= previous.price) return [];
            } else if (last.price >= previous.price) {
                return [];
            }

            const found = [];

            [
                ["RSI", rsiValues],
                ["MACD", macdLine],
            ].forEach((pair) => {
                const before = pair[1][previous.index];
                const now = pair[1][last.index];

                // Gösterge fiyatı doğrulamıyorsa ayrışma vardır.
                if (bearish && now < before) {
                    found.push(pair[0]);
                } else if (!bearish && now > before) {
                    found.push(pair[0]);
                }
            });

            return found;
        };

        const bearish = compare(swings.highs, true);
        const bullish = compare(swings.lows, false);

        /* İkisi aynı anda çıkarsa hiçbiri sayılmaz: piyasa
           kararsız, ayrışma bir yön söylemiyor demektir. */
        if (bearish.length && bullish.length) return empty;

        if (bearish.length) {
            return {
                direction: -1,
                // Tek gösterge zayıf, iki gösterge birlikte güçlü.
                strength: bearish.length === 1 ? 0.55 : 1.0,
                kind: "ayi",
                text:
                    "Fiyat yeni tepe yaptı ama " +
                    bearish.join(" ve ") +
                    " doğrulamadı.",
                sources: bearish,
            };
        }

        if (bullish.length) {
            return {
                direction: 1,
                strength: bullish.length === 1 ? 0.55 : 1.0,
                kind: "boga",
                text:
                    "Fiyat yeni dip yaptı ama " +
                    bullish.join(" ve ") +
                    " doğrulamadı.",
                sources: bullish,
            };
        }

        return empty;
    }

    /** Mumdan muma yüzde getiriler. */
    function returns(candles) {
        const values = [];

        for (let index = 1; index < candles.length; index += 1) {
            const previous = candles[index - 1].close;

            if (previous > 0) {
                values.push(
                    ((candles[index].close - previous) / previous) * 100
                );
            }
        }

        return values;
    }

    /** İki getiri serisinin Pearson korelasyonu (-1 ile 1). */
    function correlation(left, right) {
        const size = Math.min(left.length, right.length);

        if (size < 10) return 0;

        left = left.slice(-size);
        right = right.slice(-size);

        const meanLeft =
            left.reduce((total, value) => total + value, 0) / size;

        const meanRight =
            right.reduce((total, value) => total + value, 0) / size;

        let covariance = 0;
        let varianceLeft = 0;
        let varianceRight = 0;

        for (let index = 0; index < size; index += 1) {
            const a = left[index] - meanLeft;
            const b = right[index] - meanRight;

            covariance += a * b;
            varianceLeft += a * a;
            varianceRight += b * b;
        }

        if (varianceLeft <= 0 || varianceRight <= 0) return 0;

        return covariance / Math.sqrt(varianceLeft * varianceRight);
    }

    /**
     * Coin, piyasanın lokomotifiyle (BTC) uyumlu mu?
     *
     * Bir altcoinin kendi grafiği ne söylerse söylesin, BTC sert
     * hareket ettiğinde çoğu parite onu takip eder. Coinin kendi
     * okumasına bakıp lokomotifi görmemek, en sık yapılan
     * hatadır.
     */
    function marketAlignment(candles, reference, window) {
        window = window || 60;

        const empty = {
            correlation: 0,
            beta: 0,
            reference_change: 0,
            direction: 0,
            strength: 0,
            text: "",
        };

        if (candles.length < 20 || reference.length < 20) return empty;

        let coinReturns = returns(candles.slice(-window));
        let marketReturns = returns(reference.slice(-window));

        const size = Math.min(coinReturns.length, marketReturns.length);

        if (size < 10) return empty;

        coinReturns = coinReturns.slice(-size);
        marketReturns = marketReturns.slice(-size);

        const link = correlation(coinReturns, marketReturns);

        // Beta: BTC %1 oynadığında bu coin ortalama kaç oynuyor.
        const marketVariance =
            marketReturns.reduce(
                (total, value) => total + value * value,
                0
            ) / size;

        let beta = 0;

        if (marketVariance > 0) {
            let covariance = 0;

            for (let index = 0; index < size; index += 1) {
                covariance += coinReturns[index] * marketReturns[index];
            }

            beta = covariance / size / marketVariance;
        }

        // BTC'nin aynı pencerede kendi hareketi.
        const first =
            reference.length > size
                ? reference[reference.length - size - 1].close
                : 0;

        const last = reference[reference.length - 1].close;

        const change = first > 0 ? ((last - first) / first) * 100 : 0;

        const limits = root.SBConfig.market;

        /* Korelasyon zayıfsa lokomotifin yönü bu coin için bilgi
           taşımaz; zorlama bir sinyal üretilmez. */
        if (Math.abs(link) < limits.linkMin) {
            return {
                correlation: roundTo(link, 3),
                beta: roundTo(beta, 2),
                reference_change: roundTo(change, 3),
                direction: 0,
                strength: 0,
                text:
                    "BTC ile bağı zayıf (korelasyon " +
                    link.toFixed(2) +
                    "); kendi grafiğiyle hareket ediyor.",
            };
        }

        // Ters korelasyonlu coin BTC'nin tersine gider.
        const signed = change * (link >= 0 ? 1 : -1);

        const magnitude = Math.min(
            Math.abs(signed) / limits.moveFull,
            1
        );

        const strength =
            magnitude *
            Math.abs(link) *
            Math.min(Math.max(Math.abs(beta), 0.3), 1.5);

        let direction = 0;

        if (strength > 0 && Math.abs(signed) >= limits.moveMin) {
            direction = signed > 0 ? 1 : -1;
        }

        let text;

        if (direction === 0) {
            text =
                "BTC yatay (%" +
                (change >= 0 ? "+" : "") +
                change.toFixed(2) +
                "); lokomotif bir yön dayatmıyor.";
        } else {
            text =
                "BTC %" +
                (change >= 0 ? "+" : "") +
                change.toFixed(2) +
                " hareket etti; korelasyon " +
                link.toFixed(2) +
                ", beta " +
                beta.toFixed(2) +
                " — bu coini " +
                (direction > 0 ? "yukarı" : "aşağı") +
                " çekiyor.";
        }

        return {
            correlation: roundTo(link, 3),
            beta: roundTo(beta, 2),
            reference_change: roundTo(change, 3),
            direction: direction,
            strength: roundTo(Math.min(strength, 1), 3),
            text: text,
        };
    }

    /* Fiyatın davranışı: yükselen mi düşen mi yapı kuruyor?
       analysis/indicators.py -> market_structure */
    function marketStructure(candles, strength, lookback) {
        const config = (root.SBConfig || {}).structure || {};

        strength =
            strength === undefined ? config.strength || 3 : strength;
        lookback =
            lookback === undefined ? config.lookback || 90 : lookback;

        const empty = {
            direction: 0,
            strength: 0,
            kind: "",
            text: "",
            broke: 0,
            high: 0,
            low: 0,
        };

        if (candles.length < lookback) return empty;

        const window = candles.slice(-lookback);
        const swings = swingPoints(window, strength);

        const highs = swings.highs;
        const lows = swings.lows;

        if (highs.length < 2 || lows.length < 2) return empty;

        const lastHigh = highs[highs.length - 1].price;
        const lastLow = lows[lows.length - 1].price;

        const higherHigh = lastHigh > highs[highs.length - 2].price;
        const higherLow = lastLow > lows[lows.length - 2].price;
        const lowerHigh = lastHigh < highs[highs.length - 2].price;
        const lowerLow = lastLow < lows[lows.length - 2].price;

        let shape = 0;

        if (higherHigh && higherLow) shape = 1;
        else if (lowerHigh && lowerLow) shape = -1;

        const close = window[window.length - 1].close;

        // Kırılım kapanışla ölçülür.
        let broke = 0;

        if (close > lastHigh) broke = 1;
        else if (close < lastLow) broke = -1;

        if (broke && shape && broke !== shape) {
            return {
                direction: broke,
                strength: 1,
                kind: "kirilim",
                text:
                    broke > 0
                        ? "Düşen yapı kırıldı: fiyat son tepeyi kapanışla aştı."
                        : "Yükselen yapı kırıldı: fiyat son dibi kapanışla kaybetti.",
                broke: broke,
                high: lastHigh,
                low: lastLow,
            };
        }

        if (broke && broke === shape) {
            return {
                direction: shape,
                strength: 0.85,
                kind: "surus",
                text:
                    shape > 0
                        ? "Yükselen yapı sürüyor: yeni tepe kapanışla aşıldı."
                        : "Düşen yapı sürüyor: yeni dip kapanışla kırıldı.",
                broke: broke,
                high: lastHigh,
                low: lastLow,
            };
        }

        if (broke) {
            return {
                direction: broke,
                strength: 0.5,
                kind: "belirsiz",
                text:
                    broke > 0
                        ? "Yapı belirsiz ama fiyat son tepeyi aştı."
                        : "Yapı belirsiz ama fiyat son dibi kaybetti.",
                broke: broke,
                high: lastHigh,
                low: lastLow,
            };
        }

        if (shape) {
            return {
                direction: shape,
                strength: 0.6,
                kind: "yapi",
                text:
                    shape > 0
                        ? "Yapı yükselen: tepeler ve dipler yukarı taşınıyor."
                        : "Yapı düşen: tepeler ve dipler aşağı taşınıyor.",
                broke: 0,
                high: lastHigh,
                low: lastLow,
            };
        }

        return {
            direction: 0,
            strength: 0,
            kind: "belirsiz",
            text: "Yapı belirsiz: tepe ve dipler bir yön kurmuyor.",
            broke: 0,
            high: lastHigh,
            low: lastLow,
        };
    }

    /* Fitille delinip kapanışla geri alınan seviye.
       analysis/indicators.py -> liquidity_sweep */
    function liquiditySweep(candles, strength, lookback, recent) {
        const config = (root.SBConfig || {}).liquidity || {};
        const shape = (root.SBConfig || {}).structure || {};

        strength =
            strength === undefined ? shape.strength || 3 : strength;
        lookback =
            lookback === undefined ? config.lookback || 60 : lookback;
        recent = recent === undefined ? config.recent || 3 : recent;

        const depthMin =
            config.depthMin === undefined ? 0.15 : config.depthMin;
        const depthFull =
            config.depthFull === undefined ? 0.8 : config.depthFull;

        const empty = {
            direction: 0,
            strength: 0,
            kind: "",
            text: "",
            level: 0,
            depth: 0,
            age: 0,
        };

        if (candles.length < lookback) return empty;

        const window = candles.slice(-lookback);
        const swings = swingPoints(window, strength);

        const span = atr(window);

        if (span <= 0) return empty;

        const limit = Math.min(recent, window.length);

        for (let age = 0; age < limit; age += 1) {
            const index = window.length - 1 - age;
            const candle = window[index];

            const lowsBefore = swings.lows.filter(
                (point) => point.index < index
            );
            const highsBefore = swings.highs.filter(
                (point) => point.index < index
            );

            const downLevel = lowsBefore.length
                ? lowsBefore[lowsBefore.length - 1].price
                : 0;
            const upLevel = highsBefore.length
                ? highsBefore[highsBefore.length - 1].price
                : 0;

            const sweptDown =
                lowsBefore.length > 0 &&
                candle.low < downLevel &&
                candle.close > downLevel;

            const sweptUp =
                highsBefore.length > 0 &&
                candle.high > upLevel &&
                candle.close < upLevel;

            // İki tarafı birden süpüren mum bir yön söylemiyor.
            if (sweptDown && sweptUp) continue;

            let depth;
            let level;
            let direction;

            if (sweptDown) {
                depth = (downLevel - candle.low) / span;
                level = downLevel;
                direction = 1;
            } else if (sweptUp) {
                depth = (candle.high - upLevel) / span;
                level = upLevel;
                direction = -1;
            } else {
                continue;
            }

            if (depth < depthMin) continue;

            const freshness = 1 - age * 0.2;

            const power = Math.min(depth / depthFull, 1) * freshness;

            return {
                direction: direction,
                strength: roundTo(power, 3),
                kind: direction > 0 ? "boga" : "ayi",
                text:
                    direction > 0
                        ? "Son dip fitille delindi ama kapanış geri aldı: aşağıdaki emirler toplandı."
                        : "Son tepe fitille delindi ama kapanış geri düştü: yukarıdaki emirler toplandı.",
                level: level,
                depth: roundTo(depth, 3),
                age: age,
            };
        }

        return empty;
    }

    function candleBodyStats(candles, window) {
        window = window || 10;

        const sample = candles.slice(-window);

        if (!sample.length) {
            return {
                bullish_ratio: 0.5,
                body_ratio: 0,
                upper_wick_ratio: 0,
                lower_wick_ratio: 0,
            };
        }

        let bullish = 0;
        let bodies = 0;
        let upper = 0;
        let lower = 0;
        let spans = 0;

        sample.forEach((candle) => {
            if (candle.close >= candle.open) bullish += 1;

            const span = candle.high - candle.low;

            if (span <= 0) return;

            const bodyHigh = Math.max(candle.open, candle.close);
            const bodyLow = Math.min(candle.open, candle.close);

            bodies += Math.abs(candle.close - candle.open);
            upper += candle.high - bodyHigh;
            lower += bodyLow - candle.low;
            spans += span;
        });

        if (spans <= 0) spans = 1;

        return {
            bullish_ratio: bullish / sample.length,
            body_ratio: bodies / spans,
            upper_wick_ratio: upper / spans,
            lower_wick_ratio: lower / spans,
        };
    }

    root.SBIndicators = {
        divergence: divergence,
        marketAlignment: marketAlignment,
        marketStructure: marketStructure,
        liquiditySweep: liquiditySweep,
        correlation: correlation,
        returns: returns,
        emaSeries: emaSeries,
        emaLast: emaLast,
        sma: sma,
        standardDeviation: standardDeviation,
        rsiSeries: rsiSeries,
        rsi: rsi,
        stochasticRsi: stochasticRsi,
        macd: macd,
        trueRanges: trueRanges,
        atr: atr,
        bollinger: bollinger,
        squeezeRatio: squeezeRatio,
        adx: adx,
        linearRegression: linearRegression,
        volumeRatio: volumeRatio,
        onBalanceVolume: onBalanceVolume,
        obvTrend: obvTrend,
        takerBuyRatio: takerBuyRatio,
        vwap: vwap,
        volumeProfile: volumeProfile,
        supportResistance: supportResistance,
        swingPoints: swingPoints,
        clusterLevels: clusterLevels,
        fibonacciLevels: fibonacciLevels,
        candleBodyStats: candleBodyStats,
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
