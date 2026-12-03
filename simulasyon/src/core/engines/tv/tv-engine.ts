/**
 * Kasaba TV ve gazete arşivi (Kasaba 2.0, 2026-12-03). Her akşam bir yayın:
 *  - Günün kelimesi (Lexi): sözlükten bir kelime, türü, anlamları ve bağlamları (sahibin Doğal Çeviri sözlüğü).
 *  - Akşam bülteni (özet): günün olaylarından en önemli üçü, tek cümlelik başlıklar.
 *  - Hava durumu (Emma): yarın için yağış olasılığı ve sıcaklık (kurgu). Bazı günler istasyondan veri gelmez: tahmin
 *    UYDURULMAZ, "veri yok" denir.
 *  - Reklam arası (Maya): dükkân, ürün, spot sayısı ve spot ücreti → reklam bedeli.
 * HATA GÜNÜ: bazı yayınlarda bir sayı yanlış okunur (yağış ya da reklam ücreti); ertesi akşam düzeltme yayınlanır.
 * Doğru bilgi düzeltmedekidir. Bütün yayınlar arşive (gazete) girer: tarihle aranır, olmayan gün "arşivde yok".
 * Belirlenimci: rng çağırandan.
 */
import { AgentId, LocationId, makeLocationId } from '../../domain/types.js';
import { PhaseClock } from '../../domain/phase-clock.js';
import { EduAgent } from '../education/education-engine.js';
import { GOODS } from '../market/market-engine.js';
import { Word } from '../yarisma/yarisma-engine.js';

export const TV_LOCATION: LocationId = makeLocationId('tv');
const LOG_MAX = 3000;

/** Haber değeri (yüksek önce); listede olmayan tür bültene girmez */
export const NEWS_RANK: Readonly<Record<string, number>> = Object.freeze({
  'death-occurred': 10, 'election-concluded': 9, 'birth-occurred': 8, 'kriz-basladi': 8, 'court-verdict': 7, 'lab-rapor': 7,
  'project-delivered': 6, 'bilgi-yarismasi': 6, 'oyun-sampiyon': 6, 'turist-grubu': 5, 'av-izni': 4, 'siparis-gecikme': 3,
  'kriz-karar': 3, 'project-blocker': 3, 'complaint-filed': 2, 'math-lesson': 1, 'market-day': 1,
});

export const SHOPS = ['Bakkal Yıldız', 'Manav Deniz', 'Fırın Altın Başak', 'Kasap Ersoy', 'Kırtasiye Kalem', 'Balıkçı Mavi Ağ'];

export interface Weather { readonly rain: number; readonly min: number; readonly max: number }
export interface Ad { readonly shop: string; readonly item: string; readonly price: number; readonly spots: number; readonly spotFee: number; readonly cost: number }
export interface Correction { readonly field: 'yagis' | 'reklam'; readonly aired: string; readonly truth: string }

export type TvRecord =
  | { readonly type: 'yayin'; readonly day: number; readonly anchor: AgentId; readonly word: Word | null;
      readonly headlines: readonly string[]; readonly weather: Weather | null; readonly ad: Ad;
      /** ekranda söylenen (hata günü yanlış olabilir) */ readonly airedWeather: Weather | null; readonly airedAd: Ad;
      readonly correction: Correction | null }
  | { readonly type: 'duzeltme'; readonly day: number; readonly ofDay: number; readonly anchor: AgentId; readonly correction: Correction; readonly text: string };

export interface TvEvent { readonly kind: 'tv-yayin' | 'tv-duzeltme'; readonly summary: string; readonly agentIds: readonly AgentId[]; readonly locationId: LocationId }
export interface SerializedTvState { readonly pending: TvRecord | null; readonly log: readonly TvRecord[] }

const ANCHOR_RE = /Spiker|Muhabir|Gazeteci/;
const pick = <T>(rng: () => number, xs: readonly T[]): T => xs[Math.floor(rng() * xs.length)]!;

/** Bülten: günün olaylarından haber değeri en yüksek üçü (aynı tür bir kez), ilk cümleleri */
export function headlines(events: readonly { readonly kind: string; readonly summary: string }[], n = 3): string[] {
  const seen = new Set<string>();
  return [...events].filter(e => (NEWS_RANK[e.kind] ?? 0) > 0)
    .sort((a, b) => (NEWS_RANK[b.kind] ?? 0) - (NEWS_RANK[a.kind] ?? 0))
    .filter(e => (seen.has(e.kind) ? false : (seen.add(e.kind), true))).slice(0, n)
    .map(e => { const s = e.summary.split(/(?<=[.!?])\s/)[0]!.trim(); return /[.!?]$/.test(s) ? s : s + '.'; });
}

export class TvEngine {
  private pending: TvRecord | null = null; // düzeltilecek dünkü yayın
  private log: TvRecord[] = [];
  constructor(private readonly words: readonly Word[] = []) {}
  private push(r: TvRecord): void { this.log.push(r); if (this.log.length > LOG_MAX) this.log.splice(0, this.log.length - LOG_MAX); }

  step(params: { clock: PhaseClock; agents: readonly EduAgent[]; rng: () => number; today: () => readonly { readonly kind: string; readonly summary: string }[] }): TvEvent[] {
    const { clock, agents, rng } = params;
    if (clock.phase !== 'Evening') return [];
    const adults = agents.filter(a => a.state.isAlive && (a.age === undefined || a.age >= 18));
    if (!adults.length) return [];
    const anchors = adults.filter(a => ANCHOR_RE.test(a.profile.occupation));
    const anchor = pick(rng, anchors.length ? anchors : adults);
    const ev: TvEvent[] = [];
    // Dünkü hatanın düzeltmesi
    const p = this.pending;
    if (p && p.type === 'yayin' && p.correction) {
      const c = p.correction;
      const text = `Düzeltme: dünkü (${p.day}. gün) yayında ${c.field === 'yagis' ? 'yarın için yağış olasılığı' : `${p.ad.shop} reklam bedeli`} ` +
        `“${c.aired}” olarak verildi; doğrusu “${c.truth}”. Özür dileriz.`;
      this.push({ type: 'duzeltme', day: clock.day, ofDay: p.day, anchor: anchor.profile.agentId, correction: c, text });
      ev.push({ kind: 'tv-duzeltme', locationId: TV_LOCATION, agentIds: [anchor.profile.agentId], summary: text });
    }
    this.pending = null;
    const word = this.words.length ? pick(rng, this.words) : null;
    const weather: Weather | null = rng() < 0.06 ? null
      : { rain: Math.floor(rng() * 11) * 10, min: 2 + Math.floor(rng() * 14), max: 0 };
    const w = weather ? { ...weather, max: weather.min + 4 + Math.floor(rng() * 9) } : null;
    const g = pick(rng, GOODS);
    const spots = 2 + Math.floor(rng() * 5); const spotFee = 50 * (1 + Math.floor(rng() * 6));
    const ad: Ad = { shop: pick(rng, SHOPS), item: g.item, price: g.base, spots, spotFee, cost: spots * spotFee };
    let airedWeather = w; let airedAd = ad; let correction: Correction | null = null;
    if (rng() < 0.08) { // hata günü
      if (w && rng() < 0.5) {
        const wrong = w.rain >= 50 ? w.rain - 40 : w.rain + 40;
        airedWeather = { ...w, rain: wrong }; correction = { field: 'yagis', aired: `%${wrong}`, truth: `%${w.rain}` };
      } else {
        const wrongFee = spotFee * 10;
        airedAd = { ...ad, spotFee: wrongFee, cost: spots * wrongFee }; correction = { field: 'reklam', aired: `${spots * wrongFee} TL`, truth: `${ad.cost} TL` };
      }
    }
    const rec: TvRecord = { type: 'yayin', day: clock.day, anchor: anchor.profile.agentId, word, headlines: headlines(params.today()),
      weather: w, ad, airedWeather, airedAd, correction };
    this.push(rec);
    if (correction) this.pending = rec;
    ev.push({ kind: 'tv-yayin', locationId: TV_LOCATION, agentIds: [anchor.profile.agentId],
      summary: `Kasaba TV akşam yayını (${anchor.profile.name})` + (word ? `: günün kelimesi “${word.w}”` : '') + '.' });
    return ev;
  }

  getLog(): readonly TvRecord[] { return this.log; }
  serialize(): SerializedTvState { return JSON.parse(JSON.stringify({ pending: this.pending, log: this.log })); }
  rehydrate(s: SerializedTvState): void { const c = JSON.parse(JSON.stringify(s)) as SerializedTvState; this.pending = c.pending; this.log = [...c.log]; }
}
