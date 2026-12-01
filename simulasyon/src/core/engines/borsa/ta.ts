/**
 * Borsa teknik okuma (P28, 2026-12-01) — EK BOT'un TANIMLARININ birebir karşılığı.
 *
 * Kaynak: sahibin signal-bot deposu (analysis/patterns.py, analysis/indicators.py, signals/engine.py,
 * market/binance.py; e83b36b). Kasabanın borsa dersleri Orion'a EK BOT ile AYNI dili öğretsin diye eşikler ve
 * kurallar aynen alındı: formasyon ölçüleri, mumun kendi gürültüsüyle ölçeklenen eğilim eşiği, kapanışla ölçülen
 * yapı kırılımı, fitille delinip kapanışla geri alınan seviye (likidite süpürmesi, ATR'nin 0,15 katı), RSI (Wilder),
 * EMA, hacim oranı, emir defteri dengesizliği ve çapraz defter. EK BOT'ta değişirse burada da değişmeli
 * (test/p28 aynı örneklerle bağlar).
 */

export interface Candle { readonly t: number; readonly o: number; readonly h: number; readonly l: number; readonly c: number; readonly v: number }

export const DOJI_BODY = 0.1;
export const WICK_RATIO = 2.0;
export const SMALL_WICK = 0.5;
export const STRONG_BODY = 0.5;
export const TREND_NOISE_FACTOR = 1.5;
export const TREND_MIN_PERCENT = 0.15;
export const TREND_SAMPLE = 30;
export const STRUCTURE_STRENGTH = 3;
export const STRUCTURE_LOOKBACK = 90;
export const LIQUIDITY_LOOKBACK = 60;
export const LIQUIDITY_RECENT = 3;
export const LIQUIDITY_DEPTH_MIN = 0.15;
export const LIQUIDITY_DEPTH_FULL = 0.8;
/** EK BOT signals/engine.py: defter dengesizliği bu eşiği aşınca bir tarafı "destekliyor" sayılır */
export const BOOK_IMBALANCE = 0.12;
/** EK BOT rules.py (RULE_MAX_RSI / RULE_MIN_RSI) ve engine.py (sağlıklı bölge, uyarı eşikleri) */
export const RSI_HEALTHY: readonly [number, number] = [48, 68];
export const RSI_WARN_HIGH = 75;
export const RSI_WARN_LOW = 30;
export const RULE_MAX_RSI = 78;
export const RULE_MIN_RSI = 22;
/** EK BOT engine.py: hacim oranı eşikleri */
export const VOLUME_STRONG = 1.5;
export const VOLUME_OK = 1.0;
export const VOLUME_WEAK = 0.6;

export interface Shape { span: number; body: number; upper: number; lower: number; bullish: boolean; bodyRatio: number; o: number; c: number; h: number; l: number }

export function shape(k: Candle): Shape {
  const span = k.h - k.l;
  const body = Math.abs(k.c - k.o);
  return { span, body, upper: k.h - Math.max(k.o, k.c), lower: Math.min(k.o, k.c) - k.l, bullish: k.c >= k.o,
    bodyRatio: span > 0 ? body / span : 0, o: k.o, c: k.c, h: k.h, l: k.l };
}

export function median(v: readonly number[]): number {
  if (!v.length) return 0;
  const s = [...v].sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m]! : (s[m - 1]! + s[m]!) / 2;
}

/** Eğilim sayılması için gereken en küçük hareket (%): mumun kendi medyan hareketinin 1,5 katı, en az %0,15 */
export function trendThreshold(cs: readonly Candle[], index: number): number {
  const start = Math.max(1, index - TREND_SAMPLE);
  const moves: number[] = [];
  for (let i = start; i < index; i++) if (cs[i - 1]!.c > 0) moves.push(Math.abs(cs[i]!.c - cs[i - 1]!.c) / cs[i - 1]!.c * 100);
  if (!moves.length) return TREND_MIN_PERCENT;
  return Math.max(TREND_MIN_PERCENT, median(moves) * TREND_NOISE_FACTOR);
}

export type Trend = 'up' | 'down' | 'flat';

export function priorTrend(cs: readonly Candle[], index: number, window = 5): Trend {
  const sample = cs.slice(Math.max(0, index - window), index);
  if (sample.length < 2) return 'flat';
  const first = sample[0]!.c;
  const last = sample[sample.length - 1]!.c;
  if (first <= 0) return 'flat';
  const change = (last - first) / first * 100;
  const th = trendThreshold(cs, index);
  return change >= th ? 'up' : change <= -th ? 'down' : 'flat';
}

export interface Pattern { readonly code: string; readonly name: string; readonly direction: 'up' | 'down' | 'neutral'; readonly strength: number; readonly note: string }

/** Belirli bir mumda biten formasyonlar (EK BOT detect_at ile aynı sıra ve koşullar) */
export function detectAt(cs: readonly Candle[], index: number): Pattern[] {
  const out: Pattern[] = [];
  const cur = shape(cs[index]!);
  if (cur.span <= 0) return out;
  const trend = priorTrend(cs, index);
  const prev = index >= 1 ? shape(cs[index - 1]!) : null;
  const old = index >= 2 ? shape(cs[index - 2]!) : null;
  if (cur.bodyRatio <= DOJI_BODY) out.push({ code: 'doji', name: 'Doji', direction: 'neutral', strength: 0.3, note: 'Alıcı ve satıcı dengede; kararsızlık.' });
  if (cur.body > 0 && cur.lower >= cur.body * WICK_RATIO && cur.upper <= cur.body * SMALL_WICK)
    out.push({ code: 'hammer', name: 'Çekiç', direction: 'up', strength: trend === 'down' ? 0.8 : 0.4, note: 'Uzun alt fitil: satıcılar aşağıda karşılık buldu.' });
  if (cur.body > 0 && cur.upper >= cur.body * WICK_RATIO && cur.lower <= cur.body * SMALL_WICK)
    out.push({ code: 'shooting_star', name: 'Kayan yıldız', direction: 'down', strength: trend === 'up' ? 0.8 : 0.4, note: 'Uzun üst fitil: yukarıda satış karşıladı.' });
  if (prev) {
    if (cur.bullish && !prev.bullish && cur.c >= prev.o && cur.o <= prev.c && cur.body > prev.body)
      out.push({ code: 'bullish_engulfing', name: 'Yutan boğa', direction: 'up', strength: trend === 'down' ? 0.8 : 0.55, note: 'Alıcı mum önceki satıcı mumu tamamen yuttu.' });
    if (!cur.bullish && prev.bullish && cur.c <= prev.o && cur.o >= prev.c && cur.body > prev.body)
      out.push({ code: 'bearish_engulfing', name: 'Yutan ayı', direction: 'down', strength: trend === 'up' ? 0.8 : 0.55, note: 'Satıcı mum önceki alıcı mumu tamamen yuttu.' });
    if (cur.h <= prev.h && cur.l >= prev.l)
      out.push({ code: 'inside_bar', name: 'İç mum', direction: 'neutral', strength: 0.3, note: 'Sıkışma; yön kırılımla belli olur.' });
  }
  if (prev && old) {
    const middleSmall = prev.body <= old.body * 0.4 && prev.body <= cur.body * 0.6;
    const oldMid = (old.o + old.c) / 2;
    if (!old.bullish && middleSmall && cur.bullish && cur.c >= oldMid)
      out.push({ code: 'morning_star', name: 'Sabah yıldızı', direction: 'up', strength: 0.85, note: 'Düşüş, kararsızlık, dönüş: dip formasyonu.' });
    if (old.bullish && middleSmall && !cur.bullish && cur.c <= oldMid)
      out.push({ code: 'evening_star', name: 'Akşam yıldızı', direction: 'down', strength: 0.85, note: 'Yükseliş, kararsızlık, dönüş: tepe formasyonu.' });
    const strong = old.bodyRatio >= STRONG_BODY && prev.bodyRatio >= STRONG_BODY && cur.bodyRatio >= STRONG_BODY;
    if (strong && old.bullish && prev.bullish && cur.bullish && prev.c > old.c && cur.c > prev.c)
      out.push({ code: 'three_soldiers', name: 'Üç beyaz asker', direction: 'up', strength: 0.8, note: 'Üst üste üç güçlü alıcı mum.' });
    if (strong && !old.bullish && !prev.bullish && !cur.bullish && prev.c < old.c && cur.c < prev.c)
      out.push({ code: 'three_crows', name: 'Üç siyah karga', direction: 'down', strength: 0.8, note: 'Üst üste üç güçlü satıcı mum.' });
  }
  return out;
}

export function emaSeries(values: readonly number[], period: number): number[] {
  if (!values.length) return [];
  const m = 2 / (period + 1);
  const out = [values[0]!];
  for (const v of values.slice(1)) out.push((v - out[out.length - 1]!) * m + out[out.length - 1]!);
  return out;
}

export function rsiSeries(values: readonly number[], period = 14): number[] {
  if (values.length <= period) return values.map(() => 50);
  const gains: number[] = [];
  const losses: number[] = [];
  for (let i = 1; i < values.length; i++) { const ch = values[i]! - values[i - 1]!; gains.push(Math.max(ch, 0)); losses.push(Math.abs(Math.min(ch, 0))); }
  let g = gains.slice(0, period).reduce((a, b) => a + b, 0) / period;
  let l = losses.slice(0, period).reduce((a, b) => a + b, 0) / period;
  const to = (gg: number, ll: number) => (ll === 0 ? 100 : 100 - 100 / (1 + gg / ll));
  const out: number[] = new Array(period + 1).fill(50);
  out.push(to(g, l));
  for (let i = period; i < gains.length; i++) {
    g = (g * (period - 1) + gains[i]!) / period;
    l = (l * (period - 1) + losses[i]!) / period;
    out.push(to(g, l));
  }
  return out.slice(0, values.length);
}

function sma(values: readonly number[], period: number): number {
  if (!values.length) return 0;
  const s = values.slice(-period);
  return s.reduce((a, b) => a + b, 0) / s.length;
}

export function atr(cs: readonly Candle[], period = 14): number {
  if (cs.length < 2) return 0;
  const tr: number[] = [];
  for (let i = 1; i < cs.length; i++) {
    const c = cs[i]!; const p = cs[i - 1]!;
    tr.push(Math.max(c.h - c.l, Math.abs(c.h - p.c), Math.abs(c.l - p.c)));
  }
  return sma(tr, period);
}

/** EK BOT volume_ratio: son mumun hacmi / önceki 20 mumun ortalaması */
export function volumeRatio(cs: readonly Candle[], period = 20): number {
  const v = cs.map(k => k.v);
  if (v.length < 2) return 1;
  const prev = sma(v.slice(0, -1), period);
  return prev === 0 ? 1 : v[v.length - 1]! / prev;
}

export interface Swing { readonly price: number; readonly index: number }

/** Fraktal tepe/dip: iki yanındaki `strength` mumun hepsinden yüksek (alçak) ya da eşit */
export function swingPoints(cs: readonly Candle[], strength = STRUCTURE_STRENGTH): { highs: Swing[]; lows: Swing[] } {
  const highs: Swing[] = [];
  const lows: Swing[] = [];
  for (let i = strength; i < cs.length - strength; i++) {
    const w = cs.slice(i - strength, i + strength + 1);
    if (cs[i]!.h >= Math.max(...w.map(k => k.h))) highs.push({ price: cs[i]!.h, index: i });
    if (cs[i]!.l <= Math.min(...w.map(k => k.l))) lows.push({ price: cs[i]!.l, index: i });
  }
  return { highs, lows };
}

export interface Structure { direction: number; kind: '' | 'kirilim' | 'surus' | 'belirsiz' | 'yapi'; text: string; high: number; low: number; prevHigh: number; prevLow: number; close: number }

/** Yapı: son iki tepe/dip (HH/HL ya da LH/LL) ve kapanışla kırılım. Fitille aşmak kırılım değildir. */
export function marketStructure(cs: readonly Candle[], strength = STRUCTURE_STRENGTH, lookback = STRUCTURE_LOOKBACK): Structure {
  const empty: Structure = { direction: 0, kind: '', text: '', high: 0, low: 0, prevHigh: 0, prevLow: 0, close: 0 };
  if (cs.length < lookback) return empty;
  const w = cs.slice(-lookback);
  const { highs, lows } = swingPoints(w, strength);
  if (highs.length < 2 || lows.length < 2) return empty;
  const lh = highs[highs.length - 1]!.price; const ph = highs[highs.length - 2]!.price;
  const ll = lows[lows.length - 1]!.price; const pl = lows[lows.length - 2]!.price;
  const shp = lh > ph && ll > pl ? 1 : lh < ph && ll < pl ? -1 : 0;
  const close = w[w.length - 1]!.c;
  const broke = close > lh ? 1 : close < ll ? -1 : 0;
  const base = { high: lh, low: ll, prevHigh: ph, prevLow: pl, close };
  if (broke && shp && broke !== shp) return { ...base, direction: broke, kind: 'kirilim',
    text: broke > 0 ? 'Düşen yapı kırıldı: fiyat son tepeyi kapanışla aştı.' : 'Yükselen yapı kırıldı: fiyat son dibi kapanışla kaybetti.' };
  if (broke && broke === shp) return { ...base, direction: shp, kind: 'surus',
    text: shp > 0 ? 'Yükselen yapı sürüyor: yeni tepe kapanışla aşıldı.' : 'Düşen yapı sürüyor: yeni dip kapanışla kırıldı.' };
  if (broke) return { ...base, direction: broke, kind: 'belirsiz',
    text: broke > 0 ? 'Yapı belirsiz ama fiyat son tepeyi aştı.' : 'Yapı belirsiz ama fiyat son dibi kaybetti.' };
  if (shp) return { ...base, direction: shp, kind: 'yapi',
    text: shp > 0 ? 'Yapı yükselen: tepeler ve dipler yukarı taşınıyor.' : 'Yapı düşen: tepeler ve dipler aşağı taşınıyor.' };
  return { ...base, direction: 0, kind: 'belirsiz', text: 'Yapı belirsiz: tepe ve dipler bir yön kurmuyor.' };
}

export interface Sweep { direction: number; kind: '' | 'boga' | 'ayi'; text: string; level: number; depth: number; age: number }

/** Fitille delinip kapanışla geri alınan seviye (EK BOT liquidity_sweep) */
export function liquiditySweep(cs: readonly Candle[], strength = STRUCTURE_STRENGTH, lookback = LIQUIDITY_LOOKBACK, recent = LIQUIDITY_RECENT): Sweep {
  const empty: Sweep = { direction: 0, kind: '', text: '', level: 0, depth: 0, age: 0 };
  if (cs.length < lookback) return empty;
  const w = cs.slice(-lookback);
  const sw = swingPoints(w, strength);
  const span = atr(w);
  if (span <= 0) return empty;
  for (let age = 0; age < Math.min(recent, w.length); age++) {
    const i = w.length - 1 - age;
    const k = w[i]!;
    const lb = sw.lows.filter(p => p.index < i); const hb = sw.highs.filter(p => p.index < i);
    const dl = lb.length ? lb[lb.length - 1]!.price : 0; const ul = hb.length ? hb[hb.length - 1]!.price : 0;
    const down = lb.length > 0 && k.l < dl && k.c > dl;
    const up = hb.length > 0 && k.h > ul && k.c < ul;
    if (down && up) continue;
    let depth: number; let level: number; let dir: number;
    if (down) { depth = (dl - k.l) / span; level = dl; dir = 1; }
    else if (up) { depth = (k.h - ul) / span; level = ul; dir = -1; }
    else continue;
    if (depth < LIQUIDITY_DEPTH_MIN) continue;
    return { direction: dir, kind: dir > 0 ? 'boga' : 'ayi', level, depth: Math.round(depth * 1000) / 1000, age,
      text: dir > 0 ? 'Son dip fitille delindi ama kapanış geri aldı: aşağıdaki emirler toplandı.'
        : 'Son tepe fitille delindi ama kapanış geri düştü: yukarıdaki emirler toplandı.' };
  }
  return empty;
}

/** EK BOT determine_trend: fiyat ve EMA20/50/200 sırası */
export function emaTrend(price: number, e20: number, e50: number, e200: number): [string, string] {
  if (price > e20 && e20 > e50 && e50 > e200) return ['YÜKSELİŞ', 'GÜÇLÜ'];
  if (price > e20 && e20 > e50) return ['YÜKSELİŞ', 'ORTA'];
  if (price < e20 && e20 < e50 && e50 < e200) return ['DÜŞÜŞ', 'GÜÇLÜ'];
  if (price < e20 && e20 < e50) return ['DÜŞÜŞ', 'ORTA'];
  return ['YATAY', 'KARIŞIK'];
}

export interface Level { readonly price: number; readonly qty: number }
export interface BookSummary { bidValue: number; askValue: number; imbalance: number; bestBid: number; bestAsk: number; crossed: boolean; spread: number; spreadPercent: number }

/** EK BOT summarize_order_book: değer = fiyat × miktar; çapraz defter sıfır makas değil, ölçülemeyen makastır */
export function summarizeBook(bids: readonly Level[], asks: readonly Level[]): BookSummary {
  const bidValue = bids.reduce((s, x) => s + x.price * x.qty, 0);
  const askValue = asks.reduce((s, x) => s + x.price * x.qty, 0);
  const total = bidValue + askValue;
  const bestBid = bids[0]?.price ?? 0; const bestAsk = asks[0]?.price ?? 0;
  const crossed = !!(bestBid && bestAsk && bestBid >= bestAsk);
  const spread = Math.abs(bestAsk - bestBid);
  const mid = bestAsk && bestBid ? (bestAsk + bestBid) / 2 : 0;
  return { bidValue, askValue, imbalance: total === 0 ? 0 : (bidValue - askValue) / total, bestBid, bestAsk, crossed, spread,
    spreadPercent: mid ? spread / mid * 100 : 0 };
}
