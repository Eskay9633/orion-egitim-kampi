/* Sinyal kuralları — signals/rules.py portu.

   Tahmin motoru "ne olabilir" der; kural motoru "sinyal üretilir
   mi" der. Engelleyici kurallar sağlanmazsa sinyal üretilmez. */

(function (root) {
    "use strict";

    const fixed = root.SBFormat.fixed;
    const roundTo = root.SBFormat.roundTo;

    const PASS = "pass";
    const FAIL = "fail";
    const BLOCK = "block";
    const INFO = "info";

    function rule(code, title, status, detail, weight) {
        return {
            code: code,
            title: title,
            status: status,
            detail: detail,
            weight: weight || 0,
        };
    }

    function compactMoney(value) {
        const units = [
            [1e9, "Mr"],
            [1e6, "M"],
            [1e3, "B"],
        ];

        for (let index = 0; index < units.length; index += 1) {
            if (Math.abs(value) >= units[index][0]) {
                return (
                    fixed(value / units[index][0], 1) + units[index][1]
                );
            }
        }

        return fixed(value, 0);
    }

    function ruleDataQuality(reports, limits) {
        if (!reports || !reports.length) {
            return rule(
                "K1",
                "Veri kalitesi",
                BLOCK,
                "Mum verisi alınamadı."
            );
        }

        const stale = reports
            .filter((report) => report.stale)
            .map((report) => report.interval);

        const thin = reports
            .filter(
                (report) =>
                    (report.closed_count || 0) < limits.minClosedCandles
            )
            .map((report) => report.interval);

        const gapped = reports
            .filter((report) => (report.gaps || 0) > limits.maxGaps)
            .map((report) => report.interval);

        if (stale.length) {
            return rule(
                "K1",
                "Veri kalitesi",
                BLOCK,
                "Veri güncel değil: " + stale.join(", ") + "."
            );
        }

        if (thin.length) {
            return rule(
                "K1",
                "Veri kalitesi",
                BLOCK,
                "Yeterli kapanmış mum yok: " + thin.join(", ") + "."
            );
        }

        if (gapped.length) {
            return rule(
                "K1",
                "Veri kalitesi",
                FAIL,
                "Mum serisinde boşluk var: " + gapped.join(", ") + ".",
                6
            );
        }

        return rule(
            "K1",
            "Veri kalitesi",
            PASS,
            "Tüm vadelerde mum verisi güncel ve kesintisiz.",
            6
        );
    }

    function ruleLiquidity(ticker, orderBook, limits) {
        const volume = Number(ticker.quote_volume || 0);

        if (volume < limits.minQuoteVolume) {
            return rule(
                "K2",
                "Likidite",
                BLOCK,
                "24 saatlik hacim " +
                    compactMoney(volume) +
                    " $ — eşik " +
                    compactMoney(limits.minQuoteVolume) +
                    " $."
            );
        }

        const spread = Number(
            (orderBook && orderBook.spread_percent) || 0
        );

        if (spread > limits.maxSpreadPercent) {
            return rule(
                "K2",
                "Likidite",
                BLOCK,
                "Alış-satış makası %" +
                    fixed(spread, 2) +
                    " — çok geniş."
            );
        }

        return rule(
            "K2",
            "Likidite",
            PASS,
            "Hacim " +
                compactMoney(volume) +
                " $, makas %" +
                fixed(spread, 3) +
                ".",
            8
        );
    }

    function ruleHorizonAgreement(consensus, horizons) {
        const usable = Object.keys(horizons)
            .map((key) => horizons[key])
            .filter((horizon) => !horizon.error);

        if (usable.length < 2) {
            return rule(
                "K3",
                "Vade uyumu",
                FAIL,
                "Yeterli vade hesaplanamadı.",
                18
            );
        }

        const agreement = consensus.agreement || 0;

        const count =
            consensus.horizon_count === undefined
                ? usable.length
                : consensus.horizon_count;

        if (agreement === count && count >= 3) {
            return rule(
                "K3",
                "Vade uyumu",
                PASS,
                "Kısa, orta ve uzun vade aynı yönü gösteriyor.",
                18
            );
        }

        if (agreement >= 2) {
            return rule(
                "K3",
                "Vade uyumu",
                PASS,
                "Vadelerin çoğunluğu aynı yönde.",
                12
            );
        }

        return rule(
            "K3",
            "Vade uyumu",
            FAIL,
            "Vadeler farklı yönleri gösteriyor.",
            18
        );
    }

    function ruleTrendStrength(horizon, limits) {
        const adx = Number(horizon.indicators.adx);

        if (adx >= limits.minAdx) {
            return rule(
                "K4",
                "Trend gücü",
                PASS,
                "ADX " + fixed(adx, 1) + " — yönlü hareket var.",
                12
            );
        }

        return rule(
            "K4",
            "Trend gücü",
            FAIL,
            "ADX " +
                fixed(adx, 1) +
                " — piyasa yönsüz, bant içi hareket olası.",
            12
        );
    }

    function ruleVolumeConfirmation(horizon, direction, limits) {
        const indicators = horizon.indicators;
        const ratio = Number(indicators.volume_ratio);
        const taker = Number(indicators.taker_buy_ratio);

        const aligned = direction === "up" ? taker >= 0.5 : taker <= 0.5;

        if (ratio >= limits.minVolumeRatio && aligned) {
            return rule(
                "K5",
                "Hacim onayı",
                PASS,
                "Hacim ortalamanın " +
                    fixed(ratio, 2) +
                    " katı, agresif alıcı %" +
                    fixed(taker * 100, 0) +
                    ".",
                14
            );
        }

        if (ratio < limits.minVolumeRatio) {
            return rule(
                "K5",
                "Hacim onayı",
                FAIL,
                "Hacim zayıf (" + fixed(ratio, 2) + "x).",
                14
            );
        }

        return rule(
            "K5",
            "Hacim onayı",
            FAIL,
            "İşlem yönü tahminle uyuşmuyor (agresif alıcı %" +
                fixed(taker * 100, 0) +
                ").",
            14
        );
    }

    function ruleOrderBook(orderBook, direction, price, limits) {
        if (!orderBook) {
            return rule(
                "K6",
                "Emir defteri",
                FAIL,
                "Emir defteri okunamadı.",
                10
            );
        }

        const imbalance = Number(orderBook.imbalance || 0);
        const signed = direction === "up" ? imbalance : -imbalance;

        const walls =
            direction === "up"
                ? orderBook.ask_walls || []
                : orderBook.bid_walls || [];

        const blocking = walls.filter(
            (wall) =>
                price > 0 &&
                (Math.abs(wall.price - price) / price) * 100 <= 0.5
        );

        if (blocking.length) {
            return rule(
                "K6",
                "Emir defteri",
                FAIL,
                "Fiyatın hemen önünde büyük emir duvarı var (" +
                    root.SBForecast.formatSixSignificant(
                        blocking[0].price
                    ) +
                    ").",
                10
            );
        }

        if (signed >= limits.minImbalance) {
            return rule(
                "K6",
                "Emir defteri",
                PASS,
                "Derinlik dengesi tahmin yönünde (%" +
                    fixed(signed * 100, 0) +
                    ").",
                10
            );
        }

        return rule(
            "K6",
            "Emir defteri",
            FAIL,
            "Derinlik dengesi tahmini desteklemiyor (%" +
                fixed(signed * 100, 0) +
                ").",
            10
        );
    }

    function ruleOverextension(change24h, horizon, direction, limits) {
        const rsiValue = Number(horizon.indicators.rsi);

        if (direction === "up") {
            if (change24h >= limits.overextendedPercent) {
                return rule(
                    "K7",
                    "Aşırı uzama",
                    BLOCK,
                    "24 saatte %" +
                        fixed(change24h, 1) +
                        " yükselmiş; kovalama yapılmaz."
                );
            }

            if (rsiValue >= limits.maxRsi) {
                return rule(
                    "K7",
                    "Aşırı uzama",
                    BLOCK,
                    "RSI " +
                        fixed(rsiValue, 0) +
                        " — aşırı alım bölgesinde."
                );
            }
        } else {
            if (change24h <= -limits.overextendedPercent) {
                return rule(
                    "K7",
                    "Aşırı uzama",
                    BLOCK,
                    "24 saatte %" +
                        fixed(change24h, 1) +
                        " düşmüş; tepki riski yüksek."
                );
            }

            if (rsiValue <= limits.minRsi) {
                return rule(
                    "K7",
                    "Aşırı uzama",
                    BLOCK,
                    "RSI " +
                        fixed(rsiValue, 0) +
                        " — aşırı satım bölgesinde."
                );
            }
        }

        return rule(
            "K7",
            "Aşırı uzama",
            PASS,
            "24 saatlik hareket (%" +
                fixed(change24h, 1) +
                ") makul sınırda.",
            10
        );
    }

    function ruleRiskReward(horizon, direction, limits) {
        const targets =
            direction === "up" ? horizon.up_targets : horizon.down_targets;

        if (!targets || !targets.length) {
            return rule(
                "K8",
                "Risk / ödül",
                FAIL,
                "Hesaplanabilir hedef bulunamadı.",
                14
            );
        }

        const price = Number(horizon.price);
        const reward = Math.abs(targets[0].price - price);
        const risk = Math.abs(horizon.invalidation.price - price);

        if (risk <= 0) {
            return rule(
                "K8",
                "Risk / ödül",
                FAIL,
                "Senaryo sınırı hesaplanamadı.",
                14
            );
        }

        const ratio = reward / risk;

        if (ratio >= limits.minRiskReward) {
            return rule(
                "K8",
                "Risk / ödül",
                PASS,
                "İlk hedefe oran " + fixed(ratio, 2) + "R.",
                14
            );
        }

        return rule(
            "K8",
            "Risk / ödül",
            FAIL,
            "Oran " +
                fixed(ratio, 2) +
                "R — eşik " +
                fixed(limits.minRiskReward, 2) +
                "R.",
            14
        );
    }

    function ruleConfidence(horizon, limits) {
        const confidence = Number(horizon.confidence);

        if (confidence >= limits.minConfidence) {
            return rule(
                "K9",
                "Güven eşiği",
                PASS,
                "Tahmin güveni " + fixed(confidence, 0) + ".",
                8
            );
        }

        return rule(
            "K9",
            "Güven eşiği",
            FAIL,
            "Tahmin güveni " +
                fixed(confidence, 0) +
                " — eşik " +
                fixed(limits.minConfidence, 0) +
                ".",
            8
        );
    }

    function ruleVolatility(horizon) {
        const indicators = horizon.indicators;
        const squeeze = Number(indicators.squeeze_ratio);

        const atrPercent = horizon.price
            ? (indicators.atr / horizon.price) * 100
            : 0;

        if (squeeze < 0.7) {
            return rule(
                "K10",
                "Oynaklık",
                INFO,
                "Volatilite sıkışmış; ani ve iki yönlü hareket gelebilir."
            );
        }

        if (atrPercent > 3) {
            return rule(
                "K10",
                "Oynaklık",
                INFO,
                "Mum başına ortalama hareket %" +
                    fixed(atrPercent, 2) +
                    "; pozisyon küçük tutulmalı."
            );
        }

        return rule(
            "K10",
            "Oynaklık",
            INFO,
            "Oynaklık normal (%" + fixed(atrPercent, 2) + " ATR)."
        );
    }

    function ruleFutures(futures, direction) {
        if (!futures || !futures.available) {
            return rule(
                "K11",
                "Vadeli konumlanma",
                INFO,
                "Bu parite için vadeli veri yok."
            );
        }

        const bias = Number(futures.bias || 0);
        const signed = direction === "up" ? bias : -bias;

        const detail =
            (futures.notes || []).slice(0, 2).join("; ") ||
            futures.label ||
            "";

        if (signed >= 0.2) {
            return rule("K11", "Vadeli konumlanma", PASS, detail, 8);
        }

        if (signed <= -0.2) {
            return rule("K11", "Vadeli konumlanma", FAIL, detail, 8);
        }

        return rule("K11", "Vadeli konumlanma", INFO, detail);
    }

    function ruleTape(tape, direction) {
        if (!tape || !tape.available) {
            return rule(
                "K12",
                "Emir akışı",
                INFO,
                (tape && tape.reason) || "Akış verisi yok."
            );
        }

        const score = Number(tape.score || 0);
        const signed = direction === "up" ? score : -score;

        const detail = (tape.notes || []).slice(0, 2).join("; ");

        if (signed <= -0.6) {
            return rule(
                "K12",
                "Emir akışı",
                BLOCK,
                "Akış tahminin tersini gösteriyor. " + detail
            );
        }

        if (signed >= 0.25) {
            return rule("K12", "Emir akışı", PASS, detail, 10);
        }

        if (signed <= -0.25) {
            return rule("K12", "Emir akışı", FAIL, detail, 10);
        }

        return rule("K12", "Emir akışı", INFO, detail);
    }

    /* K13 — Fiyat piyasa geneli mi, tek borsaya mı özgü? */
    function ruleExchangeSpread(quotes, direction, limits) {
        if (!quotes || !quotes.available) {
            return rule(
                "K13",
                "Borsa uyumu",
                INFO,
                (quotes && quotes.reason) ||
                    "Borsa karşılaştırması yapılamadı."
            );
        }

        const spread = Number(quotes.spread_percent || 0);
        const premium = Number(quotes.premium_percent || 0);
        const sources = Number(quotes.sources || 0);

        const detail =
            sources + " borsa okundu, fark %" + fixed(spread, 2) + ".";

        if (spread >= limits.quoteSpreadAlert) {
            return rule(
                "K13",
                "Borsa uyumu",
                FAIL,
                detail + " Fiyat borsalar arasında ayrışıyor.",
                6
            );
        }

        const signed = direction === "up" ? premium : -premium;

        if (
            spread >= limits.quoteSpreadWarn &&
            signed >= limits.quoteSpreadWarn
        ) {
            return rule(
                "K13",
                "Borsa uyumu",
                FAIL,
                detail +
                    " Hareket ağırlıkla Binance'te, diğerleri takip " +
                    "etmemiş.",
                6
            );
        }

        if (spread >= limits.quoteSpreadWarn) {
            return rule("K13", "Borsa uyumu", INFO, detail);
        }

        return rule(
            "K13",
            "Borsa uyumu",
            PASS,
            detail + " Fiyat piyasa geneliyle uyumlu.",
            6
        );
    }

    /* K14 — Üst zaman dilimi bu yönü destekliyor mu? */
    function ruleTimeframeAgreement(timeframes, direction) {
        if (!timeframes || !timeframes.available) {
            return rule(
                "K14",
                "Zaman dilimi uyumu",
                INFO,
                (timeframes && timeframes.reason) ||
                    "Zaman dilimleri okunamadı."
            );
        }

        const score = Number(timeframes.score || 0);
        const signed = direction === "up" ? score : -score;

        const detail =
            (timeframes.notes || []).slice(0, 2).join("; ") ||
            timeframes.label ||
            "";

        if (signed >= 0.15) {
            return rule("K14", "Zaman dilimi uyumu", PASS, detail, 12);
        }

        if (signed <= -0.15) {
            return rule("K14", "Zaman dilimi uyumu", FAIL, detail, 12);
        }

        return rule("K14", "Zaman dilimi uyumu", INFO, detail);
    }

    // Alım kararının özet cümlesi yalnız gerçekten sağlanan onayları
    // söyler (Python: confirmation_summary).
    const CONFIRMATION_PARTS = [
        ["K4", "trend"],
        ["K5", "hacim"],
        ["K6", "emir defteri"],
    ];

    function joinTr(words) {
        if (words.length <= 1) return words.join("");
        return words.slice(0, -1).join(", ") + " ve " + words[words.length - 1];
    }

    function confirmationSummary(checks) {
        const status = {};
        checks.forEach((check) => {
            status[check.code] = check.status;
        });

        const passed = CONFIRMATION_PARTS
            .filter(([code]) => status[code] === PASS)
            .map(([, name]) => name);
        const failed = CONFIRMATION_PARTS
            .filter(([code]) => status[code] === FAIL)
            .map(([, name]) => name);
        const unknown = CONFIRMATION_PARTS
            .filter(([code]) => status[code] !== PASS && status[code] !== FAIL)
            .map(([, name]) => name);

        const tail = "giriş bölgesi ve senaryo sınırı takip edilmeli.";

        if (passed.length === CONFIRMATION_PARTS.length) {
            return "Trend, hacim ve emir defteri aynı yönde; " + tail;
        }

        const parts = [];
        if (passed.length) parts.push("onaylayan: " + joinTr(passed));
        if (failed.length) parts.push("onaylamayan: " + joinTr(failed));
        if (unknown.length) parts.push("ölçülemeyen: " + joinTr(unknown));

        return (
            "Kural notu eşiği geçti; " + parts.join("; ") + ". " +
            tail.charAt(0).toUpperCase() + tail.slice(1)
        );
    }

    function summarize(checks, direction, limits) {
        const blockers = checks.filter(
            (check) => check.status === BLOCK
        );

        const scored = checks.filter(
            (check) =>
                (check.status === PASS || check.status === FAIL) &&
                check.weight > 0
        );

        const totalWeight =
            scored.reduce((total, check) => total + check.weight, 0) || 1;

        const earned = scored
            .filter((check) => check.status === PASS)
            .reduce((total, check) => total + check.weight, 0);

        const score = (earned / totalWeight) * 100;

        let verdict;

        if (blockers.length) {
            verdict = {
                action: "UZAK DUR",
                label: "KURAL ENGELİ",
                tone: "danger",
                summary: blockers[0].detail,
            };
        } else if (score >= limits.signalScore && direction === "up") {
            verdict = {
                action: "ALIM İZLENEBİLİR",
                label: "KURALLAR SAĞLANDI",
                tone: "positive",
                summary: confirmationSummary(checks),
            };
        } else if (score >= limits.signalScore && direction === "down") {
            verdict = {
                action: "SATIŞ BASKISI",
                label: "KURALLAR SAĞLANDI",
                tone: "danger",
                summary:
                    "Aşağı senaryo kurallarla destekleniyor; " +
                    "yeni alım için uygun koşul yok.",
            };
        } else {
            verdict = {
                action: "BEKLE",
                label: "KURALLAR YETERSİZ",
                tone: "neutral",
                summary:
                    "Kuralların bir kısmı sağlanmıyor; " +
                    "onay gelene kadar beklenmeli.",
            };
        }

        return {
            verdict: verdict,
            direction: direction,
            score: roundTo(score, 1),
            threshold: limits.signalScore,
            blocked: blockers.length > 0,
            passed: checks
                .filter((check) => check.status === PASS)
                .map((check) => check.code),
            failed: checks
                .filter((check) => check.status === FAIL)
                .map((check) => check.code),
            rules: checks,
        };
    }

    /* K15 — Veri güveni. Bot kendi verisinden emin olamıyorsa
       iddiası da o kadar olmalı.

       K1 veriyi geçer/geçmez diye eler; bu kural ne kadar
       güvenilebileceğini ölçer ve düşükse notu kırar. Sinyali
       susturmaz: karar kullanıcıda kalır, ama abartılı bir güven
       gösterilmez. */
    function ruleDataTrust(dataConfidence, limits) {
        if (!dataConfidence) {
            return rule(
                "K15",
                "Veri güveni",
                INFO,
                "Veri güveni ölçülmedi."
            );
        }

        const score = dataConfidence.score || 0;
        const level = dataConfidence.level || "?";

        const reasons = (dataConfidence.reasons || [])
            .slice(0, 2)
            .map((item) => item.text)
            .join("; ");

        if (score >= limits.dataTrustPass) {
            return rule(
                "K15",
                "Veri güveni",
                PASS,
                "Veri güveni " +
                    level +
                    " (%" +
                    score +
                    "); ölçüler dayanaklı.",
                8
            );
        }

        return rule(
            "K15",
            "Veri güveni",
            FAIL,
            ("Veri güveni " +
                level +
                " (%" +
                score +
                "). " +
                reasons).trim(),
            8
        );
    }

    function evaluate(options) {
        const ticker = options.ticker;
        const forecast = options.forecast;
        const orderBook = options.orderBook || null;
        const qualityReports = options.qualityReports || [];
        const limits = options.config;

        const referenceKey = options.referenceHorizon || "short";

        const horizons = forecast.horizons || {};
        const consensus = forecast.consensus || {};

        let horizon = horizons[referenceKey];

        if (!horizon || horizon.error) {
            horizon = null;

            Object.keys(horizons).some((key) => {
                if (!horizons[key].error) {
                    horizon = horizons[key];
                    return true;
                }

                return false;
            });
        }

        const change24h = Number(ticker.change_percent || 0);
        const price = Number(ticker.price || 0);

        const checks = [
            ruleDataQuality(qualityReports, limits),
            ruleLiquidity(ticker, orderBook, limits),
        ];

        if (!horizon) {
            checks.push(
                rule(
                    "K3",
                    "Vade uyumu",
                    BLOCK,
                    "Hiçbir vade için tahmin üretilemedi."
                )
            );

            return summarize(checks, "neutral", limits);
        }

        let direction = consensus.direction || horizon.primary_direction;

        if (direction === "neutral") {
            direction = horizon.primary_direction;
        }

        checks.push(ruleHorizonAgreement(consensus, horizons));
        checks.push(ruleTrendStrength(horizon, limits));
        checks.push(ruleVolumeConfirmation(horizon, direction, limits));
        checks.push(ruleOrderBook(orderBook, direction, price, limits));
        checks.push(
            ruleOverextension(change24h, horizon, direction, limits)
        );
        checks.push(ruleRiskReward(horizon, direction, limits));
        checks.push(ruleConfidence(horizon, limits));
        checks.push(ruleVolatility(horizon));
        checks.push(ruleFutures(options.futures || null, direction));
        checks.push(ruleTape(options.tape || null, direction));
        checks.push(
            ruleExchangeSpread(options.quotes || null, direction, limits)
        );
        checks.push(
            ruleTimeframeAgreement(options.timeframes || null, direction)
        );
        checks.push(
            ruleDataTrust(options.dataConfidence || null, limits)
        );

        return summarize(checks, direction, limits);
    }

    root.SBRules = {
        PASS: PASS,
        FAIL: FAIL,
        BLOCK: BLOCK,
        INFO: INFO,
        evaluate: evaluate,
        ruleFutures: ruleFutures,
        ruleTape: ruleTape,
        ruleExchangeSpread: ruleExchangeSpread,
        ruleTimeframeAgreement: ruleTimeframeAgreement,
        ruleOrderBook: ruleOrderBook,
        ruleRiskReward: ruleRiskReward,
        confirmationSummary: confirmationSummary,
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
