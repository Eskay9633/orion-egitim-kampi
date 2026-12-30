/* Kağıt üzerinde al-sat: botun sinyallerine otomatik girilseydi?

   Hiçbir emir borsaya gitmez; cüzdana ve API anahtarına
   dokunulmaz. Defterdeki kayıtlardan saf bir hesapla sanal bir
   hesap yürütülür: giriş bölgesinin ortasından alınır, kaydı
   kapatan fiyattan satılır; komisyon, kayma, sınırlı nakit, coin
   başına tek işlem ve açık işlem sınırı uygulanır. Spot
   piyasada açığa satış yoktur: yalnızca yükseliş yönlü, kural
   onaylı kayıt işlem olur.

   signals/paper.py ile aynı hesap; tests/test_paper.py
   karşılaştırır. */
(function (root) {
    "use strict";

    const BUY_ACTION = "ALIM İZLENEBİLİR";

    const SKIP_SHORT = "acik_satis_yok";
    const SKIP_NOT_ENTERED = "bolgeye_girmedi";
    const SKIP_UNVERIFIED = "dogrulanamadi";
    const SKIP_SAME_COIN = "ayni_coin_acik";
    const SKIP_MAX_OPEN = "acik_islem_siniri";
    const SKIP_NO_CASH = "nakit_yetmedi";

    function settings() {
        const p = (root.SBConfig && root.SBConfig.paper) || {};

        return {
            start_balance: p.startBalance,
            position_fraction: p.positionFraction,
            fee_rate: p.feeRate,
            slippage: p.slippage,
            max_open: p.maxOpen,
            min_order: p.minOrder,
            horizon: p.horizon,
        };
    }

    function entryPrice(entry) {
        const low = entry.entry_low || 0;
        const high = entry.entry_high || 0;

        return high > low ? (low + high) / 2 : entry.price || 0;
    }

    function byTimeThenSymbol(aTime, aSymbol, bTime, bSymbol) {
        if (aTime !== bTime) return aTime - bTime;
        if (aSymbol < bSymbol) return -1;
        if (aSymbol > bSymbol) return 1;
        return 0;
    }

    function ledger(entries, options) {
        const J = root.SBJournal;
        const o = Object.assign({}, settings(), options || {});
        const fee = o.fee_rate;
        const slip = o.slippage;
        const all = entries || [];

        const chosen = all
            .filter(
                (e) => e.horizon === o.horizon && e.rule_action === BUY_ACTION
            )
            .sort((a, b) =>
                byTimeThenSymbol(
                    a.created_at || 0,
                    a.symbol || "",
                    b.created_at || 0,
                    b.symbol || ""
                )
            );

        const skipped = {};
        skipped[SKIP_SHORT] = all.filter(
            (e) =>
                e.horizon === o.horizon &&
                J.isSignal(e) &&
                e.rule_action !== BUY_ACTION
        ).length;
        skipped[SKIP_NOT_ENTERED] = 0;
        skipped[SKIP_UNVERIFIED] = 0;
        skipped[SKIP_SAME_COIN] = 0;
        skipped[SKIP_MAX_OPEN] = 0;
        skipped[SKIP_NO_CASH] = 0;

        let cash = Number(o.start_balance);
        let holding = [];
        const trades = [];
        let feesPaid = 0;
        let peak = cash;
        let drawdown = 0;

        function equity() {
            return holding.reduce((sum, p) => sum + p.cost, cash);
        }

        function closeUntil(moment) {
            const due = holding
                .filter((p) => p.closes_at && p.closes_at <= moment)
                .sort((a, b) =>
                    byTimeThenSymbol(a.closes_at, a.symbol, b.closes_at, b.symbol)
                );

            due.forEach((p) => {
                holding = holding.filter((q) => q !== p);

                const e = p.entry;
                const sell = e.outcome_price * (1 - slip);
                const gross = p.qty * sell;
                const sellFee = gross * fee;
                const proceeds = gross - sellFee;

                feesPaid += sellFee;
                cash += proceeds;

                const pnl = proceeds - p.cost;

                trades.push({
                    symbol: e.symbol || "",
                    created_at: e.created_at || 0,
                    resolved_at: e.resolved_at || 0,
                    entry_price: p.price,
                    exit_price: e.outcome_price,
                    reason: e.outcome_reason || "",
                    cost: p.cost,
                    proceeds: proceeds,
                    pnl: pnl,
                    pnl_percent: (pnl / p.cost) * 100,
                });

                const value = equity();
                peak = Math.max(peak, value);
                drawdown = Math.max(
                    drawdown,
                    peak > 0 ? ((peak - value) / peak) * 100 : 0
                );
            });
        }

        chosen.forEach((e) => {
            const moment = e.created_at || 0;
            closeUntil(moment);

            if (e.direction !== "up") {
                skipped[SKIP_SHORT] += 1;
                return;
            }

            if (!J.wasEnterable(e)) {
                skipped[SKIP_NOT_ENTERED] += 1;
                return;
            }

            const isOpen = e.status === J.OPEN;

            if (
                !isOpen &&
                (J.verificationOf(e) !== J.VERIFIED ||
                    (e.outcome_price || 0) <= 0)
            ) {
                skipped[SKIP_UNVERIFIED] += 1;
                return;
            }

            if (holding.some((p) => p.symbol === e.symbol)) {
                skipped[SKIP_SAME_COIN] += 1;
                return;
            }

            if (holding.length >= o.max_open) {
                skipped[SKIP_MAX_OPEN] += 1;
                return;
            }

            const price = entryPrice(e);
            const alloc = Math.min(cash, equity() * o.position_fraction);

            if (price <= 0 || alloc < o.min_order) {
                skipped[SKIP_NO_CASH] += 1;
                return;
            }

            const buyFee = alloc * fee;
            const qty = (alloc - buyFee) / (price * (1 + slip));

            feesPaid += buyFee;
            cash -= alloc;

            holding.push({
                symbol: e.symbol || "",
                entry: e,
                price: price,
                qty: qty,
                cost: alloc,
                closes_at: isOpen ? 0 : e.resolved_at || moment,
            });
        });

        closeUntil(Infinity);

        const wins = trades.filter((t) => t.pnl > 0).length;
        const realized = trades.reduce((sum, t) => sum + t.pnl, 0);
        const interval = J.wilsonInterval(wins, trades.length);

        return {
            start_balance: o.start_balance,
            cash: cash,
            equity: equity(),
            realized_pnl: realized,
            return_percent:
                ((equity() - o.start_balance) / o.start_balance) * 100,
            fees_paid: feesPaid,
            max_drawdown_percent: drawdown,
            trades: trades,
            open: holding.map((p) => ({
                symbol: p.symbol,
                created_at: p.entry.created_at || 0,
                deadline: p.entry.deadline || 0,
                entry_price: p.price,
                cost: p.cost,
            })),
            closed_count: trades.length,
            wins: wins,
            losses: trades.length - wins,
            win_rate: trades.length ? (wins / trades.length) * 100 : null,
            win_low: interval[0],
            win_high: interval[1],
            expectancy: J.expectancy(
                trades.map((t) => ({ return_percent: t.pnl_percent }))
            ),
            skipped: skipped,
            settings: o,
        };
    }

    const COMPARE_HORIZONS = ["short", "medium", "long"];

    // Üç vadenin gölge hesabı yan yana (Python: compare_horizons).
    // Aynı defter, aynı para, aynı komisyon ve kayma; ayardaki vade değişmez.
    function compareHorizons(entries, options) {
        const rows = {};

        COMPARE_HORIZONS.forEach((horizon) => {
            const book = ledger(
                entries,
                Object.assign({}, options || {}, { horizon: horizon })
            );
            rows[horizon] = {
                closed_count: book.closed_count,
                open_count: book.open.length,
                wins: book.wins,
                win_rate: book.win_rate,
                win_low: book.win_low,
                win_high: book.win_high,
                return_percent: book.return_percent,
                realized_pnl: book.realized_pnl,
                fees_paid: book.fees_paid,
                max_drawdown_percent: book.max_drawdown_percent,
                expectancy: book.expectancy,
            };
        });

        const base = Object.assign({}, settings(), options || {});

        return {
            horizons: rows,
            order: COMPARE_HORIZONS.slice(),
            current: base.horizon,
            fee_rate: base.fee_rate,
            slippage: base.slippage,
            start_balance: base.start_balance,
        };
    }

    root.SBPaper = {
        ledger: ledger,
        compareHorizons: compareHorizons,
        entryPrice: entryPrice,
        settings: settings,
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
