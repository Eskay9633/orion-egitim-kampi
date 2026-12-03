/**
 * İlçe (2026-12-04; sahibin isteği: "Kasaba 2.0 gelişmeli, kasabalar kurulmalı, ilçe olmalı, nüfus artmalı").
 *
 * Bir ilçe = merkez (Şafak) + beş kasaba, hepsi aynı anda yaşar (her kasaba kendi SimulationRunner'ı). Bu motor
 * kasabaların ARASINDA olanı yürütür; kasabaların içine yalnız göçle dokunur:
 *  - Otobüs: her kasabadan merkeze hat, sabit sefer çizelgesi; kasabalar arası yolculuk merkezde aktarmalı.
 *    Süre = km ÷ 45 km/sa, ücret = 10 TL + km başına 1 TL (öğrenci yarı). Son seferden sonra "bugün sefer yok".
 *  - Göç: haftada bir ilçe içinde taşınma (iş, aile, okul, ev) ve ilçe dışından yeni gelenler (haftada 2–5) → nüfus artar (kasaba başına en çok 480).
 *  - Nüfus sayımı: 30 günde bir kasaba kasaba nüfus, gelen ve giden.
 *  - İlçe meclisi: ayda bir bütçe (nüfus payı + eşit pay + oylanan proje payı; hesabın her adımı kayıtta).
 *  - İlçe pazarı: haftada bir bir ürünün kasabalardaki fiyatı (en ucuz nerede; yol parasıyla değer mi).
 *  - İlçe gazetesi: her gün her kasabanın manşeti.
 * Nöbetçi eczane sırası ve hastane (yalnız merkezde) sabit kuraldır; soruları veri tarafı kurar.
 * Hepsi KURGU. Belirlenimci: rng çağırandan, kimlikler sayaçtan.
 */
import { GOODS } from '../engines/market/market-engine.js';

export interface IlceTown {
  readonly id: string; readonly name: string; readonly km: number; readonly center: boolean;
  /** sefer aralığı (dk) ve ilk sefer (dk, gece yarısından) */
  readonly headway: number; readonly first: number;
  /** pazar fiyat çarpanı (merkez 1) */
  readonly priceFactor: number;
}

/** Adlar: ünsüzle (sert) biten, son ünlüsü kalın → ekler hep -'tan/-'ta/-'a/-'ın; kodda ünlü uyumu tahmini yok. */
export const ILCE_TOWNS: readonly IlceTown[] = Object.freeze([
  { id: 'safak', name: 'Şafak', km: 0, center: true, headway: 30, first: 6 * 60, priceFactor: 1 },
  { id: 'karabulak', name: 'Karabulak', km: 12, center: false, headway: 40, first: 6 * 60 + 20, priceFactor: 0.94 },
  { id: 'kocabas', name: 'Kocabaş', km: 18, center: false, headway: 60, first: 6 * 60 + 30, priceFactor: 0.9 },
  { id: 'akyamac', name: 'Akyamaç', km: 24, center: false, headway: 60, first: 6 * 60 + 40, priceFactor: 0.88 },
  { id: 'ilicak', name: 'Ilıcak', km: 8, center: false, headway: 30, first: 6 * 60 + 10, priceFactor: 1.04 },
  { id: 'yassitas', name: 'Yassıtaş', km: 30, center: false, headway: 90, first: 6 * 60 + 50, priceFactor: 0.85 },
]);
export const ILCE_NAME = 'Şafak İlçesi';
export const BUS = { speed: 45, base: 10, perKm: 1, last: 22 * 60, transferMin: 5 } as const;
export const HOSPITAL = { town: 'safak', speed: 60, prep: 5 } as const;
export const BUDGET = { monthly: 900_000, popShare: 50, equalShare: 30, projectShare: 20 } as const;
export const PROJECT_KINDS = ['yol onarımı', 'okul bahçesi', 'sağlık ocağı', 'park', 'su deposu', 'kütüphane'] as const;
const LOG_MAX = 4000;

export const hhmm = (m: number): string => `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;
export const travelMin = (km: number): number => Math.round(km / BUS.speed * 60);
export const fare = (km: number, student = false): number => { const f = BUS.base + BUS.perKm * km; return student ? f / 2 : f; };
/** Bir hattın kalkış saatleri (kasabadan merkeze ve merkezden kasabaya aynı çizelge) */
export function departures(t: IlceTown): number[] { const out: number[] = []; for (let m = t.first; m <= BUS.last; m += t.headway) out.push(m); return out; }
/** Nöbetçi eczane: 1. gün listenin ilk kasabası, sonra sırayla */
export const pharmacyOn = (day: number): IlceTown => ILCE_TOWNS[(day - 1) % ILCE_TOWNS.length]!;

export interface Leg { readonly from: string; readonly to: string; readonly dep: number; readonly arr: number; readonly km: number }
/** Yolculuk planı: istenen saatten sonraki ilk sefer; merkez dışı iki kasaba arasında merkezde aktarma. Sefer yoksa null. */
export function planTrip(from: IlceTown, to: IlceTown, want: number): Leg[] | null {
  const legs: Leg[] = [];
  let now = want;
  const hop = (a: IlceTown, b: IlceTown, line: IlceTown, earliest: number): Leg | null => {
    const dep = departures(line).find(d => d >= earliest);
    if (dep === undefined) return null;
    return { from: a.name, to: b.name, dep, arr: dep + travelMin(line.km), km: line.km };
  };
  const center = ILCE_TOWNS.find(t => t.center)!;
  if (from.center || to.center) {
    const l = hop(from, to, from.center ? to : from, now);
    return l ? [l] : null;
  }
  const a = hop(from, center, from, now); if (!a) return null; legs.push(a); now = a.arr + BUS.transferMin;
  const b = hop(center, to, to, now); if (!b) return null; legs.push(b);
  return legs;
}

export interface Person { readonly id: string; readonly name: string; readonly job: string; readonly age: number | undefined }
/** Kasabaya erişim (koşturucu sağlar) */
export interface TownPort {
  living(): readonly Person[];
  prosperity(): number;
  /** Kişinin kaydı (göçte şablon olarak taşınır; içeriği koşturucunun işi) */
  entry(id: string): unknown;
  /** Göçmeni kasabaya al: şablonun mesleği/kişiliği/yeri, yeni ad ve geçmiş; yeni kimlik döner */
  admit(p: { readonly name: string; readonly template: unknown; readonly age: number; readonly backstory: string }): string;
  depart(id: string, to: string): boolean;
  headline(day: number): string | null;
}

export type IlceRecord =
  | { readonly type: 'otobus'; readonly day: number; readonly who: string; readonly from: string; readonly to: string; readonly want: string;
      readonly student: boolean; readonly legs: readonly { readonly from: string; readonly to: string; readonly dep: string; readonly arr: string; readonly km: number; readonly fare: number }[] | null;
      readonly total: number | null; readonly next: string | null }
  | { readonly type: 'goc'; readonly day: number; readonly who: string; readonly job: string; readonly from: string; readonly to: string; readonly reason: string; readonly outside: boolean }
  | { readonly type: 'nufus'; readonly day: number; readonly towns: readonly { readonly town: string; readonly pop: number; readonly in: number; readonly out: number }[]; readonly total: number }
  | { readonly type: 'meclis'; readonly day: number; readonly budget: number;
      readonly proposals: readonly { readonly town: string; readonly project: string }[]; readonly votes: readonly { readonly town: string; readonly vote: string }[];
      readonly winner: string; readonly tie: boolean;
      readonly shares: readonly { readonly town: string; readonly pop: number; readonly popPart: number; readonly equalPart: number; readonly projectPart: number; readonly total: number }[];
      readonly totalPop: number; readonly remainder: number }
  | { readonly type: 'pazar'; readonly day: number; readonly item: string; readonly unit: string; readonly prices: readonly { readonly town: string; readonly price: number }[] }
  | { readonly type: 'gazete'; readonly day: number; readonly items: readonly { readonly town: string; readonly text: string }[] };

const OUTSIDE = ['Ankara', 'İzmir', 'Bursa', 'Konya', 'Eskişehir', 'Trabzon', 'Samsun', 'Antalya'];
const OUTSIDE_ABL: Record<string, string> = { Ankara: "Ankara'dan", İzmir: "İzmir'den", Bursa: "Bursa'dan", Konya: "Konya'dan",
  Eskişehir: "Eskişehir'den", Trabzon: "Trabzon'dan", Samsun: "Samsun'dan", Antalya: "Antalya'dan" };
const REASONS = ['iş', 'aile', 'okul', 'ev'];
const pick = <T>(rng: () => number, xs: readonly T[]): T => xs[Math.floor(rng() * xs.length)]!;

export interface IlceEvent { readonly kind: string; readonly summary: string }

export class IlceEngine {
  private log: IlceRecord[] = [];
  private moved = new Map<string, { in: number; out: number }>();
  constructor(private readonly towns: ReadonlyMap<string, TownPort>, private readonly names: () => string, private readonly maxPop = 480) {}
  private push(r: IlceRecord): void { this.log.push(r); if (this.log.length > LOG_MAX * 4) this.log.splice(0, this.log.length - LOG_MAX * 4); }
  private port(id: string): TownPort { return this.towns.get(id)!; }
  private bump(id: string, k: 'in' | 'out'): void { const m = this.moved.get(id) ?? { in: 0, out: 0 }; m[k]++; this.moved.set(id, m); }

  /** Günün sonunda (gece fazından sonra) bir kez */
  stepDay(day: number, rng: () => number): IlceEvent[] {
    const ev: IlceEvent[] = [];
    const T = ILCE_TOWNS;
    // Otobüs: her gün iki yolculuk
    for (let k = 0; k < 2; k++) {
      const from = pick(rng, T); const to = pick(rng, T.filter(t => t !== from));
      const adults = this.port(from.id).living().filter(p => (p.age ?? 30) >= 12);
      if (!adults.length) continue;
      const who = pick(rng, adults);
      const student = (who.age ?? 30) < 23 || /Öğrenci/.test(who.job);
      const want = 6 * 60 + 5 * Math.floor(rng() * 204); // 06:00–22:55
      const legs = planTrip(from, to, want);
      const firstTomorrow = legs ? null : hhmm(departures(from.center ? to : from)[0]!);
      const L = legs?.map(l => ({ from: l.from, to: l.to, dep: hhmm(l.dep), arr: hhmm(l.arr), km: l.km, fare: fare(l.km, student) })) ?? null;
      this.push({ type: 'otobus', day, who: who.name, from: from.name, to: to.name, want: hhmm(want), student, legs: L,
        total: L ? L.reduce((s, l) => s + l.fare, 0) : null, next: firstTomorrow });
    }
    // Göç: haftada bir
    if (day % 7 === 0) {
      if (rng() < 0.6) { // ilçe içi
        const from = pick(rng, T); const to = pick(rng, T.filter(t => t !== from));
        const cand = this.port(from.id).living().filter(p => (p.age ?? 30) >= 20 && p.job !== 'Çocuk');
        if (cand.length && this.port(to.id).living().length < this.maxPop) {
          const p = pick(rng, cand); const reason = pick(rng, REASONS);
          if (this.port(from.id).depart(p.id, to.name)) {
            this.port(to.id).admit({ name: p.name, template: this.port(from.id).entry(p.id), age: p.age ?? 30, backstory: `${from.name}'tan ${reason} için taşındı.` });
            this.bump(from.id, 'out'); this.bump(to.id, 'in');
            this.push({ type: 'goc', day, who: p.name, job: p.job, from: from.name, to: to.name, reason, outside: false });
            ev.push({ kind: 'ilce-goc', summary: `${p.name} ${from.name}'tan ${to.name}'a taşındı (${reason}).` });
          }
        }
      }
      const n = 2 + Math.floor(rng() * 4); // ilçe dışından: haftada 2–5 kişi
      for (let i = 0; i < n; i++) {
        const open = T.filter(t => this.port(t.id).living().length < this.maxPop);
        if (!open.length) break;
        const w = open.map(t => 1 + this.port(t.id).prosperity());
        let r = rng() * w.reduce((a, b) => a + b, 0); let to = open[0]!;
        for (let j = 0; j < open.length; j++) { r -= w[j]!; if (r <= 0) { to = open[j]!; break; } }
        const tmpl = pick(rng, this.port(to.id).living().filter(p => (p.age ?? 30) >= 18 && p.job !== 'Çocuk'));
        if (!tmpl) continue;
        const city = pick(rng, OUTSIDE); const reason = pick(rng, REASONS);
        const name = this.names();
        this.port(to.id).admit({ name, template: this.port(to.id).entry(tmpl.id), age: 20 + Math.floor(rng() * 26), backstory: `${OUTSIDE_ABL[city]} ${reason} için geldi.` });
        this.bump(to.id, 'in');
        this.push({ type: 'goc', day, who: name, job: tmpl.job, from: city, to: to.name, reason, outside: true });
        ev.push({ kind: 'ilce-goc', summary: `${name} ${OUTSIDE_ABL[city]} ${to.name}'a yerleşti (${reason}).` });
      }
    }
    // Nüfus sayımı
    if (day % 30 === 0) {
      const towns = T.map(t => ({ town: t.name, pop: this.port(t.id).living().length, in: this.moved.get(t.id)?.in ?? 0, out: this.moved.get(t.id)?.out ?? 0 }));
      this.moved.clear();
      this.push({ type: 'nufus', day, towns, total: towns.reduce((s, x) => s + x.pop, 0) });
    }
    // İlçe meclisi: bütçe
    if (day % 30 === 15) {
      const pops = T.map(t => this.port(t.id).living().length);
      const totalPop = pops.reduce((a, b) => a + b, 0);
      const proposals = T.map(t => ({ town: t.name, project: pick(rng, PROJECT_KINDS) }));
      const votes = T.map(t => ({ town: t.name, vote: rng() < 0.5 ? t.name : pick(rng, T.filter(x => x !== t)).name }));
      const tally = new Map<string, number>(); for (const v of votes) tally.set(v.vote, (tally.get(v.vote) ?? 0) + 1);
      const top = Math.max(...tally.values());
      const tied = T.filter(t => tally.get(t.name) === top);
      // Eşitlikte kural: nüfusu en kalabalık olan (o da eşitse listede önce gelen)
      const winner = tied.length === 1 ? tied[0]! : [...tied].sort((a, b) => pops[T.indexOf(b)]! - pops[T.indexOf(a)]!)[0]!;
      const popPool = BUDGET.monthly * BUDGET.popShare / 100, eqPool = BUDGET.monthly * BUDGET.equalShare / 100, prPool = BUDGET.monthly * BUDGET.projectShare / 100;
      const shares = T.map((t, i) => { const popPart = Math.floor(popPool * pops[i]! / totalPop); const equalPart = eqPool / T.length;
        const projectPart = t === winner ? prPool : 0; return { town: t.name, pop: pops[i]!, popPart, equalPart, projectPart, total: popPart + equalPart + projectPart }; });
      const remainder = BUDGET.monthly - shares.reduce((s, x) => s + x.total, 0);
      this.push({ type: 'meclis', day, budget: BUDGET.monthly, proposals, votes, winner: winner.name, tie: tied.length > 1, shares, totalPop, remainder });
      const proj = proposals.find(p => p.town === winner.name)!.project;
      ev.push({ kind: 'ilce-meclis', summary: `İlçe meclisi ${winner.name}'ın ${proj} projesini seçti${tied.length > 1 ? ' (oylar eşitti, kalabalık kasaba kuralı)' : ''}.` });
    }
    // İlçe pazarı
    if (day % 7 === 3) {
      const g = pick(rng, GOODS);
      this.push({ type: 'pazar', day, item: g.item, unit: g.unit,
        prices: T.map(t => ({ town: t.name, price: Math.max(1, Math.round(g.base * t.priceFactor * (0.92 + rng() * 0.16))) })) });
    }
    // İlçe gazetesi
    const items = T.map(t => ({ town: t.name, text: this.port(t.id).headline(day) })).filter((x): x is { town: string; text: string } => !!x.text);
    if (items.length) this.push({ type: 'gazete', day, items });
    return ev;
  }

  getLog(): readonly IlceRecord[] { return this.log; }
}
