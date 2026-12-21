/* Veriye ne kadar güvenilebileceğini ölçen araçlar.

   İki iş yapar:

   1. Aykırı baskı tespiti. Borsadan gelen tek bir hatalı tik ya
      da anlık bir fitil, ortalamaya dayalı ölçüleri savurur. Bir
      mumun gerçek aralığı komşularının medyanının aşırı katıysa
      işaretlenir. Mum silinmez: gerçek bir çöküş de olabilir,
      onu görmemek daha kötüdür.

   2. Dayanıklı oynaklık. ATR aritmetik ortalamadır; tek bir uçuk
      mum onu katlar. Burada her gerçek aralık, komşularından
      çıkan bir tavana kırpılır ve öyle ortalanır.

   Bu dosya `analysis/quality.py` ile aynı davranışı verir. */

(function (root) {
    "use strict";

    const indicators = root.SBIndicators;

    // Medyan mutlak sapmayı standart sapma ölçeğine çeviren
    // sabit (normal dağılım için 1 / 0.6745).
    const MAD_TO_SIGMA = 1.4826;

    function median(values) {
        if (!values.length) return 0;

        const ordered = values.slice().sort((a, b) => a - b);
        const middle = Math.floor(ordered.length / 2);

        if (ordered.length % 2) return ordered[middle];

        return (ordered[middle - 1] + ordered[middle]) / 2;
    }

    /** Medyandan sapmaların medyanı; tek uçuktan etkilenmez. */
    function medianAbsoluteDeviation(values) {
        if (!values.length) return 0;

        const center = median(values);

        return median(values.map((value) => Math.abs(value - center)));
    }

    function outlierCeiling(values, factor) {
        const center = median(values);
        const spread = medianAbsoluteDeviation(values) * MAD_TO_SIGMA;

        if (spread <= 0) {
            return center > 0 ? center * Math.max(factor, 1) : 0;
        }

        return center + spread * factor;
    }

    /**
     * Her değer için komşularından çıkarılan eşik.
     *
     * Ayırt edici olan büyüklük değil sürekliliktir: yalnız
     * fırlayan mum aykırı görünür, gerçek oynaklık patlamasında
     * komşular da genişlediği için eşik onlarla yükselir.
     */
    function localCeilings(values, factor, window) {
        const total = values.length;
        const half = Math.max(Math.floor(window / 2), 4);
        const ceilings = [];

        for (let index = 0; index < total; index += 1) {
            const start = Math.max(0, index - half);
            const end = Math.min(total, index + half + 1);

            // Değerin kendisi eşiğini yükseltmesin.
            const neighbours = values
                .slice(start, index)
                .concat(values.slice(index + 1, end));

            if (neighbours.length < 8) {
                ceilings.push(0);
                continue;
            }

            ceilings.push(outlierCeiling(neighbours, factor));
        }

        return ceilings;
    }

    function config() {
        return root.SBConfig;
    }

    function trueRangeOutliers(candles, factor, window) {
        const ranges = indicators.trueRanges(candles);

        if (ranges.length < 9) {
            return {
                count: 0,
                indices: [],
                max_ratio: 0,
                median_true_range: round(median(ranges), 10),
                share: 0,
            };
        }

        const ceilings = localCeilings(
            ranges,
            factor === undefined ? config().outlierFactor : factor,
            window === undefined ? config().outlierWindow : window
        );

        const indices = [];
        let maxRatio = 0;

        ranges.forEach((value, index) => {
            const ceiling = ceilings[index];

            if (ceiling > 0 && value > ceiling) {
                // trueRanges ilk mumu atlar; konumu geri kaydır.
                indices.push(index + 1);
                maxRatio = Math.max(maxRatio, value / ceiling);
            }
        });

        return {
            count: indices.length,
            indices: indices,
            max_ratio: round(maxRatio, 3),
            median_true_range: round(median(ranges), 10),
            share: round(indices.length / ranges.length, 4),
        };
    }

    function winsorizedTrueRanges(candles, factor, window) {
        const ranges = indicators.trueRanges(candles);

        if (ranges.length < 9) return ranges;

        const ceilings = localCeilings(ranges, factor, window);

        return ranges.map((value, index) =>
            ceilings[index] > 0 ? Math.min(value, ceilings[index]) : value
        );
    }

    /** Tek bir uçuk mumun katlayamadığı ATR. */
    function robustAtr(candles, period, factor, window) {
        if (candles.length < 2) return 0;

        return indicators.sma(
            winsorizedTrueRanges(
                candles,
                factor === undefined ? config().outlierFactor : factor,
                window === undefined ? config().outlierWindow : window
            ),
            period || 14
        );
    }

    /**
     * Analize girecek seriyi onarır.
     *
     * Yalnız kalan aykırı bir mumun yalnızca fitili komşularından
     * çıkan eşiğe çekilir; açılış ve kapanış el değmeden kalır.
     * Böylece trend ve momentum aynen okunur, yalnızca aralığa
     * dayalı ölçüler tek bir hatalı tike teslim olmaz.
     *
     * Ham seri değişmez; grafik ve canlı fiyat onu kullanır.
     */
    function repairCandles(candles, factor, window) {
        const ranges = indicators.trueRanges(candles);

        if (ranges.length < 9) {
            return {
                candles: candles,
                report: { count: 0, indices: [], max_ratio: 0 },
            };
        }

        const ceilings = localCeilings(
            ranges,
            factor === undefined ? config().outlierFactor : factor,
            window === undefined ? config().outlierWindow : window
        );

        const repaired = candles.slice();
        const touched = [];
        let maxRatio = 0;

        ranges.forEach((value, offset) => {
            const ceiling = ceilings[offset];

            if (ceiling <= 0 || value <= ceiling) return;

            const index = offset + 1;
            const candle = candles[index];

            const bodyHigh = Math.max(candle.open, candle.close);
            const bodyLow = Math.min(candle.open, candle.close);

            // Gövde eşikten genişse dokunulmaz: bu bir fitil
            // değil, gerçekten yaşanmış bir hareket.
            if (bodyHigh - bodyLow >= ceiling) return;

            const allowance = (ceiling - (bodyHigh - bodyLow)) / 2;

            const newHigh = Math.min(candle.high, bodyHigh + allowance);
            const newLow = Math.max(candle.low, bodyLow - allowance);

            if (newHigh >= candle.high && newLow <= candle.low) return;

            repaired[index] = Object.assign({}, candle, {
                high: newHigh,
                low: newLow,
                repaired: true,
            });

            touched.push(index);
            maxRatio = Math.max(maxRatio, value / ceiling);
        });

        return {
            candles: repaired,
            report: {
                count: touched.length,
                indices: touched,
                max_ratio: round(maxRatio, 3),
            },
        };
    }

    // ----------------------------------------------------------
    // Veri güveni
    // ----------------------------------------------------------

    /**
     * Veriye ne kadar güvenilebileceğini 0-100 ile söyler.
     *
     * Saf fonksiyon: ağa çıkmaz. Gerekçeler kullanıcıya
     * gösterilir; puan tek başına bir şey anlatmaz, neden
     * düştüğü anlatır.
     */
    function dataConfidence(qualityReports, quotes, clock, orderBook) {
        const limits = config().dataTrust;

        let score = 100;
        const reasons = [];

        function dus(amount, code, text) {
            score -= amount;
            reasons.push({
                code: code,
                text: text,
                penalty: round(amount, 1),
            });
        }

        if (!qualityReports || !qualityReports.length) {
            return {
                score: 0,
                level: "yok",
                reasons: [{
                    code: "veri_yok",
                    text: "Mum verisi alınamadı.",
                    penalty: 100,
                }],
            };
        }

        qualityReports.forEach((report) => {
            const interval = report.interval || "?";

            if (report.stale) {
                dus(
                    limits.stalePenalty,
                    "eski",
                    interval + " verisi güncel değil."
                );
            }

            const gaps = report.gaps || 0;

            if (gaps) {
                dus(
                    Math.min(gaps * limits.gapPenalty, limits.gapPenalty * 3),
                    "delik",
                    interval + " serisinde " + gaps + " boşluk var."
                );
            }

            const outliers = report.outliers || {};
            const count = outliers.count || 0;

            if (count) {
                // Ceza hem sayıya hem uçukluğun derecesine bakar.
                const severity = Math.min(
                    (outliers.max_ratio || 1) / 3,
                    1
                );

                dus(
                    Math.min(count * limits.outlierPenalty, 18) * severity,
                    "aykiri",
                    interval + " serisinde " + count + " aykırı baskı var."
                );
            }

            const closed = report.closed_count || 0;

            if (closed < limits.minCandles) {
                dus(
                    limits.thinPenalty,
                    "az_mum",
                    interval +
                        " için yalnızca " +
                        closed +
                        " kapanmış mum var."
                );
            }

            /* Atılan bozuk satır sessiz kalmamalı. Temizlik
               iyidir ama temizlemek zorunda kalmak, kaynağın o an
               sağlıksız olduğunun kanıtıdır. */
            const dropped = report.dropped || 0;

            if (dropped) {
                dus(
                    Math.min(dropped * limits.corruptPenalty, 18),
                    "bozuk_mum",
                    interval +
                        " serisinde " +
                        dropped +
                        " bozuk mum atıldı."
                );
            }
        });

        if (orderBook) {
            if (orderBook.crossed) {
                dus(
                    limits.crossedPenalty,
                    "capraz_defter",
                    "Emir defteri çapraz: en iyi alış en iyi " +
                        "satışın üstünde, anlık görüntü güvenilmez."
                );
            }

            const levels = orderBook.dropped_levels || 0;

            if (levels) {
                dus(
                    Math.min((levels * limits.corruptPenalty) / 2, 10),
                    "bozuk_kademe",
                    "Emir defterinde " +
                        levels +
                        " bozuk kademe atıldı."
                );
            }
        }

        if (quotes) {
            const spread = quotes.spread_percent || 0;

            if (spread >= limits.quoteSpread) {
                dus(
                    Math.min((spread / limits.quoteSpread) * 6, 15),
                    "borsa_ayrisma",
                    "Borsalar arası fiyat farkı %" + spread.toFixed(2) + "."
                );
            }
        }

        if (clock) {
            const skew = Math.abs(clock.skew_ms || 0) / 1000;

            if (skew >= limits.clockSkewSeconds) {
                dus(
                    Math.min((skew / limits.clockSkewSeconds) * 5, 12),
                    "saat",
                    "Cihaz saati borsadan " +
                        skew.toFixed(0) +
                        " saniye sapıyor."
                );
            }
        }

        score = Math.max(0, Math.min(100, score));

        let level;

        if (score >= 85) level = "yüksek";
        else if (score >= 65) level = "orta";
        else if (score >= 40) level = "düşük";
        else level = "çok düşük";

        return {
            score: Math.round(score),
            level: level,
            reasons: reasons,
        };
    }

    /** Tahmin güveni veri güvenini aşamaz. */
    function confidenceCeiling(score) {
        return Math.round(Math.max(0, Math.min(100, score)));
    }

    /**
     * Olasılık tavanı. Veri güveni tamsa değişmez (95); düştükçe
     * yazı turaya (50) doğru iner. Olasılık asla yükseltilmez.
     */
    function probabilityCeiling(score) {
        const trust = Math.max(0, Math.min(100, score)) / 100;

        return 50 + 45 * trust;
    }

    function round(value, digits) {
        return root.SBFormat.roundTo(value, digits);
    }

    /* Delikli serinin kesintisiz son parçasını ayırır.

       Delik şimdiye kadar yalnızca ölçülüyordu; göstergeler
       seriyi hâlâ kesintisiz sanıp deliğin iki yakasını yan yana
       okuyordu. Kalan parça göstergeleri besleyecek kadar uzunsa
       analiz onunla yapılır — kısa ama dürüst bir seri, uzun ama
       uydurma bir seriden iyidir. Değilse tam seri korunur,
       kararı veri güveni verir. Ham seri değişmez. */
    function contiguousTail(candles, stepMs, minimum) {
        const whole = {
            candles: candles,
            report: {
                dropped: 0,
                kept: candles ? candles.length : 0,
                applied: false,
            },
        };

        if (!candles || stepMs <= 0 || candles.length < 2) return whole;

        const limit = stepMs * 1.5;
        let start = 0;

        for (let index = candles.length - 1; index > 0; index -= 1) {
            const distance =
                candles[index].open_time - candles[index - 1].open_time;

            if (distance > limit) {
                start = index;
                break;
            }
        }

        if (start === 0) return whole;

        const tail = candles.slice(start);

        if (tail.length < minimum) return whole;

        return {
            candles: tail,
            report: {
                dropped: start,
                kept: tail.length,
                applied: true,
            },
        };
    }

    root.SBQuality = {
        MAD_TO_SIGMA: MAD_TO_SIGMA,
        median: median,
        medianAbsoluteDeviation: medianAbsoluteDeviation,
        outlierCeiling: outlierCeiling,
        localCeilings: localCeilings,
        trueRangeOutliers: trueRangeOutliers,
        winsorizedTrueRanges: winsorizedTrueRanges,
        robustAtr: robustAtr,
        repairCandles: repairCandles,
        contiguousTail: contiguousTail,
        dataConfidence: dataConfidence,
        confidenceCeiling: confidenceCeiling,
        probabilityCeiling: probabilityCeiling,
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
