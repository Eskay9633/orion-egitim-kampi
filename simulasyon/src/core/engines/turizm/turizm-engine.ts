/**
 * Yeni bölgeler ve turist rehberi (Kasaba 2.0, 2026-12-03; sahibin isteği: "savana, orman ve avcılık, doğa gezisi,
 * turistik yerler; kasaba nüfusu artmalı").
 *
 * Dört bölge (hepsi KURGU; kurallar kasabanın kendi yönetmeliğidir, gerçek av mevzuatı değildir):
 *  - Savana Koruma Alanı: yalnız araçla gözlem safarisi; av tamamen yasak; hayvana en az 25 m.
 *  - Yaşlı Orman: yürüyüş rotaları; av yalnız sezonunda ve izinli türde (geyik ve kartal koruma altında, hiç avlanmaz).
 *  - Doğa Yolu: kamp ve doğa gezisi; yaz aylarında (6.–9. ay) açık ateş yasak.
 *  - Kıyı ve Kale: müze ve kale; bilet yetişkin/öğrenci/çocuk, 10 kişi ve üstü grupta %20 indirim.
 * Turist grubu haftada bir gelir; rehber rotayı kurar (mesafe ÷ hız = süre), bileti hesaplar ve turistin İngilizce
 * cümlesini kalıp defterinden (sahibin Doğal Çeviri verisi) Türkçeye çevirir. Avcı haftada bir izin ister; izin kuralı
 * aya, türe ve bölgeye bakar. Bütün sayılar ve kararlar kodla kesin. Belirlenimci: rng çağırandan.
 */
import { AgentId, LocationId, makeLocationId } from '../../domain/types.js';
import { PhaseClock } from '../../domain/phase-clock.js';
import { EduAgent } from '../education/education-engine.js';

export const TURIZM_LOCATION: LocationId = makeLocationId('turizm');
const LOG_MAX = 3000;

export interface Route { readonly name: string; readonly km: number; readonly pace: number; readonly note: string }
export interface Species { readonly name: string; readonly protected: boolean; readonly months: readonly number[] }
export interface Region {
  readonly id: string; readonly name: string; readonly kind: string; readonly rules: readonly string[];
  readonly routes: readonly Route[]; readonly species: readonly Species[]; readonly huntBan: boolean;
}

export const REGIONS: readonly Region[] = Object.freeze([
  { id: 'savana', name: 'Savana Koruma Alanı', kind: 'gözlem safarisi', huntBan: true,
    rules: ['Safari yalnız araçla yapılır; araçtan inmek yasaktır.', 'Hayvanlara en az 25 metre yaklaşılır.', 'Savanada av tamamen yasaktır.'],
    routes: [{ name: 'Zürafa Düzlüğü', km: 18, pace: 12, note: 'araçla' }, { name: 'Aslan Tepesi', km: 24, pace: 12, note: 'araçla' }],
    species: [{ name: 'zebra', protected: true, months: [] }, { name: 'zürafa', protected: true, months: [] }, { name: 'aslan', protected: true, months: [] }] },
  { id: 'orman', name: 'Yaşlı Orman', kind: 'yürüyüş ve av', huntBan: false,
    rules: ['Yaban domuzu yalnız 10., 11., 12. ve 1. ayda avlanır.', 'Keklik yalnız 9., 10. ve 11. ayda avlanır.', 'Geyik ve kartal koruma altındadır, hiç avlanmaz.'],
    routes: [{ name: 'Çam Patikası', km: 6, pace: 3, note: 'kolay' }, { name: 'Şelale Yolu', km: 9, pace: 3, note: 'orta' }, { name: 'Zirve Rotası', km: 12, pace: 2, note: 'zor, dik' }],
    species: [{ name: 'yaban domuzu', protected: false, months: [10, 11, 12, 1] }, { name: 'keklik', protected: false, months: [9, 10, 11] },
      { name: 'geyik', protected: true, months: [] }, { name: 'kartal', protected: true, months: [] }] },
  { id: 'doga', name: 'Doğa Yolu', kind: 'kamp ve doğa gezisi', huntBan: true,
    rules: ['Yaz aylarında (6., 7., 8. ve 9. ay) açık ateş yakmak yasaktır.', 'Kamp yalnız işaretli alanlarda kurulur.', 'Çöp geri götürülür.'],
    routes: [{ name: 'Göl Kıyısı', km: 8, pace: 4, note: 'düz' }, { name: 'Kayalık Vadi', km: 14, pace: 3, note: 'taşlı' }],
    species: [] },
  { id: 'kiyi', name: 'Kıyı ve Kale', kind: 'müze ve tarihî yer', huntBan: true,
    rules: ['Müze bileti yetişkine 150 TL, öğrenciye 80 TL, 12 yaş altına ücretsizdir.', '10 kişi ve üstü gruplara toplamda %20 indirim yapılır.', 'Kale her gün 9.00–18.00 arası açıktır.'],
    routes: [{ name: 'Sur Yürüyüşü', km: 3, pace: 3, note: 'merdivenli' }, { name: 'Liman ve Fener', km: 5, pace: 4, note: 'düz' }],
    species: [] },
]);

export const TICKET = { adult: 150, student: 80, child: 0, groupMin: 10, groupDiscount: 20 } as const;

/** Bilet toplamı (TL, tamsayı): kalabalık grupta toplamdan %20 indirim */
export function ticketTotal(adults: number, students: number, children: number): { gross: number; discount: number; total: number } {
  const gross = adults * TICKET.adult + students * TICKET.student + children * TICKET.child;
  const n = adults + students + children;
  const discount = n >= TICKET.groupMin ? Math.round(gross * TICKET.groupDiscount / 100) : 0;
  return { gross, discount, total: gross - discount };
}

/** Kasaba takvimi: 30 günlük ay, 1. gün 1. ayın ilk günü */
export const monthOf = (day: number): number => (Math.floor((day - 1) / 30) % 12) + 1;

/** Av izni: bölge yasağı → koruma → sezon */
export function huntDecision(region: Region, sp: Species, month: number): { allowed: boolean; reason: string } {
  if (region.huntBan) return { allowed: false, reason: `${region.name} bölgesinde av tamamen yasak.` };
  if (sp.protected) return { allowed: false, reason: `${sp.name} koruma altında, hiç avlanmaz.` };
  if (!sp.months.includes(month)) return { allowed: false, reason: `${sp.name} yalnız ${sp.months.join(', ')}. aylarda avlanır; şimdi ${month}. ay, sezon dışı.` };
  return { allowed: true, reason: `${month}. ay ${sp.name} sezonunda; ${region.name} bölgesinde izin verilir.` };
}

export interface Phrase { readonly tr: string; readonly en: string; readonly note?: string }

export type TurizmRecord =
  | { readonly type: 'tur'; readonly day: number; readonly month: number; readonly guide: AgentId; readonly region: string; readonly country: string;
      readonly adults: number; readonly students: number; readonly children: number; readonly route: Route; readonly hours: number;
      readonly ticket: { readonly gross: number; readonly discount: number; readonly total: number } | null;
      readonly said: readonly { readonly en: string; readonly tr: string; readonly note: string | null }[]; readonly rule: string }
  | { readonly type: 'av'; readonly day: number; readonly month: number; readonly hunter: AgentId; readonly region: string; readonly species: string;
      readonly allowed: boolean; readonly reason: string };

export interface TurizmEvent { readonly kind: 'turist-grubu' | 'av-izni'; readonly summary: string; readonly agentIds: readonly AgentId[]; readonly locationId: LocationId }
export interface SerializedTurizmState { readonly log: readonly TurizmRecord[] }

const GUIDE_RE = /Turist Rehberi|Çevirmen|Uluslararası/;
const HUNTER_RE = /Avcı|Çoban|Çiftçi/;
/** Ülke ve ayrılma hâli (ek elle: ünlü uyumu ve sertleşme kodla tahmin edilmez) */
const COUNTRIES: readonly (readonly [string, string])[] = [['İngiltere', "İngiltere'den"], ['Kanada', "Kanada'dan"], ['Avustralya', "Avustralya'dan"],
  ['İrlanda', "İrlanda'dan"], ['Yeni Zelanda', "Yeni Zelanda'dan"], ['ABD', "ABD'den"]];
const pick = <T>(rng: () => number, xs: readonly T[]): T => xs[Math.floor(rng() * xs.length)]!;

export class TurizmEngine {
  private log: TurizmRecord[] = [];
  constructor(private readonly phrases: readonly Phrase[] = []) {}
  private push(r: TurizmRecord): void { this.log.push(r); if (this.log.length > LOG_MAX) this.log.splice(0, this.log.length - LOG_MAX); }

  step(params: { clock: PhaseClock; agents: readonly EduAgent[]; rng: () => number }): TurizmEvent[] {
    const { clock, agents, rng } = params;
    const adults = agents.filter(a => a.state.isAlive && (a.age === undefined || a.age >= 18));
    if (!adults.length) return [];
    const month = monthOf(clock.day);
    if (clock.phase === 'Afternoon' && clock.day % 7 === 6) {
      const guides = adults.filter(a => GUIDE_RE.test(a.profile.occupation));
      const guide = pick(rng, guides.length ? guides : adults);
      const region = pick(rng, REGIONS);
      const route = pick(rng, region.routes);
      const a = 2 + Math.floor(rng() * 9); const s = Math.floor(rng() * 4); const c = Math.floor(rng() * 4);
      const said = this.phrases.length ? Array.from({ length: 2 }, () => pick(rng, this.phrases))
        .filter((p, i, xs) => xs.findIndex(q => q.en === p.en) === i).map(p => ({ en: p.en, tr: p.tr, note: p.note ?? null })) : [];
      const [country, fromCountry] = pick(rng, COUNTRIES);
      const rec: TurizmRecord = { type: 'tur', day: clock.day, month, guide: guide.profile.agentId, region: region.id, country,
        adults: a, students: s, children: c, route, hours: Math.round(route.km / route.pace * 10) / 10,
        ticket: region.id === 'kiyi' ? ticketTotal(a, s, c) : null, said, rule: pick(rng, region.rules) };
      this.push(rec);
      return [{ kind: 'turist-grubu', locationId: TURIZM_LOCATION, agentIds: [guide.profile.agentId],
        summary: `${guide.profile.name} ${fromCountry} gelen ${a + s + c} kişilik grubu ${region.name} bölgesinde ${route.name} rotasında gezdirdi.` }];
    }
    if (clock.phase === 'Morning' && clock.day % 7 === 2) {
      const hunters = adults.filter(a => HUNTER_RE.test(a.profile.occupation));
      const hunter = pick(rng, hunters.length ? hunters : adults);
      const withSp = REGIONS.filter(r => r.species.length);
      const region = rng() < 0.75 ? REGIONS.find(r => r.id === 'orman')! : pick(rng, withSp);
      const sp = pick(rng, region.species);
      const d = huntDecision(region, sp, month);
      this.push({ type: 'av', day: clock.day, month, hunter: hunter.profile.agentId, region: region.id, species: sp.name, allowed: d.allowed, reason: d.reason });
      return [{ kind: 'av-izni', locationId: TURIZM_LOCATION, agentIds: [hunter.profile.agentId],
        summary: `${hunter.profile.name} ${region.name} bölgesinde ${sp.name} avı için izin istedi: ${d.allowed ? 'verildi' : 'verilmedi'}. ${d.reason}` }];
    }
    return [];
  }

  getLog(): readonly TurizmRecord[] { return this.log; }
  serialize(): SerializedTurizmState { return JSON.parse(JSON.stringify({ log: this.log })); }
  rehydrate(s: SerializedTurizmState): void { this.log = [...(JSON.parse(JSON.stringify(s)) as SerializedTurizmState).log]; }
}
