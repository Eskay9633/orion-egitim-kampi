/* Sinyal özeti. Eski kağıt hesap yalnız arşiv geçişinde hesaplanır. */
(function (root) {
    "use strict";

    const VERSION = 1;
    const KEY = "signalbot.scorecard";

    function worstCalibration(buckets) {
        let worst = null;

        Object.keys(buckets || {})
            .sort()
            .forEach((key) => {
                const bucket = buckets[key];

                if (bucket.verdict !== "iddialı") return;

                const gap = bucket.predicted - bucket.realized;

                if (worst === null || gap > worst.gap) {
                    worst = {
                        bucket: key,
                        predicted: bucket.predicted,
                        realized: bucket.realized,
                        gap: gap,
                        groups: bucket.groups || 0,
                    };
                }
            });

        return worst;
    }

    function overdue(entries, now) {
        return (entries || []).filter(
            (entry) =>
                entry.status === root.SBJournal.OPEN &&
                (entry.deadline || 0) > 0 &&
                entry.deadline < now
        ).length;
    }

    function scorecard(entries, now) {
        const list = (entries || []).slice();
        const summary = root.SBJournal.stats(list);
        const signals = summary.signals;
        const exp = summary.expectancy;

        return {
            v: VERSION,
            at: now,
            records: list.length,
            predictions: {
                closed: signals.closed,
                hits: signals.hits,
                hit_rate: signals.hit_rate,
                hit_low: signals.hit_low,
                hit_high: signals.hit_high,
                open: signals.open,
                pending: signals.pending,
            },
            expectancy: {
                count: exp.count,
                average: exp.average,
                low: exp.low,
                high: exp.high,
                sign_clear: exp.sign_clear,
            },
            calibration: worstCalibration(summary.buckets),
            overdue: overdue(list, now),
        };
    }

    /* Cihaza yazar. Depo yoksa ya da doluysa sessizce geçer: özet
       bir kolaylıktır, defterin kendisi değildir. */
    function persist(entries, now) {
        try {
            const card = scorecard(entries, now);
            root.localStorage.setItem(KEY, JSON.stringify(card));
            return card;
        } catch (error) {
            return null;
        }
    }

    root.SBScorecard = {
        KEY: KEY,
        scorecard: scorecard,
        persist: persist,
        worstCalibration: worstCalibration,
        overdue: overdue,
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
