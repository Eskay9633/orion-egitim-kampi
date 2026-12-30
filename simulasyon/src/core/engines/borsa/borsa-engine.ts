/**
 * Kasaba Borsası (P28, 2026-12-01) — EK BOT için mum, emir defteri ve emir türleri dersi.
 *
 * Borsa Mah.'de üç kurgu coin işlem görür (gerçek coin DEĞİL: gerçek fiyat iddiası olmasın). Her gün 24 saatlik mum
 * üretilir (oynaklık kümelenir, eğilim rejimleri değişir, ara sıra uzun fitil). Hafta içi öğleden sonra:
 * - kasabalılar emir verir (piyasa/limit, GTC/IOC/FOK, post-only); emir o anki defterle eşleşir: doldu, kısmen doldu,
 *   iptal, reddedildi, defterde açık; fiyat alan (taker) / fiyat yapan (maker), ortalama fiyat, ücret — hepsi kodla kesin;
 * - Borsa Eğitmeni ders verir: formasyon, yapı, likidite süpürmesi, RSI, EMA, hacim, emir defteri, emir sonucu.
 *   Cevabı ta.ts (EK BOT tanımları) hesaplar; öğrenciler kişiliklerine göre doğru ya da tipik yanlışla cevaplar.
 * Hiçbir cevap yatırım tavsiyesi değildir; dersler yalnız okumayı öğretir. Belirlenimci: rng çağırandan.
 */
import { AgentId, LocationId, makeLocationId } from '../../domain/types.js';
import { PhaseClock } from '../../domain/phase-clock.js';
import { EduAgent } from '../education/education-engine.js';
import {
  Candle, Level, detectAt, priorTrend, trendThreshold, marketStructure, liquiditySweep, swingPoints, atr, rsiSeries, emaSeries,
  emaTrend, summarizeBook, LIQUIDITY_DEPTH_MIN, LIQUIDITY_LOOKBACK, BOOK_IMBALANCE, RULE_MAX_RSI, RULE_MIN_RSI, RSI_WARN_HIGH,
  RSI_WARN_LOW, RSI_HEALTHY, VOLUME_STRONG, VOLUME_OK, VOLUME_WEAK,
} from './ta.js';

export const BORSA_LOCATION: LocationId = makeLocationId('borsa_sf');
export const BORSA_TEACHER_JOB = 'Borsa Eğitmeni';
export const BORSA_JOBS = ['Yatırımcı', 'Kripto Analisti', 'Piyasa Yapıcı'];
const HISTORY_MAX = 320;
const LOG_MAX = 8000;
export const TAKER_FEE = 0.001;
export const MAKER_FEE = 0.0008;

export interface Coin { readonly sym: string; readonly name: string; readonly p0: number; readonly dec: number; readonly vol: number; readonly baseVol: number }
/** Kurgu coinler (gerçek değil). dec: fiyat basamağı (adım = 10^-dec), vol: saatlik tipik oynaklık */
export const COINS: readonly Coin[] = Object.freeze([
  { sym: 'SFK/USDT', name: 'Şafak Coin', p0: 2.4, dec: 4, vol: 0.006, baseVol: 40000 },
  { sym: 'LMN/USDT', name: 'Liman Token', p0: 0.0835, dec: 6, vol: 0.009, baseVol: 900000 },
  { sym: 'KLE/USDT', name: 'Kale', p0: 148, dec: 2, vol: 0.004, baseVol: 600 },
]);

export type Side = 'al' | 'sat';
export type OrderKind = 'piyasa' | 'limit';
export type Tif = 'GTC' | 'IOC' | 'FOK';
export type OrderStatus = 'doldu' | 'kismen-doldu-kalani-iptal' | 'kismen-doldu-kalani-acik' | 'acik' | 'iptal' | 'reddedildi';
export interface OrderRequest { readonly side: Side; readonly kind: OrderKind; readonly tif: Tif | null; readonly postOnly: boolean; readonly qty: number; readonly price: number | null }
export interface OrderResult { readonly status: OrderStatus; readonly filled: number; readonly avg: number | null; readonly fee: number; readonly role: 'taker' | 'maker' | null; readonly resting: number; readonly reason: string }

export type Topic = 'formasyon' | 'yapi' | 'supurme' | 'rsi' | 'ema' | 'hacim' | 'defter' | 'emir';
export const TOPICS: readonly Topic[] = ['formasyon', 'yapi', 'supurme', 'rsi', 'ema', 'hacim', 'defter', 'emir'];

export interface Question { readonly topic: Topic; readonly coin: string; readonly data: Record<string, unknown>; readonly answer: string; readonly explain: string; readonly wrong: readonly string[] }

export type BorsaRecord =
  | { readonly type: 'order'; readonly day: number; readonly agent: AgentId; readonly coin: string; readonly order: OrderRequest;
      readonly bids: readonly Level[]; readonly asks: readonly Level[]; readonly result: OrderResult }
  | { readonly type: 'lesson'; readonly day: number; readonly teacher: AgentId; readonly questions: readonly (Question & {
      readonly answers: readonly { readonly student: AgentId; readonly given: string; readonly correct: boolean }[] })[] };

export interface BorsaEvent { readonly kind: 'borsa-lesson' | 'borsa-order'; readonly summary: string; readonly agentIds: readonly AgentId[]; readonly locationId: LocationId }

interface CoinState { price: number; sigma: number; drift: number; regimeLeft: number; hist: Candle[] }
export interface SerializedBorsaState { readonly coins: readonly CoinState[]; readonly log: readonly BorsaRecord[] }

const round = (x: number, dec: number) => Math.round(x * 10 ** dec) / 10 ** dec;
const gauss = (rng: () => number) => Math.sqrt(-2 * Math.log(Math.max(rng(), 1e-12))) * Math.cos(2 * Math.PI * rng());

/** Emri defterle eşleştirir. Defter: alışlar yüksekten, satışlar düşükten sıralı. Saf fonksiyon (test edilir). */
export function matchOrder(o: OrderRequest, bids: readonly Level[], asks: readonly Level[], dec: number): OrderResult {
  const book = o.side === 'al' ? asks : bids;
  const crosses = (l: Level) => o.kind === 'piyasa' || (o.side === 'al' ? l.price <= o.price! : l.price >= o.price!);
  const reach = book.filter(crosses);
  const available = reach.reduce((s, l) => s + l.qty, 0);
  if (o.kind === 'limit' && o.postOnly && reach.length > 0)
    return { status: 'reddedildi', filled: 0, avg: null, fee: 0, role: null, resting: 0,
      reason: 'Post-only emir yalnız deftere yazılmak ister; bu fiyat karşı taraftaki emirle hemen eşleşip fiyat alan (taker) olacaktı, borsa reddetti.' };
  if (o.kind === 'limit' && o.tif === 'FOK' && available < o.qty)
    return { status: 'iptal', filled: 0, avg: null, fee: 0, role: null, resting: 0,
      reason: `FOK "ya hepsi ya hiç" demek: limit fiyatına kadar defterde ${available} adet vardı, ${o.qty} istendi; hiç dolmadan iptal edildi.` };
  let filled = 0; let cost = 0;
  for (const l of reach) {
    if (filled >= o.qty) break;
    const q = Math.min(l.qty, o.qty - filled);
    filled += q; cost += q * l.price;
  }
  const rest = o.qty - filled;
  const avg = filled ? round(cost / filled, dec + 2) : null;
  const fee = round(cost * TAKER_FEE, 6);
  const role = filled ? 'taker' as const : null;
  if (rest === 0) return { status: 'doldu', filled, avg, fee, role, resting: 0,
    reason: o.kind === 'piyasa' ? 'Piyasa emri defterdeki en iyi fiyatlardan sırayla doldu; karşı taraftaki emri aldığı için fiyat alan (taker).'
      : 'Limit fiyatına kadar defterde yeterli miktar vardı; hemen doldu, karşı taraftaki emri aldığı için fiyat alan (taker).' };
  if (o.kind === 'piyasa' || o.tif === 'IOC')
    return { status: filled ? 'kismen-doldu-kalani-iptal' : 'iptal', filled, avg, fee, role, resting: 0,
      reason: filled ? `${o.kind === 'piyasa' ? 'Piyasa emri' : 'IOC "hemen ya da iptal"'}: defterde ${filled} adet vardı, o kadarı doldu, kalan ${rest} adet iptal edildi.`
        : 'IOC "hemen ya da iptal": limit fiyatında karşı emir yoktu, hiç dolmadan iptal edildi.' };
  return { status: filled ? 'kismen-doldu-kalani-acik' : 'acik', filled, avg, fee, role, resting: rest,
    reason: filled ? `GTC "iptal edilene kadar geçerli": ${filled} adet hemen doldu (taker), kalan ${rest} adet defterde bekliyor; dolarsa fiyat yapan (maker) olur.`
      : `GTC "iptal edilene kadar geçerli": limit fiyatında karşı emir yok; ${rest} adet defterde bekliyor, dolarsa fiyat yapan (maker) olur.` };
}

export class BorsaEngine {
  private coins: CoinState[] = COINS.map(c => ({ price: c.p0, sigma: c.vol, drift: 0, regimeLeft: 0, hist: [] }));
  private log: BorsaRecord[] = [];
  private lastDay = -1;

  private push(r: BorsaRecord): void {
    this.log.push(r);
    if (this.log.length > LOG_MAX) this.log.splice(0, this.log.length - LOG_MAX);
  }

  /** Bir günün 24 saatlik mumu (kripto 7/24 işler) */
  private genDay(day: number, rng: () => number): void {
    COINS.forEach((c, ci) => {
      const s = this.coins[ci]!;
      if (s.regimeLeft <= 0) {
        const r = rng();
        s.drift = r < 0.35 ? c.vol * 0.12 : r < 0.7 ? -c.vol * 0.12 : 0;
        s.regimeLeft = 3 + Math.floor(rng() * 6);
      }
      s.regimeLeft--;
      for (let h = 0; h < 24; h++) {
        s.sigma = Math.sqrt(0.85 * s.sigma ** 2 + 0.15 * c.vol ** 2 * (0.4 + 1.2 * rng()));
        // σ²/2 düzeltmesi: oynaklık tek başına fiyatı uzun koşuda eritmesin (log-normal sürüklenme)
        const ret = s.drift + s.sigma ** 2 / 2 + s.sigma * gauss(rng);
        const o = round(s.price, c.dec);
        let cl = round(o * (1 + ret), c.dec);
        if (cl <= 0) cl = o;
        let hi = Math.max(o, cl) * (1 + Math.abs(gauss(rng)) * s.sigma * 0.6);
        let lo = Math.min(o, cl) * (1 - Math.abs(gauss(rng)) * s.sigma * 0.6);
        const w = rng();
        if (w < 0.05) lo = Math.min(o, cl) * (1 - s.sigma * (2 + 3 * rng()));       // uzun alt fitil
        else if (w < 0.1) hi = Math.max(o, cl) * (1 + s.sigma * (2 + 3 * rng())); // uzun üst fitil
        hi = Math.max(round(hi, c.dec), o, cl);
        lo = Math.min(round(lo, c.dec), o, cl);
        if (lo <= 0) lo = Math.min(o, cl);
        const v = Math.round(c.baseVol * (0.6 + rng() * 0.8) * (1 + 3 * Math.abs(ret) / c.vol));
        s.hist.push({ t: day * 24 + h, o, h: hi, l: lo, c: cl, v });
        s.price = cl;
      }
      if (s.hist.length > HISTORY_MAX) s.hist.splice(0, s.hist.length - HISTORY_MAX);
    });
  }

  /** O anki defter: 3 kademe; ara sıra duvar, nadiren çapraz (bozuk) görüntü */
  static makeBook(c: Coin, mid: number, rng: () => number): { bids: Level[]; asks: Level[] } {
    const tick = 10 ** -c.dec;
    const step = Math.max(tick, round(mid * 0.0006, c.dec));
    const bestBid = round(mid - step * (0.5 + Math.floor(rng() * 2)), c.dec);
    let bestAsk = round(bestBid + step * (1 + Math.floor(rng() * 3)), c.dec);
    const crossed = rng() < 0.06;
    if (crossed) bestAsk = round(bestBid - step, c.dec);
    const qty = () => Math.max(1, Math.round((800 + rng() * 6000) / mid));
    const bids = [0, 1, 2].map(i => ({ price: round(bestBid - i * step, c.dec), qty: qty() }));
    const asks = [0, 1, 2].map(i => ({ price: round(bestAsk + i * step, c.dec), qty: qty() }));
    const wall = rng();
    if (wall < 0.15) bids[1 + Math.floor(rng() * 2)]!.qty *= 6;
    else if (wall < 0.3) asks[1 + Math.floor(rng() * 2)]!.qty *= 6;
    return { bids, asks };
  }

  step(params: { clock: PhaseClock; agents: readonly EduAgent[]; rng: () => number }): BorsaEvent[] {
    const { clock, agents, rng } = params;
    if (clock.day !== this.lastDay && clock.phase === 'Morning') { this.genDay(clock.day, rng); this.lastDay = clock.day; }
    if (clock.phase !== 'Afternoon' || clock.day % 7 >= 5 || this.coins[0]!.hist.length < 24 * 9) return [];
    const events: BorsaEvent[] = [];
    const alive = agents.filter(a => a.state.isAlive && (a.age === undefined || a.age >= 16));
    const traders = alive.filter(a => BORSA_JOBS.includes(a.profile.occupation));
    const name = (id: AgentId) => alive.find(a => a.profile.agentId === id)?.profile.name ?? 'biri';

    // 1. Emirler
    for (let k = 0; k < 3 && traders.length; k++) {
      const who = traders[Math.floor(rng() * traders.length)]!;
      const ci = Math.floor(rng() * COINS.length);
      const c = COINS[ci]!; const mid = this.coins[ci]!.price;
      const { bids, asks } = BorsaEngine.makeBook(c, mid, rng);
      const order = this.randomOrder(c, bids, asks, rng);
      const result = matchOrder(order, bids, asks, c.dec);
      this.push({ type: 'order', day: clock.day, agent: who.profile.agentId, coin: c.sym, order, bids, asks, result });
      if (result.status === 'reddedildi' || result.status.startsWith('kismen'))
        events.push({ kind: 'borsa-order', locationId: BORSA_LOCATION, agentIds: [who.profile.agentId],
          summary: `${name(who.profile.agentId)} ${c.sym} ${order.side === 'al' ? 'alım' : 'satış'} emri: ${result.status.replace(/-/g, ' ')}` });
    }

    // 2. Ders
    const teacher = alive.find(a => a.profile.occupation === BORSA_TEACHER_JOB);
    if (!teacher) return events;
    const pool = alive.filter(a => a.profile.occupation === 'Yatırımcı' || a.profile.occupation === 'Kripto Analisti');
    const students = [...pool].sort(() => rng() - 0.5).slice(0, 4);
    const qs: (Question & { answers: { student: AgentId; given: string; correct: boolean }[] })[] = [];
    for (let tries = 0; qs.length < 3 && tries < 12; tries++) {
      const topic = TOPICS[Math.floor(rng() * TOPICS.length)]!;
      if (qs.some(q => q.topic === topic)) continue;
      const q = this.question(topic, rng);
      if (!q) continue;
      const answers = students.map(st => {
        const t = st.profile.personalityTraits;
        const ok = rng() < 0.35 + 0.45 * (t.conscientiousness as number) + 0.15 * (t.openness as number);
        return { student: st.profile.agentId, given: ok ? q.answer : q.wrong[Math.floor(rng() * q.wrong.length)]!, correct: ok };
      });
      qs.push({ ...q, answers });
    }
    if (qs.length) {
      this.push({ type: 'lesson', day: clock.day, teacher: teacher.profile.agentId, questions: qs });
      events.push({ kind: 'borsa-lesson', locationId: BORSA_LOCATION, agentIds: [teacher.profile.agentId, ...students.map(s => s.profile.agentId)],
        summary: `${name(teacher.profile.agentId)} borsada ders verdi: ${qs.map(q => q.topic).join(', ')} (yatırım tavsiyesi değildir)` });
    }
    return events;
  }

  private randomOrder(c: Coin, bids: readonly Level[], asks: readonly Level[], rng: () => number): OrderRequest {
    const side: Side = rng() < 0.5 ? 'al' : 'sat';
    const own = side === 'al' ? bids : asks; const other = side === 'al' ? asks : bids;
    const depth = other.reduce((s, l) => s + l.qty, 0);
    const qty = Math.max(1, Math.round(depth * (0.15 + rng() * 1.1)));
    if (rng() < 0.25) return { side, kind: 'piyasa', tif: null, postOnly: false, qty, price: null };
    // limit fiyatı: kendi tarafında (defterde bekler) ya da karşı tarafın 1-2. kademesinde (hemen eşleşir)
    const r = rng();
    const price = r < 0.4 ? own[0]!.price : r < 0.7 ? other[0]!.price : other[Math.min(2, other.length - 1)]!.price;
    const t = rng();
    const tif: Tif = t < 0.45 ? 'GTC' : t < 0.75 ? 'IOC' : 'FOK';
    return { side, kind: 'limit', tif, postOnly: tif === 'GTC' && rng() < 0.35, qty, price: round(price, c.dec) };
  }

  /** Bir ders sorusu: veri + kodun hesapladığı cevap + tipik yanlışlar. Örnek yoksa null. */
  question(topic: Topic, rng: () => number): Question | null {
    const ci = Math.floor(rng() * COINS.length);
    const c = COINS[ci]!; const hist = this.coins[ci]!.hist;
    const f = (x: number) => round(x, c.dec);
    const kc = (k: Candle) => ({ o: k.o, h: k.h, l: k.l, c: k.c });
    const pickEnd = (min: number) => (hist.length - 1 < min ? -1 : min + Math.floor(rng() * (hist.length - min)));
    switch (topic) {
      case 'formasyon': {
        for (let t = 0; t < 40; t++) {
          const i = pickEnd(40); if (i < 0) return null;
          const cs = hist.slice(0, i + 1);
          const pats = detectAt(cs, i);
          if (!pats.length && rng() < 0.85) continue;
          const trend = priorTrend(cs, i);
          const names = pats.map(p => p.name);
          return { topic, coin: c.sym, data: { candles: cs.slice(-3).map(kc), trend, threshold: round(trendThreshold(cs, i), 2),
            patterns: pats.map(p => ({ name: p.name, direction: p.direction, strength: p.strength, note: p.note })) },
            answer: names.length ? names.join(' + ') : 'formasyon yok',
            explain: pats.length ? pats.map(p => `${p.name}: ${p.note}`).join(' ') : 'Bu üç mum hiçbir formasyonun ölçüsünü tutmuyor.',
            wrong: names.length ? ['formasyon yok', names.includes('Çekiç') ? 'Kayan yıldız' : 'Çekiç', names.includes('Doji') ? 'Yutan boğa' : 'Doji'] : ['Doji', 'Çekiç'] };
        }
        return null;
      }
      case 'yapi': {
        for (let t = 0; t < 20; t++) {
          const i = pickEnd(100); if (i < 0) return null;
          const ms = marketStructure(hist.slice(0, i + 1));
          if (!ms.kind) continue;
          const wrong = ms.kind === 'kirilim' ? ['surus', 'yapi'] : ms.kind === 'surus' ? ['kirilim', 'belirsiz'] : ['kirilim', 'surus'];
          return { topic, coin: c.sym, data: { prevHigh: ms.prevHigh, high: ms.high, prevLow: ms.prevLow, low: ms.low, close: ms.close, direction: ms.direction },
            answer: ms.kind, explain: ms.text, wrong };
        }
        return null;
      }
      case 'supurme': {
        for (let t = 0; t < 60; t++) {
          const i = pickEnd(LIQUIDITY_LOOKBACK + 5); if (i < 0) return null;
          const cs = hist.slice(0, i + 1);
          const w = cs.slice(-LIQUIDITY_LOOKBACK);
          const sw = swingPoints(w);
          const k = w[w.length - 1]!;
          const lows = sw.lows.filter(p => p.index < w.length - 1);
          const highs = sw.highs.filter(p => p.index < w.length - 1);
          const span = atr(w);
          const dl = lows[lows.length - 1]?.price; const ul = highs[highs.length - 1]?.price;
          const down = dl !== undefined && k.l < dl; const up = ul !== undefined && k.h > ul;
          if (down === up || span <= 0) continue; // ya hiç delinmedi ya iki taraf birden (yön söylemez)
          const level = down ? dl! : ul!;
          const depth = round((down ? level - k.l : k.h - level) / span, 3);
          const back = down ? k.c > level : k.c < level;
          const sweep = liquiditySweep(cs);
          let answer: string;
          if (!back) answer = 'kirilim';
          else if (sweep.age === 0 && sweep.direction === (down ? 1 : -1) && sweep.level === level) answer = 'supurme';
          else if (depth < LIQUIDITY_DEPTH_MIN) answer = 'surtunme';
          else continue;
          const side = down ? 'dip' : 'tepe';
          const explain = answer === 'kirilim' ? `Mum son ${side} seviyesinin ${down ? 'altında' : 'üstünde'} kapandı: bu fitil değil kapanışla kırılımdır.`
            : answer === 'supurme' ? `${sweep.text} Delme derinliği ATR'nin ${depth} katı; en az ${LIQUIDITY_DEPTH_MIN} gerekir.`
            : `Fitil seviyeyi deldi ama yalnız ATR'nin ${depth} katı; ${LIQUIDITY_DEPTH_MIN} altı sürtünmedir, süpürme sayılmaz.`;
          return { topic, coin: c.sym, data: { side, level, candle: kc(k), atr: f(span), depth }, answer, explain,
            wrong: answer === 'kirilim' ? ['supurme'] : answer === 'supurme' ? ['kirilim', 'surtunme'] : ['supurme', 'kirilim'] };
        }
        return null;
      }
      case 'rsi': {
        const i = pickEnd(60); if (i < 0) return null;
        const v = round(rsiSeries(hist.slice(0, i + 1).map(k => k.c))[i]!, 1);
        const answer = v >= RULE_MAX_RSI ? 'asiri-alim-engel' : v >= RSI_WARN_HIGH ? 'asiri-alim' : v <= RULE_MIN_RSI ? 'asiri-satim-engel'
          : v <= RSI_WARN_LOW ? 'asiri-satim' : v >= RSI_HEALTHY[0] && v <= RSI_HEALTHY[1] ? 'saglikli' : 'notr';
        const EX: Record<string, string> = {
          'asiri-alim-engel': `RSI ${v}: ${RULE_MAX_RSI} ve üstü aşırı alımdır; EK BOT bu bölgede alım sinyali üretmez.`,
          'asiri-alim': `RSI ${v}: ${RSI_WARN_HIGH} ve üstü aşırı alım uyarısıdır; yükseliş yorulmuş olabilir.`,
          'asiri-satim-engel': `RSI ${v}: ${RULE_MIN_RSI} ve altı aşırı satımdır; EK BOT bu bölgede satış yönünde sinyal üretmez.`,
          'asiri-satim': `RSI ${v}: ${RSI_WARN_LOW} ve altı aşırı satım uyarısıdır; düşüş yorulmuş olabilir.`,
          'saglikli': `RSI ${v}: ${RSI_HEALTHY[0]}–${RSI_HEALTHY[1]} arası sağlıklı momentum bölgesidir.`,
          'notr': `RSI ${v}: ne sağlıklı momentum bölgesinde (${RSI_HEALTHY[0]}–${RSI_HEALTHY[1]}) ne de aşırı bölgelerde; tek başına bir şey söylemez.`,
        };
        return { topic, coin: c.sym, data: { rsi: v }, answer, explain: EX[answer]!, wrong: ['saglikli', 'asiri-alim', 'asiri-satim', 'notr'].filter(x => x !== answer) };
      }
      case 'ema': {
        const i = pickEnd(220); if (i < 0) return null;
        const cl = hist.slice(0, i + 1).map(k => k.c);
        const price = f(cl[i]!); const e20 = f(emaSeries(cl, 20)[i]!); const e50 = f(emaSeries(cl, 50)[i]!); const e200 = f(emaSeries(cl, 200)[i]!);
        return emaQuestion(c.sym, price, e20, e50, e200);
      }
      case 'hacim': {
        const i = pickEnd(30); if (i < 0) return null;
        const cs = hist.slice(0, i + 1);
        const k = cs[i]!;
        const avg = Math.round(cs.slice(-21, -1).reduce((s, x) => s + x.v, 0) / 20);
        const ratio = round(k.v / avg, 2);
        const answer = ratio >= VOLUME_STRONG ? 'belirgin' : ratio >= VOLUME_OK ? 'destekliyor' : ratio < VOLUME_WEAK ? 'zayif' : 'orta';
        const move = k.c >= k.o ? 'yükseliş' : 'düşüş';
        const EX: Record<string, string> = {
          belirgin: `Hacim ortalamanın ${ratio} katı (${VOLUME_STRONG} ve üstü): ${move} belirgin hacimle geldi.`,
          destekliyor: `Hacim ortalamanın ${ratio} katı (${VOLUME_OK} ve üstü): hacim ${move} hareketini destekliyor.`,
          zayif: `Hacim ortalamanın ${ratio} katı (${VOLUME_WEAK} altı): hacim zayıf, ${move} hacimle onaylanmıyor.`,
          orta: `Hacim ortalamanın ${ratio} katı: ne zayıf ne destekleyici; hacim tek başına bir şey söylemiyor.`,
        };
        return { topic, coin: c.sym, data: { volume: k.v, avg20: avg, ratio, move }, answer, explain: EX[answer]!,
          wrong: ['belirgin', 'destekliyor', 'zayif', 'orta'].filter(x => x !== answer) };
      }
      case 'defter': {
        const { bids, asks } = BorsaEngine.makeBook(c, this.coins[ci]!.price, rng);
        const s = summarizeBook(bids, asks);
        const imb = round(s.imbalance, 3);
        const answer = s.crossed ? 'capraz' : imb >= BOOK_IMBALANCE ? 'alis' : imb <= -BOOK_IMBALANCE ? 'satis' : 'dengeli';
        const bv = Math.round(s.bidValue); const av = Math.round(s.askValue);
        const explain = s.crossed ? `En iyi alış (${s.bestBid}) en iyi satıştan (${s.bestAsk}) düşük değil: defter çapraz. Bu sıfır makas ya da kusursuz likidite değil, bozuk/bayat görüntüdür; okunmaz.`
          : `Alış değeri ${bv}, satış değeri ${av}; dengesizlik (alış−satış)/toplam = ${imb}. ` +
            (answer === 'alis' ? `${BOOK_IMBALANCE} ve üstü: defter alış tarafını destekliyor.` : answer === 'satis' ? `−${BOOK_IMBALANCE} ve altı: defter satış tarafını destekliyor.`
              : `±${BOOK_IMBALANCE} içinde: defter dengeli.`) + ' Defter tek başına delil değildir; gerçekleşen işlemle birlikte okunur.';
        return { topic, coin: c.sym, data: { bids, asks, imbalance: imb, spreadPercent: round(s.spreadPercent, 3), crossed: s.crossed, bidValue: bv, askValue: av },
          answer, explain, wrong: ['alis', 'satis', 'dengeli', 'capraz'].filter(x => x !== answer) };
      }
      case 'emir': {
        const { bids, asks } = BorsaEngine.makeBook(c, this.coins[ci]!.price, rng);
        if (bids[0]!.price >= asks[0]!.price) return null; // çapraz defterde emir dersi verilmez
        const order = this.randomOrder(c, bids, asks, rng);
        const r = matchOrder(order, bids, asks, c.dec);
        return { topic, coin: c.sym, data: { order, bids, asks, result: r }, answer: r.status, explain: r.reason,
          wrong: (['doldu', 'kismen-doldu-kalani-iptal', 'acik', 'iptal', 'reddedildi'] as const).filter(x => x !== r.status) };
      }
    }
  }

  getLog(): readonly BorsaRecord[] { return this.log; }
  getHistory(sym: string): readonly Candle[] { return this.coins[COINS.findIndex(c => c.sym === sym)]?.hist ?? []; }
  serialize(): SerializedBorsaState & { lastDay: number } {
    return { coins: JSON.parse(JSON.stringify(this.coins)), log: [...this.log], lastDay: this.lastDay };
  }
  rehydrate(s: SerializedBorsaState & { lastDay?: number }): void {
    this.coins = JSON.parse(JSON.stringify(s.coins));
    this.log = [...s.log];
    this.lastDay = s.lastDay ?? -1;
  }
}

export function emaQuestion(coin: string, price: number, e20: number, e50: number, e200: number): Question {
  const [trend, power] = emaTrend(price, e20, e50, e200);
  const answer = `${trend} ${power}`;
  const op = trend === 'YÜKSELİŞ' ? '>' : '<';
  const explain = power === 'GÜÇLÜ' ? `Fiyat ${op} EMA20 ${op} EMA50 ${op} EMA200 sırası ${trend === 'YÜKSELİŞ' ? 'tam yukarı' : 'tam aşağı (ters)'}: eğilim güçlü.`
    : power === 'ORTA' ? `Fiyat, EMA20 ve EMA50 aynı yönde sıralı ama EMA200 sırayı tamamlamıyor: eğilim orta.`
    : 'Ortalamalar bir yönde sıralanmıyor: yatay/karışık.';
  return { topic: 'ema', coin, data: { price, ema20: e20, ema50: e50, ema200: e200 }, answer, explain,
    wrong: ['YÜKSELİŞ GÜÇLÜ', 'DÜŞÜŞ GÜÇLÜ', 'YATAY KARIŞIK', 'YÜKSELİŞ ORTA'].filter(x => x !== answer) };
}
