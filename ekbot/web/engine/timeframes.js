/* Zaman dilimi uyumu — signals/timeframes.py portu.

   K3 üç vadenin tahminlerini karşılaştırır; burası mumların
   gerçek trendini karşılaştırır. Üst zaman dilimi daha ağır basar. */

(function (root) {
    "use strict";

    const indicators = root.SBIndicators;

    const MIN_SEPARATION_PERCENT = 0.15;
    const MIN_CANDLES = 55;

    const INTERVAL_WEIGHTS = {
        "1m": 0.4,
        "3m": 0.5,
        "5m": 0.6,
        "15m": 0.8,
        "30m": 0.9,
        "1h": 1.0,
        "2h": 1.1,
        "4h": 1.3,
        "6h": 1.4,
        "12h": 1.5,
        "1d": 1.8,
    };

    const DEFAULT_WEIGHT = 1.0;

    function unavailable(reason) {
        return {
            available: false,
            frames: [],
            dominant: "neutral",
            score: 0,
            aligned: 0,
            total: 0,
            label: "OKUNAMADI",
            reason: reason,
            notes: [],
        };
    }

    function weightOf(interval) {
        const weight = INTERVAL_WEIGHTS[interval];

        return weight === undefined ? DEFAULT_WEIGHT : weight;
    }

    function readFrame(interval, candles) {
        if (!candles || candles.length < MIN_CANDLES) return null;

        const closes = candles.map((candle) => Number(candle.close));

        const fast = indicators.emaLast(closes, 20);
        const slow = indicators.emaLast(closes, 50);

        if (slow <= 0) return null;

        const separation = ((fast - slow) / slow) * 100;

        let direction;

        if (separation >= MIN_SEPARATION_PERCENT) {
            direction = "up";
        } else if (separation <= -MIN_SEPARATION_PERCENT) {
            direction = "down";
        } else {
            direction = "neutral";
        }

        const strength = Math.min(Math.abs(separation) / 2.0, 1.0);

        return {
            interval: interval,
            direction: direction,
            separation_percent: separation,
            strength: strength,
            weight: weightOf(interval),
        };
    }

    function build(candlesByInterval, order) {
        const keys =
            order ||
            Object.keys(candlesByInterval).sort(
                (left, right) => weightOf(left) - weightOf(right)
            );

        const frames = [];

        keys.forEach((interval) => {
            const frame = readFrame(
                interval,
                candlesByInterval[interval] || []
            );

            if (frame) frames.push(frame);
        });

        if (frames.length < 2) {
            return unavailable(
                "Karşılaştırma için yeterli zaman dilimi okunamadı."
            );
        }

        let score = 0;
        let totalWeight = 0;

        frames.forEach((frame) => {
            totalWeight += frame.weight;

            if (frame.direction === "up") {
                score += frame.weight * frame.strength;
            } else if (frame.direction === "down") {
                score -= frame.weight * frame.strength;
            }
        });

        score = totalWeight > 0 ? score / totalWeight : 0;

        let dominant;

        if (score >= 0.12) {
            dominant = "up";
        } else if (score <= -0.12) {
            dominant = "down";
        } else {
            dominant = "neutral";
        }

        let aligned = 0;
        let against = 0;

        frames.forEach((frame) => {
            if (frame.direction === dominant) {
                aligned += 1;
            } else if (frame.direction !== "neutral") {
                against += 1;
            }
        });

        const notes = [];

        let highest = frames[0];

        frames.forEach((frame) => {
            if (frame.weight > highest.weight) highest = frame;
        });

        let label;

        if (dominant === "neutral") {
            label = "YÖN YOK";
            notes.push(
                "Zaman dilimleri ortak bir yön göstermiyor; " +
                    "piyasa yatay."
            );
        } else if (against === 0 && aligned === frames.length) {
            label = "TAM UYUM";
            notes.push("Bütün zaman dilimleri aynı yöne bakıyor.");
        } else if (aligned > against) {
            label = "ÇOĞUNLUK UYUMLU";
            notes.push(
                aligned +
                    " dilim aynı yönde, " +
                    against +
                    " dilim ters."
            );
        } else {
            label = "KARIŞIK";
            notes.push(
                "Zaman dilimleri çelişiyor: " +
                    against +
                    " dilim ters yönde."
            );
        }

        if (
            highest.direction !== dominant &&
            highest.direction !== "neutral"
        ) {
            notes.push(
                "En üst dilim (" +
                    highest.interval +
                    ") ters yönde — alt dilimdeki hareket tepki " +
                    "olabilir."
            );
        }

        return {
            available: true,
            frames: frames,
            dominant: dominant,
            score: score,
            aligned: aligned,
            total: frames.length,
            label: label,
            reason: "",
            notes: notes,
        };
    }

    root.SBTimeframes = {
        build: build,
        readFrame: readFrame,
        weightOf: weightOf,
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
