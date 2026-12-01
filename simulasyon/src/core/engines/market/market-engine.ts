/**
 * Pazar ve matematik dersi (P24, 2026-11-30).
 *
 * Çarşı Mahallesi'nin pazarında her gün fiyatlar oynar; öğleden sonra kasabalılar alışveriş yapar (kaç kilo, kaç
 * tane, ne kadar ödedi, para üstü). Matematik öğretmeni haftada iki kez bu GERÇEK alışverişlerden problem sorar;
 * öğrenciler kişiliklerine göre doğru ya da yanlış çözer. Bütün sayılar tamsayı TL: her problemin cevabı kodla kesin.
 * Belirlenimci: rastgelelik çağıranın tohumlu rng'sinden.
 */
import { AgentId, LocationId, makeLocationId } from '../../domain/types.js';
import { PhaseClock } from '../../domain/phase-clock.js';
import { EduAgent, STUDENT_JOB, ADULT_FROM, SCHOOL_AGE } from '../education/education-engine.js';

export const MARKET_LOCATION: LocationId = makeLocationId('pazar_sf');
export const MATH_TEACHER_JOB = 'Matematik Öğretmeni';
const LOG_MAX = 6000;

export interface Good { readonly item: string; readonly unit: 'kg' | 'adet' | 'litre' | 'paket'; readonly base: number }

export const GOODS: readonly Good[] = Object.freeze([
  { item: 'elma', unit: 'kg', base: 30 }, { item: 'domates', unit: 'kg', base: 25 }, { item: 'patates', unit: 'kg', base: 18 },
  { item: 'peynir', unit: 'kg', base: 220 }, { item: 'ekmek', unit: 'adet', base: 10 }, { item: 'yumurta', unit: 'adet', base: 5 },
  { item: 'süt', unit: 'litre', base: 32 }, { item: 'zeytinyağı', unit: 'litre', base: 280 }, { item: 'çay', unit: 'paket', base: 95 },
  { item: 'pirinç', unit: 'kg', base: 55 }, { item: 'portakal', unit: 'kg', base: 28 }, { item: 'balık', unit: 'kg', base: 180 },
]);

export interface Purchase {
  readonly day: number;
  readonly buyer: AgentId;
  readonly lines: readonly { readonly item: string; readonly unit: string; readonly qty: number; readonly price: number }[];
  readonly total: number;
  readonly paid: number;
  readonly change: number;
}

export type MarketRecord =
  | ({ readonly type: 'purchase' } & Purchase)
  | { readonly type: 'prices'; readonly day: number; readonly prices: readonly { readonly item: string; readonly price: number }[] }
  | { readonly type: 'math'; readonly day: number; readonly teacher: AgentId; readonly kind: 'toplam' | 'para-ustu' | 'fark';
      readonly purchase: Purchase; readonly answer: number;
      readonly answers: readonly { readonly student: AgentId; readonly value: number; readonly correct: boolean }[] };

export interface MarketEvent { readonly kind: 'market-day' | 'math-lesson'; readonly summary: string; readonly agentIds: readonly AgentId[]; readonly locationId: LocationId }

export interface SerializedMarketState {
  readonly prices: readonly (readonly [string, number])[];
  readonly purchases: readonly Purchase[];
  readonly log: readonly MarketRecord[];
}

/** Banknotlar: ödeme, toplamı karşılayan en küçük banknot (ya da iki banknot) */
const NOTES = [20, 50, 100, 200];

export class MarketEngine {
  private prices = new Map<string, number>(GOODS.map(g => [g.item, g.base]));
  private purchases: Purchase[] = [];
  private log: MarketRecord[] = [];

  private push(r: MarketRecord): void {
    this.log.push(r);
    if (this.log.length > LOG_MAX) this.log.splice(0, this.log.length - LOG_MAX);
  }

  /** Günlük fiyat: önceki fiyatın ±%8'i, tabanın %70–%140'ı arasında, tamsayı TL */
  private updatePrices(day: number, rng: () => number): void {
    for (const g of GOODS) {
      const cur = this.prices.get(g.item) ?? g.base;
      const next = Math.round(cur * (1 + (rng() - 0.5) * 0.16));
      this.prices.set(g.item, Math.max(Math.round(g.base * 0.7), Math.min(Math.round(g.base * 1.4), Math.max(1, next))));
    }
    this.push({ type: 'prices', day, prices: GOODS.map(g => ({ item: g.item, price: this.prices.get(g.item)! })) });
  }

  step(params: { clock: PhaseClock; agents: readonly EduAgent[]; rng: () => number }): MarketEvent[] {
    const { clock, agents, rng } = params;
    const day = clock.day;
    const events: MarketEvent[] = [];
    if (clock.phase === 'Morning') this.updatePrices(day, rng);

    if (clock.phase === 'Afternoon') {
      const adults = agents.filter(a => a.state.isAlive && (a.age === undefined || a.age >= ADULT_FROM)
        && a.profile.occupation !== STUDENT_JOB).sort((x, y) => (x.profile.agentId < y.profile.agentId ? -1 : 1));
      const n = 3 + Math.floor(rng() * 3);
      const buyers: AgentId[] = [];
      for (let i = 0; i < n && adults.length > 0; i++) {
        const b = adults[Math.floor(rng() * adults.length)]!;
        if (buyers.includes(b.profile.agentId)) continue;
        buyers.push(b.profile.agentId);
        const k = 1 + Math.floor(rng() * 3);
        const pool = [...GOODS];
        const lines = [];
        for (let j = 0; j < k; j++) {
          const g = pool.splice(Math.floor(rng() * pool.length), 1)[0]!;
          const qty = g.unit === 'adet' ? 2 + Math.floor(rng() * 9) : 1 + Math.floor(rng() * 3);
          lines.push({ item: g.item, unit: g.unit, qty, price: this.prices.get(g.item)! });
        }
        const total = lines.reduce((s, l) => s + l.qty * l.price, 0);
        const note = NOTES.find(x => x >= total);
        const paid = note ?? Math.ceil(total / 100) * 100;
        const p: Purchase = { day, buyer: b.profile.agentId, lines, total, paid, change: paid - total };
        this.purchases.push(p);
        this.push({ type: 'purchase', ...p });
      }
      if (this.purchases.length > 200) this.purchases.splice(0, this.purchases.length - 200);
      if (buyers.length) events.push({ kind: 'market-day', locationId: MARKET_LOCATION, agentIds: buyers,
        summary: `Pazarda ${buyers.length} kişi alışveriş yaptı` });
    }

    // Salı ve perşembe sabahı matematik dersi: bu haftanın gerçek alışverişinden problem
    const weekday = day % 7;
    const teacher = agents.find(a => a.state.isAlive && a.profile.occupation === MATH_TEACHER_JOB);
    const students = agents.filter(a => a.state.isAlive && (a.profile.occupation === STUDENT_JOB
      || (a.age !== undefined && a.age >= SCHOOL_AGE && a.age < ADULT_FROM)));
    const recent = this.purchases.filter(p => p.day >= day - 7 && p.day < day);
    if (clock.phase === 'Afternoon' && (weekday === 1 || weekday === 3) && teacher && students.length && recent.length) {
      const idx = Math.floor(rng() * recent.length);
      const p = recent[idx]!;
      const kinds = (['toplam', 'para-ustu', 'fark'] as const).filter(k => k !== 'fark' || p.lines.length >= 2);
      const kind = kinds[Math.floor(rng() * kinds.length)]!;
      const answer = kind === 'toplam' ? p.total : kind === 'para-ustu' ? p.change
        : Math.abs(p.lines[0]!.qty * p.lines[0]!.price - p.lines[1]!.qty * p.lines[1]!.price);
      const answers = students.map(s => {
        const c = s.profile.personalityTraits.conscientiousness;
        const ok = rng() < Math.min(0.95, 0.25 + Math.max(0, c - 0.45) * 2.2);
        // Tipik hata: bir kalemi unutmak ya da çarpmayı atlamak
        const wrong = kind === 'toplam' ? p.total - p.lines[p.lines.length - 1]!.qty * p.lines[p.lines.length - 1]!.price
          + p.lines[p.lines.length - 1]!.price : answer + (rng() < 0.5 || answer < 10 ? 10 : -10);  // para üstü eksiye düşmez
        return { student: s.profile.agentId, value: ok ? answer : wrong, correct: ok || wrong === answer };
      });
      this.push({ type: 'math', day, teacher: teacher.profile.agentId, kind, purchase: p, answer, answers });
      events.push({ kind: 'math-lesson', locationId: makeLocationId('okul_sf'), agentIds: [teacher.profile.agentId, ...students.map(s => s.profile.agentId)],
        summary: `${teacher.profile.name} pazar alışverişinden problem sordu (${answers.filter(a => a.correct).length}/${answers.length} doğru)` });
    }
    return events;
  }

  getLog(): readonly MarketRecord[] { return this.log; }

  serialize(): SerializedMarketState {
    return { prices: [...this.prices], purchases: [...this.purchases], log: [...this.log] };
  }

  rehydrate(s: SerializedMarketState): void {
    this.prices = new Map(s.prices);
    this.purchases = [...s.purchases];
    this.log = [...s.log];
  }
}
