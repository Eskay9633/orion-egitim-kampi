/* Vadeli piyasa bağlamı — signals/futures.py portu.

   Vadeli işlem yapılmaz; yalnızca herkese açık veri okunur ve
   spot tahmini için bağlam üretilir. Kaldıraçlı tarafın
   konumlanması spot hareketten önce sinyal verdiği için
   "veriyi doğru okuma" tarafında en değerli kaynaklardan biridir. */

(function (root) {
    "use strict";

    const fixed = root.SBFormat.fixed;
    const roundTo = root.SBFormat.roundTo;

    const FUNDING_PERIODS_PER_YEAR = 3 * 365;

    const HIGH_FUNDING = 0.0005;
    const LOW_FUNDING = -0.0005;

    const CROWDED_LONG_RATIO = 2.5;
    const CROWDED_SHORT_RATIO = 0.7;

    const OPEN_INTEREST_MOVE = 1.5;

    const FUTURES_BASE = "https://fapi.binance.com";

    const cache = {};
    const CACHE_MS = 60000;

    function clamp(value, low, high) {
        return Math.max(low, Math.min(high, value));
    }

    function unavailable(reason) {
        return {
            available: false,
            reason: reason || "Bu parite için vadeli veri yok.",
            bias: 0,
            notes: [],
        };
    }

    function buildContext(options) {
        const premium = options.premium;
        const history = options.openInterestHistory || [];
        const longShort = options.longShort;
        const change24h = options.change24h || 0;

        if (!premium) return unavailable();

        const fundingRate = Number(premium.lastFundingRate || 0);
        const markPrice = Number(premium.markPrice || 0);
        const indexPrice = Number(premium.indexPrice || markPrice);

        if (!isFinite(fundingRate) || !isFinite(markPrice)) {
            return unavailable("Vadeli veri okunamadı.");
        }

        const notes = [];
        let bias = 0;

        const fundingPercent = fundingRate * 100;
        const fundingAnnual =
            fundingRate * FUNDING_PERIODS_PER_YEAR * 100;

        if (fundingRate >= HIGH_FUNDING) {
            bias -= 0.35;
            notes.push(
                "Fonlama %" +
                    fixed(fundingPercent, 3) +
                    " — long tarafı kalabalık ve pahalı."
            );
        } else if (fundingRate <= LOW_FUNDING) {
            bias += 0.35;
            notes.push(
                "Fonlama %" +
                    fixed(fundingPercent, 3) +
                    " — short tarafı kalabalık, sıkışma yakıtı var."
            );
        } else {
            notes.push(
                "Fonlama %" + fixed(fundingPercent, 3) + " — dengeli."
            );
        }

        const premiumPercent = indexPrice
            ? ((markPrice - indexPrice) / indexPrice) * 100
            : 0;

        if (premiumPercent >= 0.15) {
            bias -= 0.1;
            notes.push(
                "Vadeli fiyat spota %" +
                    fixed(premiumPercent, 2) +
                    " primli."
            );
        } else if (premiumPercent <= -0.15) {
            bias += 0.1;
            notes.push(
                "Vadeli fiyat spota %" +
                    fixed(Math.abs(premiumPercent), 2) +
                    " iskontolu."
            );
        }

        let openInterest = 0;
        let oiChange = 0;

        if (history.length >= 2) {
            const first = Number(history[0].sumOpenInterest || 0);
            const last = Number(
                history[history.length - 1].sumOpenInterest || 0
            );

            openInterest = isFinite(last) ? last : 0;

            if (first > 0) {
                oiChange = ((last - first) / first) * 100;
            }
        }

        if (Math.abs(oiChange) >= OPEN_INTEREST_MOVE) {
            const risingPrice = change24h >= 0;
            const risingOi = oiChange > 0;

            if (risingOi && risingPrice) {
                bias += 0.3;
                notes.push(
                    "Açık pozisyon %" +
                        fixed(oiChange, 1) +
                        " arttı, fiyat da yükseliyor: yeni para giriyor."
                );
            } else if (risingOi && !risingPrice) {
                bias -= 0.3;
                notes.push(
                    "Açık pozisyon %" +
                        fixed(oiChange, 1) +
                        " arttı, fiyat düşüyor: yeni satış pozisyonları" +
                        " açılıyor."
                );
            } else if (!risingOi && risingPrice) {
                bias -= 0.15;
                notes.push(
                    "Açık pozisyon %" +
                        fixed(Math.abs(oiChange), 1) +
                        " azaldı, yükseliş kapanışlarla besleniyor."
                );
            } else {
                bias += 0.15;
                notes.push(
                    "Açık pozisyon %" +
                        fixed(Math.abs(oiChange), 1) +
                        " azaldı, düşüşte tasfiye bitiyor olabilir."
                );
            }
        }

        let ratio = 0;

        if (longShort) {
            ratio = Number(longShort.longShortRatio || 0);

            if (!isFinite(ratio)) ratio = 0;
        }

        if (ratio >= CROWDED_LONG_RATIO) {
            bias -= 0.2;
            notes.push(
                "Hesapların long/short oranı " +
                    fixed(ratio, 2) +
                    " — tek yön kalabalık."
            );
        } else if (ratio > 0 && ratio <= CROWDED_SHORT_RATIO) {
            bias += 0.2;
            notes.push(
                "Hesapların long/short oranı " +
                    fixed(ratio, 2) +
                    " — short tarafı yoğun."
            );
        }

        bias = clamp(bias, -1, 1);

        let label;
        let tone;

        if (bias >= 0.25) {
            label = "VADELİ TARAF YUKARI";
            tone = "positive";
        } else if (bias <= -0.25) {
            label = "VADELİ TARAF AŞAĞI";
            tone = "danger";
        } else {
            label = "VADELİ TARAF DENGELİ";
            tone = "neutral";
        }

        return {
            available: true,
            funding_rate: fundingRate,
            funding_percent: fundingPercent,
            funding_annual_percent: fundingAnnual,
            mark_price: markPrice,
            index_price: indexPrice,
            premium_percent: premiumPercent,
            open_interest: openInterest,
            open_interest_change_percent: oiChange,
            long_short_ratio: ratio,
            bias: bias,
            label: label,
            tone: tone,
            notes: notes,
        };
    }

    // ------------------------------------------------------------
    // Veri çekimi
    // ------------------------------------------------------------

    async function fetchJson(path, params) {
        const binance = root.SBBinance;

        const query = Object.keys(params || {})
            .map(
                (key) =>
                    encodeURIComponent(key) +
                    "=" +
                    encodeURIComponent(params[key])
            )
            .join("&");

        const url = FUTURES_BASE + path + (query ? "?" + query : "");

        const text = await binance.relayText(url, 9000);

        return JSON.parse(text);
    }

    /** Bir parite için vadeli bağlam. Yoksa sessizce boş döner. */
    /* Ham veri çekimi ile yorumu ayrı tutulur.

       Python tarafında da böyledir (`get_futures_inputs` +
       `build_context`): ağ isteği 24 saatlik değişimi beklemez,
       bu yüzden ana dalgayla birlikte yola çıkabilir. Ayrım
       olmadan vadeli veri her analizde fazladan bir gidiş-dönüş
       ekliyordu. */
    async function getInputs(symbol) {
        symbol = symbol.toUpperCase();

        const [premium, history, longShort] = await Promise.all([
            fetchJson("/fapi/v1/premiumIndex", { symbol: symbol }),
            fetchJson("/futures/data/openInterestHist", {
                symbol: symbol,
                period: "5m",
                limit: 12,
            }).catch(() => []),
            fetchJson("/futures/data/globalLongShortAccountRatio", {
                symbol: symbol,
                period: "5m",
                limit: 1,
            }).catch(() => []),
        ]);

        return {
            premium: premium,
            openInterestHistory: Array.isArray(history) ? history : [],
            longShort:
                Array.isArray(longShort) && longShort.length
                    ? longShort[longShort.length - 1]
                    : null,
        };
    }

    function cachedContext(symbol) {
        const cached = cache[symbol.toUpperCase()];

        if (cached && Date.now() - cached.at < CACHE_MS) {
            return cached.data;
        }

        return null;
    }

    function contextFrom(symbol, inputs, change24h) {
        let context;

        if (!inputs || (inputs.premium && inputs.premium.code)) {
            context = unavailable();
        } else {
            context = buildContext({
                premium: inputs.premium,
                openInterestHistory: inputs.openInterestHistory,
                longShort: inputs.longShort,
                change24h: change24h,
            });
        }

        cache[symbol.toUpperCase()] = { at: Date.now(), data: context };

        return context;
    }

    async function getContext(symbol, change24h) {
        symbol = symbol.toUpperCase();

        const cached = cache[symbol];

        if (cached && Date.now() - cached.at < CACHE_MS) {
            return cached.data;
        }

        let context;

        try {
            const [premium, history, longShort] = await Promise.all([
                fetchJson("/fapi/v1/premiumIndex", { symbol: symbol }),
                fetchJson("/futures/data/openInterestHist", {
                    symbol: symbol,
                    period: "5m",
                    limit: 12,
                }).catch(() => []),
                fetchJson("/futures/data/globalLongShortAccountRatio", {
                    symbol: symbol,
                    period: "5m",
                    limit: 1,
                }).catch(() => []),
            ]);

            if (premium && premium.code) {
                context = unavailable();
            } else {
                context = buildContext({
                    premium: premium,
                    openInterestHistory: Array.isArray(history)
                        ? history
                        : [],
                    longShort:
                        Array.isArray(longShort) && longShort.length
                            ? longShort[longShort.length - 1]
                            : null,
                    change24h: change24h,
                });
            }
        } catch (error) {
            context = unavailable("Vadeli veri alınamadı.");
        }

        cache[symbol] = { at: Date.now(), data: context };

        return context;
    }

    root.SBFutures = {
        buildContext: buildContext,
        getContext: getContext,
        getInputs: getInputs,
        cachedContext: cachedContext,
        contextFrom: contextFrom,
        unavailable: unavailable,
        FUTURES_BASE: FUTURES_BASE,
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
