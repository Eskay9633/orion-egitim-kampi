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
 * 2026-12-04 (sahibin isteği: "içine farklı farklı şeyler katmak lazım"):
 *  - Hava ve mevsim: 360 günlük yıl (12 × 30 gün); her gün her kasabanın en düşük/en yüksek sıcaklığı, gök durumu, yağış.
 *    Yükseklik farkı kasabaya göre (Yassıtaş en soğuk). Yoğun kar ya da sel uzak kasabanın yolunu o gün kapatır;
 *    o kasabaya/kasabadan otobüs seferi yapılmaz (kayıtta closed).
 *  - İlçe futbol ligi: 180 günde bir sezon, 6 takım çift devreli (10 hafta); galibiyet 3, beraberlik 1 puan; sıralama
 *    puan → averaj → atılan gol → liste sırası.
 *  - İş ilanları: haftada bir; maaş, haftalık saat, başvuranlar ve işe alınan.
 *  - Kooperatif kredisi: ayda bir; BASİT faiz (aylık oran × ay × anapara), eşit taksit.
 * Nöbetçi eczane sırası ve hastane (yalnız merkezde) sabit kuraldır; soruları veri tarafı kurar.
 * Hepsi KURGU. Belirlenimci: rng çağırandan, kimlikler sayaçtan.
 */
import { GOODS } from '../engines/market/market-engine.js';
import { createSeededRng } from '../rng/seeded-rng.js';
import { PhoneRecord, phoneDay, weekday } from './telefon.js';
import { MesajRecord, messageDay } from './mesaj.js';
import { AsistanRecord, AsistanSim } from './asistan.js';
import { Obj, YasamRecord, YasamSim } from './yasam.js';
import { EvrenRecord, EvrenSim } from './evren.js';
import { AtolyeRecord, AtolyeSim } from './atolye.js';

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
// monthly: yalnız varsayılan; gerçek bütçe her mecliste BUDGET_RANGE içinden (2026-12-28: hep 900.000'di, cevap ezberleniyordu)
export const BUDGET_RANGE = { min: 600_000, max: 1_500_000, step: 50_000 } as const;
export const BUDGET = { monthly: 900_000, popShare: 50, equalShare: 30, projectShare: 20 } as const;
export const PROJECT_KINDS = ['yol onarımı', 'okul bahçesi', 'sağlık ocağı', 'park', 'su deposu', 'kütüphane'] as const;
const LOG_MAX = 4000;
const PHONE_MAX = 6000;
const MSG_MAX = 6000;
const ASIS_MAX = 8000;
const YASAM_MAX = 8000;
const KAPI_MAX = 6000;

// ------------------------------------------------------------------ hava, lig, iş, kredi (2026-12-04)
export const MONTHS = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık'] as const;
export const SEASON_OF = ['kış', 'kış', 'ilkbahar', 'ilkbahar', 'ilkbahar', 'yaz', 'yaz', 'yaz', 'sonbahar', 'sonbahar', 'sonbahar', 'kış'] as const;
/** Ayın ortalama en yüksek sıcaklığı (merkez); en düşük = en yüksek − 9 */
const MONTH_MAX = [6, 8, 13, 18, 23, 28, 31, 31, 26, 20, 13, 8];
const RAIN_P = [0.45, 0.4, 0.35, 0.3, 0.2, 0.1, 0.05, 0.05, 0.15, 0.3, 0.4, 0.45];
/** Yükseklik: kasabanın merkeze göre sıcaklık farkı (°C) */
export const ALT_DIFF: Readonly<Record<string, number>> = { safak: 0, karabulak: -1, kocabas: -2, akyamac: -3, ilicak: 1, yassitas: -5 };
/** Yol kapanma kuralı: merkeze en az bu kadar uzak kasabada kar ≥ snowCm ya da yağmur ≥ floodMm */
export const ROAD = { minKm: 18, snowCm: 15, floodMm: 25 } as const;
export const LEAGUE = { rounds: 10, win: 3, draw: 1, every: 180 } as const;
export const COOP = { rates: [1, 1.5, 2, 2.5], months: [6, 12, 18, 24, 36] } as const;
/** Sim yılı 360 gündür; etiket gerçek (artık olmayan) 365 günlük takvime ölçeklenir: "30 Şubat" gibi var olmayan bir
 *  tarih yazılmaz. Ay etiketi, mevsim ve aylık sıcaklık aynı aydan okunur (2026-12-05 denetimi). */
const realDate = (day: number): Date => new Date(Date.UTC(2023, 0, 1 + Math.floor((((day - 1) % 360) * 365) / 360)));
export const monthOf = (day: number): number => realDate(day).getUTCMonth(); // 0 = Ocak
export const dateOf = (day: number): string =>
  `${realDate(day).getUTCDate()} ${MONTHS[monthOf(day)]}, ${Math.floor((day - 1) / 360) + 1}. yıl`;

/** Çift devreli fikstür (çember yöntemi): 6 takım → 10 hafta × 3 maç; ikinci devrede ev sahibi değişir */
export function fixture(n: number): [number, number][][] {
  const ids = [...Array(n).keys()];
  const first: [number, number][][] = [];
  for (let r = 0; r < n - 1; r++) {
    const week: [number, number][] = [];
    for (let i = 0; i < n / 2; i++) {
      const a = ids[i]!, b = ids[n - 1 - i]!;
      week.push(r % 2 === 0 ? [a, b] : [b, a]);
    }
    first.push(week);
    ids.splice(1, 0, ids.pop()!); // ilk sabit, diğerleri döner
  }
  return [...first, ...first.map(w => w.map(([a, b]) => [b, a] as [number, number]))];
}

export interface TableRow { readonly town: string; o: number; g: number; b: number; m: number; ag: number; yg: number; p: number }
export function sortTable(rows: TableRow[], order: readonly string[]): TableRow[] {
  return [...rows].sort((x, y) => y.p - x.p || (y.ag - y.yg) - (x.ag - x.yg) || y.ag - x.ag || order.indexOf(x.town) - order.indexOf(y.town));
}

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
      readonly total: number | null; readonly next: string | null; readonly closed?: string }
  | { readonly type: 'goc'; readonly day: number; readonly who: string; readonly job: string; readonly from: string; readonly to: string; readonly reason: string; readonly outside: boolean }
  | { readonly type: 'nufus'; readonly day: number; readonly towns: readonly { readonly town: string; readonly pop: number; readonly in: number; readonly out: number }[]; readonly total: number }
  | { readonly type: 'meclis'; readonly day: number; readonly budget: number;
      readonly proposals: readonly { readonly town: string; readonly project: string }[]; readonly votes: readonly { readonly town: string; readonly vote: string }[];
      readonly winner: string; readonly tie: boolean;
      readonly shares: readonly { readonly town: string; readonly pop: number; readonly popPart: number; readonly equalPart: number; readonly projectPart: number; readonly total: number }[];
      readonly totalPop: number; readonly remainder: number }
  | { readonly type: 'pazar'; readonly day: number; readonly item: string; readonly unit: string; readonly prices: readonly { readonly town: string; readonly price: number }[] }
  | { readonly type: 'gazete'; readonly day: number; readonly items: readonly { readonly town: string; readonly text: string }[] }
  | { readonly type: 'hava'; readonly day: number; readonly date: string; readonly season: string;
      readonly towns: readonly { readonly town: string; readonly min: number; readonly max: number; readonly sky: string; readonly amount: number }[] }
  | { readonly type: 'yol'; readonly day: number; readonly date: string; readonly town: string; readonly cause: string; readonly amount: number }
  | { readonly type: 'lig'; readonly day: number; readonly season: number; readonly round: number;
      readonly matches: readonly { readonly home: string; readonly away: string; readonly hg: number; readonly ag: number }[];
      readonly table: readonly TableRow[]; readonly final: boolean }
  | { readonly type: 'ilan'; readonly day: number; readonly town: string; readonly job: string; readonly salary: number; readonly hours: number;
      readonly applicants: readonly string[]; readonly hired: string }
  | { readonly type: 'kredi'; readonly day: number; readonly town: string; readonly who: string; readonly job: string; readonly purpose: string;
      readonly amount: number; readonly months: number; readonly rate: number; readonly interest: number; readonly total: number; readonly installment: number };

const OUTSIDE = ['Ankara', 'İzmir', 'Bursa', 'Konya', 'Eskişehir', 'Trabzon', 'Samsun', 'Antalya'];
const OUTSIDE_ABL: Record<string, string> = { Ankara: "Ankara'dan", İzmir: "İzmir'den", Bursa: "Bursa'dan", Konya: "Konya'dan",
  Eskişehir: "Eskişehir'den", Trabzon: "Trabzon'dan", Samsun: "Samsun'dan", Antalya: "Antalya'dan" };
const REASONS = ['iş', 'aile', 'okul', 'ev'];
const pick = <T>(rng: () => number, xs: readonly T[]): T => xs[Math.floor(rng() * xs.length)]!;

export interface IlceEvent { readonly kind: string; readonly summary: string }

export class IlceEngine {
  private log: IlceRecord[] = [];
  private moved = new Map<string, { in: number; out: number }>();
  /** Hava ayrı akıştan: eski kayıtların sırası (otobüs, göç, …) hava eklenince kaymasın */
  private readonly wx: () => number;
  // Dönem başında belirlenir. Günlük hava değişse de haftada/ayda tek fırsat.
  private migrationDay = 0;
  private marketDay = 0;
  private councilDay = 0;
  private closed = new Map<string, string>(); // bugün yolu kapalı kasaba → neden
  private table: TableRow[] = [];
  private fix = fixture(ILCE_TOWNS.length);
  // Telefon günü (2026-12-04): ayrı akış ve ayrı kayıt; eski kayıtların sırası ve LOG_MAX kesimi değişmez
  private readonly ph: () => number;
  private phoneLog: PhoneRecord[] = [];
  private today = new Map<string, { min: number; max: number; sky: string }>();
  private prices = new Map<string, number>();
  private applicants: string[] = [];
  // Kasaba WhatsApp'ı (2026-12-04, Zoe): ayrı akış ve ayrı kayıt; yalnız okunan bilgiler (lig galibi, ilan) rng'ye dokunmaz
  private readonly zm: () => number;
  private msgLog: MesajRecord[] = [];
  private wins: { day: number; towns: string[] } = { day: -1, towns: [] };
  private job: { day: number; job: string } | null = null;
  // Kasabalının asistanı (2026-12-05: tarz, hafıza, netleştirme, ton, kavanoz): ayrı akış, ayrı kayıt
  private readonly as: () => number;
  private readonly asistan = new AsistanSim();
  private asisLog: AsistanRecord[] = [];
  // Kasaba yaşamı (2026-12-05: teyit, itiraz, hesap, kural, ödev, acil, kütüphane, metin): ayrı akış, ayrı kayıt
  private readonly ya: () => number;
  private readonly yasam = new YasamSim();
  private yasamLog: YasamRecord[] = [];
  // Kasaba 2.5 (2026-12-05): Kapı (kurgu evrenler, rol) ve Oyun Atölyesi; ayrı akışlar, ayrı kayıtlar
  private readonly ev: () => number;
  private readonly at: () => number;
  private readonly bt: () => number; // meclis bütçesi (2026-12-28): ana akışı tüketmez
  private readonly evren = new EvrenSim();
  private readonly atolye = new AtolyeSim();
  private evrenLog: EvrenRecord[] = [];
  private atolyeLog: AtolyeRecord[] = [];
  constructor(private readonly towns: ReadonlyMap<string, TownPort>, private readonly names: () => string, private readonly maxPop = 480, seed = 1,
    private readonly phonePerTown = 2) {
    this.wx = createSeededRng(seed * 7477 + 3);
    this.ph = createSeededRng(seed * 9173 + 11);
    this.zm = createSeededRng(seed * 6151 + 29);
    this.as = createSeededRng(seed * 4099 + 41);
    this.ya = createSeededRng(seed * 5333 + 53);
    this.ev = createSeededRng(seed * 6971 + 67);
    this.at = createSeededRng(seed * 7121 + 71);
    this.bt = createSeededRng(seed * 8209 + 83);
  }
  private push(r: IlceRecord): void { this.log.push(r); if (this.log.length > LOG_MAX * 4) this.log.splice(0, this.log.length - LOG_MAX * 4); }
  private port(id: string): TownPort { return this.towns.get(id)!; }
  private bump(id: string, k: 'in' | 'out'): void { const m = this.moved.get(id) ?? { in: 0, out: 0 }; m[k]++; this.moved.set(id, m); }

  /** Günün sonunda (gece fazından sonra) bir kez */
  stepDay(day: number, rng: () => number): IlceEvent[] {
    const ev: IlceEvent[] = [];
    const T = ILCE_TOWNS;
    this.weather(day, ev);
    if ((day - 1) % 7 === 0) {
      const cold = T.filter(t => (this.today.get(t.id)?.min ?? 0) < 0).length;
      this.migrationDay = day + Math.min(6, this.closed.size + Math.floor(rng() * 7));
      this.marketDay = day + Math.min(6, Math.floor(cold / 2 + rng() * 4));
    }
    if ((day - 1) % 30 === 0) {
      this.councilDay = day + 9 + this.closed.size + Math.floor(rng() * 10);
    }
    // Otobüs: her gün iki yolculuk
    for (let k = 0; k < 2; k++) {
      const from = pick(rng, T); const to = pick(rng, T.filter(t => t !== from));
      const adults = this.port(from.id).living().filter(p => (p.age ?? 30) >= 12);
      if (!adults.length) continue;
      const who = pick(rng, adults);
      const student = (who.age ?? 30) < 23 || /Öğrenci/.test(who.job);
      const want = 6 * 60 + 5 * Math.floor(rng() * 204); // 06:00–22:55
      const shut = [from, to].find(t => this.closed.has(t.id));
      const legs = shut ? null : planTrip(from, to, want);
      const firstTomorrow = legs || shut ? null : hhmm(departures(from.center ? to : from)[0]!);
      const L = legs?.map(l => ({ from: l.from, to: l.to, dep: hhmm(l.dep), arr: hhmm(l.arr), km: l.km, fare: fare(l.km, student) })) ?? null;
      this.push({ type: 'otobus', day, who: who.name, from: from.name, to: to.name, want: hhmm(want), student, legs: L,
        total: L ? L.reduce((s, l) => s + l.fare, 0) : null, next: firstTomorrow, ...(shut ? { closed: shut.name } : {}) });
    }
    // Göç: haftada bir
    if (day === this.migrationDay) {
      if (rng() < 0.6) { // ilçe içi
        const from = pick(rng, T);
        const open = T.filter(t => t !== from && !this.closed.has(t.id) && this.port(t.id).living().length < this.maxPop);
        const jobs = open.filter(t => this.port(t.id).prosperity() > this.port(from.id).prosperity());
        const to = pick(rng, jobs.length && rng() < 0.5 ? jobs : open.length ? open : T.filter(t => t !== from));
        const cand = this.port(from.id).living().filter(p => (p.age ?? 30) >= 20 && p.job !== 'Çocuk');
        if (open.length && !this.closed.has(from.id) && cand.length && this.port(to.id).living().length < this.maxPop) {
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
    if (day === this.councilDay) {
      const pops = T.map(t => this.port(t.id).living().length);
      const totalPop = pops.reduce((a, b) => a + b, 0);
      const proposals = T.map(t => ({ town: t.name, project: pick(rng, PROJECT_KINDS) }));
      const crowded = T.filter((_, i) => pops[i]! * T.length > totalPop);
      const votes = T.map(t => {
        const others = T.filter(x => x !== t);
        const need = crowded.filter(x => x !== t);
        const allies = need.length && rng() < 0.5 ? need : others;
        return { town: t.name, vote: rng() < 0.5 ? t.name : pick(rng, allies).name };
      });
      const tally = new Map<string, number>(); for (const v of votes) tally.set(v.vote, (tally.get(v.vote) ?? 0) + 1);
      const top = Math.max(...tally.values());
      const tied = T.filter(t => tally.get(t.name) === top);
      // Eşitlikte kural: nüfusu en kalabalık olan (o da eşitse listede önce gelen)
      const winner = tied.length === 1 ? tied[0]! : [...tied].sort((a, b) => pops[T.indexOf(b)]! - pops[T.indexOf(a)]!)[0]!;
      const steps = (BUDGET_RANGE.max - BUDGET_RANGE.min) / BUDGET_RANGE.step + 1;
      const monthly = BUDGET_RANGE.min + BUDGET_RANGE.step * Math.floor(this.bt() * steps);
      const popPool = monthly * BUDGET.popShare / 100, eqPool = monthly * BUDGET.equalShare / 100, prPool = monthly * BUDGET.projectShare / 100;
      const shares = T.map((t, i) => { const popPart = Math.floor(popPool * pops[i]! / totalPop); const equalPart = eqPool / T.length;
        const projectPart = t === winner ? prPool : 0; return { town: t.name, pop: pops[i]!, popPart, equalPart, projectPart, total: popPart + equalPart + projectPart }; });
      const remainder = monthly - shares.reduce((s, x) => s + x.total, 0);
      this.push({ type: 'meclis', day, budget: monthly, proposals, votes, winner: winner.name, tie: tied.length > 1, shares, totalPop, remainder });
      const proj = proposals.find(p => p.town === winner.name)!.project;
      ev.push({ kind: 'ilce-meclis', summary: `İlçe meclisi ${winner.name}'ın ${proj} projesini seçti${tied.length > 1 ? ' (oylar eşitti, kalabalık kasaba kuralı)' : ''}.` });
    }
    // İlçe pazarı
    if (day === this.marketDay) {
      const g = pick(rng, GOODS);
      const prices = T.map(t => ({ town: t.name, price: Math.max(1, Math.round(g.base * t.priceFactor * (this.closed.has(t.id) ? 1.12 : 1) * (0.92 + rng() * 0.16))) }));
      this.push({ type: 'pazar', day, item: g.item, unit: g.unit, prices });
      this.prices.set(g.item, prices[0]!.price);
    }
    // İlçe gazetesi
    const items = T.map(t => ({ town: t.name, text: this.port(t.id).headline(day) })).filter((x): x is { town: string; text: string } => !!x.text);
    if (items.length) this.push({ type: 'gazete', day, items });
    // Yeni aileler ayrı akıştan (wx): eski kayıtların rng sırası değişmez
    if (day % 7 === 6) this.league(day, ev);
    if (day % 7 === 5) this.jobAd(day, ev);
    if (day % 30 === 20) this.loan(day, ev);
    this.phones(day);
    this.messages(day);
    this.assistant(day);
    this.life(day);
    this.kapi(day);
    return ev;
  }

  /** Telefon günü: her kasabadan phonePerTown kişi, kendi hayatından 2–4 istek */
  private phones(day: number): void {
    const r = this.ph, names = ILCE_TOWNS.map(t => t.name);
    for (const t of ILCE_TOWNS) {
      const people = this.port(t.id).living().filter(p => (p.age ?? 30) >= 14 && p.job !== 'Çocuk');
      if (!people.length) continue;
      const ppl = people.map(p => ({ name: p.name, job: p.job, age: p.age ?? 30 }));
      for (let i = 0; i < this.phonePerTown; i++) {
        const who = ppl[Math.floor(r() * ppl.length)]!;
        const weather = this.today.get(t.name) ?? null;
        const reqs = phoneDay(r, day, who, { town: t.name, towns: names, people: ppl, weather, closed: this.closed.has(t.id),
          prices: this.prices, applicants: this.applicants });
        this.phoneLog.push({ type: 'telefon', day, wd: weekday(day), town: t.name, who: who.name, age: who.age, job: who.job, weather, reqs });
      }
    }
    if (this.phoneLog.length > PHONE_MAX) this.phoneLog.splice(0, this.phoneLog.length - PHONE_MAX);
  }

  getPhoneLog(): readonly PhoneRecord[] { return this.phoneLog; }

  /** Kasaba WhatsApp'ı: her kasabadan phonePerTown kasabalının telefonuna bir konuşma düşer */
  private messages(day: number): void {
    const r = this.zm, names = ILCE_TOWNS.map(t => t.name);
    for (const t of ILCE_TOWNS) {
      const ppl = this.port(t.id).living().filter(p => (p.age ?? 30) >= 14 && p.job !== 'Çocuk').map(p => ({ name: p.name, job: p.job, age: p.age ?? 30 }));
      for (let i = 0; i < this.phonePerTown; i++) {
        const rec = messageDay(r, day, { town: t.name, towns: names, people: ppl, weather: this.today.get(t.name) ?? null,
          closed: this.closed.get(t.id) ?? null, leagueWin: this.wins.day === day && this.wins.towns.includes(t.name) ? t.name : null,
          jobAd: this.job && day - this.job.day <= 2 ? this.job.job : null, departures: [] });
        if (rec) this.msgLog.push(rec);
      }
    }
    if (this.msgLog.length > MSG_MAX) this.msgLog.splice(0, this.msgLog.length - MSG_MAX);
  }

  getMessageLog(): readonly MesajRecord[] { return this.msgLog; }

  /** Kasabalının asistanı: her kasabadan phonePerTown + 1 konuşma; kişinin tarzı, notları ve kavanozu günler boyu taşınır */
  private assistant(day: number): void {
    const r = this.as, names = ILCE_TOWNS.map(t => t.name), center = ILCE_TOWNS.find(t => t.center)!.name;
    const adult = (p: Person) => (p.age ?? 30) >= 14 && p.job !== 'Çocuk';
    const all = ILCE_TOWNS.flatMap(t => this.port(t.id).living().filter(adult).map(p => ({ name: p.name, job: p.job, age: p.age ?? 30, town: t.name })));
    const first = [...this.prices.entries()][0];
    const g = first ? GOODS.find(x => x.item === first[0]) : undefined;
    const price = first && g ? { item: first[0], unit: g.unit, price: first[1] } : null;
    for (const t of ILCE_TOWNS) {
      const people = all.filter(p => p.town === t.name).map(p => ({ name: p.name, job: p.job, age: p.age }));
      for (let i = 0; i < this.phonePerTown + 1; i++) {
        const rec = this.asistan.day(r, day, { town: t.name, towns: names, center, people, all, weather: this.today.get(t.name) ?? null,
          closed: this.closed.get(t.id) ?? null, leagueWin: this.wins.day === day && this.wins.towns.includes(t.name),
          jobAd: this.job && day - this.job.day <= 2 ? this.job.job : null, price });
        if (rec) this.asisLog.push(rec);
      }
    }
    if (this.asisLog.length > ASIS_MAX) this.asisLog.splice(0, this.asisLog.length - ASIS_MAX);
  }

  getAssistantLog(): readonly AsistanRecord[] { return this.asisLog; }

  /** Günün olayları söylenti/yazma kaynağı olarak (yalnız okunur) */
  private todays(day: number): Obj[] {
    const out: Obj[] = [];
    for (let i = this.log.length - 1; i >= 0 && this.log[i]!.day === day; i--) {
      const e = this.log[i]!;
      if (e.type === 'ilan') out.push({ k: 'ilan', town: e.town, job: e.job, salary: e.salary, hours: e.hours });
      else if (e.type === 'yol') out.push({ k: 'yol', town: e.town, cause: e.cause });
      else if (e.type === 'lig') for (const m of e.matches) out.push({ k: 'lig', home: m.home, away: m.away, hg: m.hg, ag: m.ag });
      else if (e.type === 'meclis') out.push({ k: 'meclis', town: e.winner, project: e.proposals.find(p => p.town === e.winner)?.project ?? 'park' });
      else if (e.type === 'pazar') out.push({ k: 'pazar', item: e.item, unit: e.unit, town: e.prices[0]!.town, price: e.prices[0]!.price });
    }
    return out.reverse();
  }

  /** Kasaba yaşamı: söylentiler yayılır; her kasabadan phonePerTown + 1 konuşma */
  private life(day: number): void {
    const r = this.ya, names = ILCE_TOWNS.map(t => t.name), center = ILCE_TOWNS.find(t => t.center)!.name;
    const events = this.todays(day);
    this.yasam.spread(r, day, events, names);
    const units = new Map(GOODS.map(g => [g.item, g.unit]));
    for (const t of ILCE_TOWNS) {
      const living = this.port(t.id).living();
      const adults = living.filter(p => (p.age ?? 30) >= 14 && p.job !== 'Çocuk').map(p => ({ name: p.name, job: p.job, age: p.age ?? 30 }));
      const children = living.filter(p => (p.age ?? 30) >= 7 && (p.age ?? 30) <= 14).map(p => ({ name: p.name, job: p.job, age: p.age ?? 10 }));
      for (let i = 0; i < this.phonePerTown + 1; i++) {
        const rec = this.yasam.day(r, day, { town: t.name, towns: names, center, adults, children, events, prices: this.prices, units,
          closed: this.closed.get(t.id) ?? null });
        if (rec) this.yasamLog.push(rec);
      }
    }
    if (this.yasamLog.length > YASAM_MAX) this.yasamLog.splice(0, this.yasamLog.length - YASAM_MAX);
  }

  getLifeLog(): readonly YasamRecord[] { return this.yasamLog; }

  /** Kasaba 2.5: her kasabadan günde bir Kapı oturumu ve bir atölye işi */
  private kapi(day: number): void {
    for (const t of ILCE_TOWNS) {
      const adults = this.port(t.id).living().filter(p => (p.age ?? 30) >= 14 && p.job !== 'Çocuk')
        .map(p => ({ name: p.name, job: p.job, age: p.age ?? 30 }));
      const e = this.evren.day(this.ev, day, t.name, adults);
      if (e) this.evrenLog.push(e);
      const a = this.atolye.day(this.at, day, t.name, adults);
      if (a) this.atolyeLog.push(a);
    }
    if (this.evrenLog.length > KAPI_MAX) this.evrenLog.splice(0, this.evrenLog.length - KAPI_MAX);
    if (this.atolyeLog.length > KAPI_MAX) this.atolyeLog.splice(0, this.atolyeLog.length - KAPI_MAX);
  }

  getUniverseLog(): readonly EvrenRecord[] { return this.evrenLog; }
  getWorkshopLog(): readonly AtolyeRecord[] { return this.atolyeLog; }

  private weather(day: number, ev: IlceEvent[]): void {
    const r = this.wx, mo = monthOf(day);
    this.closed.clear();
    const swing = Math.round((r() - 0.5) * 6); // ilçe geneli günlük sapma
    const wet = r() < RAIN_P[mo]!;
    const towns = ILCE_TOWNS.map(t => {
      const max = MONTH_MAX[mo]! + swing + ALT_DIFF[t.id]! + Math.round((r() - 0.5) * 2);
      const min = max - 8 - Math.floor(r() * 3);
      const rains = wet && r() < 0.85;
      const snow = rains && min <= 0 && max <= 6;
      const amount = rains ? 1 + Math.floor(r() ** 3 * 32) : 0; // çoğu yağış hafif, yoğunu seyrek
      const sky = !rains ? (r() < 0.6 ? 'güneşli' : 'bulutlu') : snow ? 'karlı' : amount >= 15 ? 'sağanak' : 'yağmurlu';
      if (t.km >= ROAD.minKm && ((snow && amount >= ROAD.snowCm) || (!snow && amount >= ROAD.floodMm))) {
        const cause = snow ? 'kar' : 'sel';
        this.closed.set(t.id, cause);
        this.push({ type: 'yol', day, date: dateOf(day), town: t.name, cause, amount });
        ev.push({ kind: 'ilce-yol', summary: `${t.name} yolu ${cause} yüzünden kapandı.` });
      }
      return { town: t.name, min, max, sky, amount };
    });
    this.push({ type: 'hava', day, date: dateOf(day), season: SEASON_OF[mo]!, towns });
    this.today = new Map(towns.map(x => [x.town, { min: x.min, max: x.max, sky: x.sky }]));
  }

  private league(day: number, ev: IlceEvent[]): void {
    const T = ILCE_TOWNS, r = this.wx;
    const inSeason = (day - 1) % LEAGUE.every;
    const round = Math.floor(inSeason / 7); // 0..; hafta 7. gününden önce maç yok
    if (round >= LEAGUE.rounds) return;
    const season = Math.floor((day - 1) / LEAGUE.every) + 1;
    if (round === 0) this.table = T.map(t => ({ town: t.name, o: 0, g: 0, b: 0, m: 0, ag: 0, yg: 0, p: 0 }));
    const goals = (home: boolean, pros: number): number => {
      const lam = 1.1 + (home ? 0.35 : 0) + Math.min(0.6, Math.max(-0.3, pros / 200));
      let k = 0, p = Math.exp(-lam), c = p; const u = r();
      while (u > c && k < 7) { k++; p *= lam / k; c += p; }
      return k;
    };
    const matches = this.fix[round]!.map(([a, b]) => {
      const A = T[a]!, B = T[b]!;
      const hg = goals(true, this.port(A.id).prosperity()), ag = goals(false, this.port(B.id).prosperity());
      const ra = this.table.find(x => x.town === A.name)!, rb = this.table.find(x => x.town === B.name)!;
      ra.o++; rb.o++; ra.ag += hg; ra.yg += ag; rb.ag += ag; rb.yg += hg;
      if (hg > ag) { ra.g++; rb.m++; ra.p += LEAGUE.win; } else if (hg < ag) { rb.g++; ra.m++; rb.p += LEAGUE.win; }
      else { ra.b++; rb.b++; ra.p += LEAGUE.draw; rb.p += LEAGUE.draw; }
      return { home: A.name, away: B.name, hg, ag };
    });
    const table = sortTable(this.table, T.map(t => t.name)).map(x => ({ ...x }));
    const final = round === LEAGUE.rounds - 1;
    this.push({ type: 'lig', day, season, round: round + 1, matches, table, final });
    this.wins = { day, towns: matches.filter(m => m.hg !== m.ag).map(m => (m.hg > m.ag ? m.home : m.away)) };
    if (final) ev.push({ kind: 'ilce-lig', summary: `İlçe liginde ${season}. sezonun şampiyonu ${table[0]!.town}.` });
  }

  private jobAd(day: number, ev: IlceEvent[]): void {
    const T = ILCE_TOWNS, r = this.wx;
    const town = T[Math.floor(r() * T.length)]!;
    const jobs = [...new Set(this.port(town.id).living().map(p => p.job).filter(j => !/Çocuk|Öğrenci|Emekli/.test(j)))];
    if (!jobs.length) return;
    const job = jobs[Math.floor(r() * jobs.length)]!;
    const salary = 22_000 + 500 * Math.floor(r() * 77); // 22.000–60.000
    const hours = [40, 45, 45, 48][Math.floor(r() * 4)]!;
    const pool = T.flatMap(t => this.port(t.id).living().filter(p => (p.age ?? 30) >= 18 && (p.age ?? 30) <= 60 && p.job !== 'Çocuk').map(p => p.name));
    const k = Math.min(pool.length, 2 + Math.floor(r() * 5));
    const applicants: string[] = [];
    while (applicants.length < k) { const n = pool[Math.floor(r() * pool.length)]!; if (!applicants.includes(n)) applicants.push(n); }
    if (!applicants.length) return;
    const hired = applicants[Math.floor(r() * applicants.length)]!;
    this.push({ type: 'ilan', day, town: town.name, job, salary, hours, applicants, hired });
    this.applicants = applicants;
    this.job = { day, job };
    ev.push({ kind: 'ilce-ilan', summary: `${town.name}'ta ${job} ilanına ${applicants.length} kişi başvurdu; ${hired} işe alındı.` });
  }

  private loan(day: number, ev: IlceEvent[]): void {
    const T = ILCE_TOWNS, r = this.wx;
    const town = T[Math.floor(r() * T.length)]!;
    const adults = this.port(town.id).living().filter(p => (p.age ?? 30) >= 21 && p.job !== 'Çocuk');
    if (!adults.length) return;
    const p = adults[Math.floor(r() * adults.length)]!;
    const purpose = ['dükkân tadilatı', 'traktör', 'sera', 'araba', 'ev onarımı', 'düğün', 'okul masrafı', 'arı kovanı'][Math.floor(r() * 8)]!;
    const amount = 10_000 + 5_000 * Math.floor(r() * 39); // 10.000–200.000
    const months = COOP.months[Math.floor(r() * COOP.months.length)]!;
    const rate = COOP.rates[Math.floor(r() * COOP.rates.length)]!;
    const interest = Math.round(amount * rate / 100 * months);
    const total = amount + interest;
    const installment = Math.round(total / months * 100) / 100;
    this.push({ type: 'kredi', day, town: town.name, who: p.name, job: p.job, purpose, amount, months, rate, interest, total, installment });
    ev.push({ kind: 'ilce-kredi', summary: `${p.name} ${purpose} için kooperatiften ${amount} TL kredi aldı.` });
  }

  getLog(): readonly IlceRecord[] { return this.log; }
}
