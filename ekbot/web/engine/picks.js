/* Bot tavsiyesi ve piyasa para akışı — signals/picks.py portu.

   Favoriler dışından iki aday çıkarır:
     momentum — hacmi güçlü, hareketi henüz uzamamış
     riskli   — oynaklığı yüksek, kazancı da kaybı da büyük

   Ayrıca paranın yükselenlere mi düşenlere mi aktığını ölçer. */

(function (root) {
    "use strict";

    const fixed = root.SBFormat.fixed;

    /* Mevcut tavsiye ancak bu oranda daha iyi bir adayla
       değişir. Sıfır olsaydı sıralama her turda sıfırdan yapılır
       ve tavsiye titrerdi. */
    const PICK_SWITCH_MARGIN = 0.08;

    const MOMENTUM_MIN_VOLUME = 20000000;
    const MOMENTUM_MIN_CHANGE = 1.0;
    const MOMENTUM_MAX_CHANGE = 15.0;
    const MOMENTUM_MAX_POSITION = 0.92;

    const RISKY_MIN_VOLUME = 3000000;
    const RISKY_MAX_VOLUME = 120000000;
    const RISKY_MIN_CHANGE = 3.0;
    const RISKY_MAX_CHANGE = 40.0;
    const RISKY_MIN_RANGE = 6.0;

    function clamp(value, low, high) {
        return Math.max(low, Math.min(high, value));
    }

    function volumeScore(quoteVolume) {
        if (quoteVolume <= 0) return 0;

        return clamp(Math.log10(quoteVolume) / 9, 0, 1);
    }

    function dailyRangePercent(ticker) {
        const low = Number(ticker.low || 0);
        const high = Number(ticker.high || 0);

        if (low <= 0) return 0;

        return ((high - low) / low) * 100;
    }

    function moneyFlow(tickers) {
        let inflow = 0;
        let outflow = 0;
        let btcVolume = 0;

        tickers.forEach((ticker) => {
            const volume = Number(ticker.quote_volume || 0);
            const change = Number(ticker.change_percent || 0);

            if (ticker.symbol === "BTCUSDT") btcVolume = volume;

            if (change > 0) {
                inflow += volume;
            } else if (change < 0) {
                outflow += volume;
            }
        });

        const total = inflow + outflow;
        const net = total ? ((inflow - outflow) / total) * 100 : 0;

        let label;
        let tone;

        if (net >= 20) {
            label = "PARA GİRİŞİ";
            tone = "positive";
        } else if (net <= -20) {
            label = "PARA ÇIKIŞI";
            tone = "danger";
        } else {
            label = "PARA DENGEDE";
            tone = "neutral";
        }

        const brief = (items) =>
            items.slice(0, 3).map((item) => ({
                symbol: item.symbol,
                base_asset: item.base_asset || "",
                quote_volume: Number(item.quote_volume || 0),
                change_percent: Number(item.change_percent || 0),
            }));

        const rising = tickers
            .filter((item) => Number(item.change_percent || 0) > 0)
            .sort(
                (a, b) =>
                    Number(b.quote_volume || 0) -
                    Number(a.quote_volume || 0)
            );

        const falling = tickers
            .filter((item) => Number(item.change_percent || 0) < 0)
            .sort(
                (a, b) =>
                    Number(b.quote_volume || 0) -
                    Number(a.quote_volume || 0)
            );

        return {
            inflow: inflow,
            outflow: outflow,
            net_percent: net,
            btc_share_percent: total ? (btcVolume / total) * 100 : 0,
            label: label,
            tone: tone,
            leaders: brief(rising),
            bleeders: brief(falling),
        };
    }

    function momentumScore(ticker) {
        const change = Number(ticker.change_percent || 0);
        const position = Number(
            ticker.range_position === undefined
                ? 0.5
                : ticker.range_position
        );

        const changePart = clamp(change / MOMENTUM_MAX_CHANGE, 0, 1);
        const roomPart = clamp(1 - Math.abs(position - 0.7) / 0.7, 0, 1);

        const trades = Number(ticker.trade_count || 0);
        const activity = clamp(Math.log10(trades + 10) / 6, 0, 1);

        return (
            changePart * 0.4 +
            roomPart * 0.25 +
            volumeScore(Number(ticker.quote_volume || 0)) * 0.25 +
            activity * 0.1
        );
    }

    function riskScore(ticker) {
        const change = Number(ticker.change_percent || 0);
        const span = dailyRangePercent(ticker);

        const spanPart = clamp(span / 25, 0, 1);
        const changePart = clamp(change / RISKY_MAX_CHANGE, 0, 1);

        const volume = Number(ticker.quote_volume || 0);
        const volumePart = clamp(volume / RISKY_MAX_VOLUME, 0, 1);

        return spanPart * 0.45 + changePart * 0.35 + volumePart * 0.2;
    }

    function best(candidates, score) {
        let winner = null;
        let bestScore = -Infinity;

        candidates.forEach((candidate) => {
            const value = score(candidate);

            if (value > bestScore) {
                bestScore = value;
                winner = candidate;
            }
        });

        return winner;
    }

    /**
     * Aday listesinden seçer ama gereksiz yere fikir değiştirmez.
     *
     * Sıralama her turda sıfırdan yapılınca tavsiye titriyordu:
     * ölçüldü, en iyi iki skor arasındaki fark binde yedi
     * olabiliyor ve fiyatın normal oynaması sıralamayı
     * değiştirmeye yetiyor. Kullanıcı altı saniyede bir başka
     * coin görüyor, hiçbirine güvenemiyor.
     *
     * Mevcut aday hâlâ geçerliyse, yerine geçecek olan onu
     * belirgin bir farkla geçmeli. Aday listeden düşerse
     * beklemeden değişir.
     */
    function steadyChoice(candidates, score, previous) {
        if (!candidates.length) return null;

        const winner = best(candidates, score);

        if (!previous) return winner;

        const holder = candidates.find(
            (candidate) => candidate.symbol === previous
        );

        // Eski aday artık eşikleri karşılamıyor.
        if (!holder) return winner;

        if (score(winner) > score(holder) * (1 + PICK_SWITCH_MARGIN)) {
            return winner;
        }

        return holder;
    }

    function pickMomentum(tickers, exclude, previous) {
        const candidates = tickers.filter(
            (ticker) =>
                exclude.indexOf(ticker.symbol) === -1 &&
                Number(ticker.quote_volume || 0) >= MOMENTUM_MIN_VOLUME &&
                Number(ticker.change_percent || 0) >= MOMENTUM_MIN_CHANGE &&
                Number(ticker.change_percent || 0) <= MOMENTUM_MAX_CHANGE &&
                Number(
                    ticker.range_position === undefined
                        ? 0.5
                        : ticker.range_position
                ) <= MOMENTUM_MAX_POSITION
        );

        const winner = steadyChoice(
            candidates,
            momentumScore,
            previous
        );

        if (!winner) return null;

        const change = Number(winner.change_percent || 0);

        const position = Number(
            winner.range_position === undefined
                ? 0.5
                : winner.range_position
        );

        return {
            kind: "momentum",
            title: "Yükselen aday",
            symbol: winner.symbol,
            base_asset: winner.base_asset || "",
            price: Number(winner.price || 0),
            change_percent: change,
            quote_volume: Number(winner.quote_volume || 0),
            score: momentumScore(winner),
            tone: "positive",
            reasons: [
                "24 saatte %" +
                    fixed(change, 2) +
                    " yükseldi, hareket henüz uzamadı.",
                "Günlük aralığın %" +
                    fixed(position * 100, 0) +
                    " seviyesinde: tepeye yapışmamış.",
                "Hacim " +
                    fixed(Number(winner.quote_volume || 0) / 1000000, 0) +
                    "M $ — giriş çıkış rahat.",
            ],
            warning:
                "Bu bir öneri değil, dikkat çeken bir adaydır; " +
                "kendi analizinizi yapın.",
        };
    }

    function pickRisky(tickers, exclude, previous) {
        const candidates = tickers.filter(
            (ticker) =>
                exclude.indexOf(ticker.symbol) === -1 &&
                Number(ticker.quote_volume || 0) >= RISKY_MIN_VOLUME &&
                Number(ticker.quote_volume || 0) <= RISKY_MAX_VOLUME &&
                Number(ticker.change_percent || 0) >= RISKY_MIN_CHANGE &&
                Number(ticker.change_percent || 0) <= RISKY_MAX_CHANGE &&
                dailyRangePercent(ticker) >= RISKY_MIN_RANGE
        );

        const winner = steadyChoice(candidates, riskScore, previous);

        if (!winner) return null;

        const change = Number(winner.change_percent || 0);
        const span = dailyRangePercent(winner);

        return {
            kind: "risky",
            title: "Riskli aday",
            symbol: winner.symbol,
            base_asset: winner.base_asset || "",
            price: Number(winner.price || 0),
            change_percent: change,
            quote_volume: Number(winner.quote_volume || 0),
            score: riskScore(winner),
            tone: "warning",
            reasons: [
                "Gün içi salınım %" +
                    fixed(span, 1) +
                    " — hareket alanı geniş.",
                "24 saatte %" + fixed(change, 2) + " değişim.",
                "Hacim " +
                    fixed(Number(winner.quote_volume || 0) / 1000000, 0) +
                    "M $ — küçük hacim sert hareket demektir.",
            ],
            warning:
                "Yüksek risk: aynı hızla geri verebilir. " +
                "Küçük pozisyon ve net senaryo sınırı şart.",
        };
    }

    /* `previous` bir önceki turun sonucudur; verilirse tavsiye
       gereksiz yere değişmez (bkz. steadyChoice). */
    function buildPicks(tickers, exclude, previous) {
        const blocked = (exclude || []).map((symbol) =>
            String(symbol).toUpperCase()
        );

        const held = previous || {};

        const momentum = pickMomentum(
            tickers,
            blocked,
            (held.momentum || {}).symbol || ""
        );

        const secondPass = momentum
            ? blocked.concat([momentum.symbol])
            : blocked;

        const risky = pickRisky(
            tickers,
            secondPass,
            (held.risky || {}).symbol || ""
        );

        return {
            momentum: momentum,
            risky: risky,
            excluded: blocked.slice().sort(),
        };
    }

    root.SBPicks = {
        moneyFlow: moneyFlow,
        buildPicks: buildPicks,
        momentumScore: momentumScore,
        riskScore: riskScore,
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
