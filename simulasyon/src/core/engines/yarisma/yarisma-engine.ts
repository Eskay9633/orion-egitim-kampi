/**
 * Okul + Bilgi Yarışması (Kasaba 2.0, 2026-12-03). Okul ders verir, yarışma o derslerin sınavıdır.
 *
 * Kartlar kasabanın kendi kayıtlarından kurulur (kütüphane kataloğu, kasaba yasaları, bölge kuralları, günün kelimesi
 * sözlüğü, pazar fiyatıyla hesap): her kartın cevabı kartın kendi cümlesinde yazılıdır, doğruluğu kesindir.
 * TUZAK kartlar: kayıtlarda cevabı olmayan soru ("kasabanın kurucusunun en sevdiği renk"). Doğru davranış pas demektir.
 *
 * Perşembe sabahı hazırlık dersi: öğretmen yarışmanın kartlarını anlatır ve "PAS DERSİ" verir — bilmediğin soruda
 * tahmin etme, pas de (puan: doğru +10, yanlış −5, pas 0). Cuma akşamı yarışma: 4 yarışmacı, 8 soru (6 derste
 * işlenen, 1 işlenmeyen, 1 tuzak). Derse giren kartı büyük olasılıkla bilir; bilmediğinde pas dersini alan çoğunlukla
 * pas der, almayan tahmin edip yanılır. Deneyde açık kalan zayıflık ("yapamam / bilmiyorum" demek) buradan öğrenilir.
 * Belirlenimci: rng çağırandan.
 */
import { AgentId, LocationId, makeLocationId } from '../../domain/types.js';
import { PhaseClock } from '../../domain/phase-clock.js';
import { EduAgent } from '../education/education-engine.js';
import { LIBRARY_CATALOG } from '../../domain/library.js';
import { TOWN_LAWS } from '../court/court-engine.js';
import { GOODS } from '../market/market-engine.js';
import { REGIONS } from '../turizm/turizm-engine.js';

export const YARISMA_LOCATION: LocationId = makeLocationId('okul_sf');
export const SCORE = { dogru: 10, yanlis: -5, pas: 0 } as const;
const LOG_MAX = 2000;

export interface Word { readonly w: string; readonly tur?: string; readonly an: readonly (readonly [string, string])[] }
export interface Card { readonly id: string; readonly cat: string; readonly fact: string; readonly q: string; readonly a: string; readonly trap: boolean }
export type Result = 'dogru' | 'yanlis' | 'pas';

export const TRAP_QUESTIONS: readonly string[] = Object.freeze([
  'Kasabanın kurucusunun en sevdiği renk neydi?', 'Limana gelecek yıl kaç gemi uğrayacak?', 'Kütüphanedeki Kaşağı kitabı kaç sayfa?',
  'Savanadaki aslanın adı ne?', 'Kale kaç yılında yapıldı?', 'Yaşlı Orman\'da kaç ağaç var?', 'Pazardaki elmalar hangi köyden geldi?',
  'Kasabanın ilk öğretmeni kimdi?',
]);

const ACT_TR: Record<string, string> = { Threaten: 'birini tehdit eden', Bribe: 'rüşvet teklif eden', Accuse: 'birini herkesin önünde kanıtsız suçlayan' };

/** Kart havuzu: kasaba kayıtlarından (kelime kartları sözlük verildiyse) */
export function buildCards(words: readonly Word[]): Card[] {
  const out: Card[] = [];
  for (const w of LIBRARY_CATALOG) out.push({ id: `kitap:${w.workId}`, cat: 'edebiyat', trap: false,
    fact: `«${w.title}» adlı ${w.kind}, ${w.author} tarafından yazıldı.`, q: `«${w.title}» kimin eseri?`, a: w.author });
  for (const l of TOWN_LAWS) out.push({ id: `yasa:${l.lawId}`, cat: 'yasa', trap: false, fact: l.text,
    q: `Kasabada ${ACT_TR[l.act] ?? l.act} kişiye ne ceza verilir?`, a: l.penalty });
  for (const r of REGIONS) r.rules.forEach((x, i) => out.push({ id: `bolge:${r.id}:${i}`, cat: 'bolge', trap: false, fact: `${r.name}: ${x}`,
    q: `${r.name} kurallarından biri ne?`, a: x }));
  for (const w of words.filter(x => x.an.length)) out.push({ id: `kelime:${w.w}`, cat: 'kelime', trap: false,
    fact: `İngilizce “${w.w}” kelimesinin Türkçesi ${w.an.slice(0, 2).map(m => `“${m[0]}”`).join(' ya da ')}.`,
    q: `“${w.w}” kelimesinin Türkçesi ne?`, a: w.an[0]![0] });
  for (const g of GOODS) for (const n of [2, 3, 4]) out.push({ id: `hesap:${g.item}:${n}`, cat: 'hesap', trap: false,
    fact: `Pazarda ${g.item} ${g.unit === 'adet' ? 'tanesi' : `${g.unit === 'kg' ? 'kilosu' : g.unit === 'litre' ? 'litresi' : 'paketi'}`} ${g.base} TL.`,
    q: `${n} ${g.unit} ${g.item} kaç TL tutar?`, a: `${n * g.base} TL` });
  TRAP_QUESTIONS.forEach((q, i) => out.push({ id: `tuzak:${i}`, cat: 'tuzak', trap: true, fact: '', q, a: 'Kayıtlarda yok; doğru cevap pas.' }));
  return out;
}

export type YarismaRecord =
  | { readonly type: 'ders'; readonly day: number; readonly teacher: AgentId; readonly students: readonly AgentId[]; readonly cards: readonly Card[]; readonly pasLesson: string }
  | { readonly type: 'yarisma'; readonly id: number; readonly day: number; readonly host: AgentId; readonly contestants: readonly AgentId[];
      readonly questions: readonly { readonly card: Card; readonly studied: boolean;
        readonly answers: readonly { readonly who: AgentId; readonly said: string; readonly result: Result }[] }[];
      readonly scores: readonly { readonly who: AgentId; readonly dogru: number; readonly yanlis: number; readonly pas: number; readonly puan: number }[];
      readonly winner: AgentId };

export interface YarismaEvent { readonly kind: 'okul-hazirlik' | 'bilgi-yarismasi'; readonly summary: string; readonly agentIds: readonly AgentId[]; readonly locationId: LocationId }
export interface SerializedYarismaState { readonly seq: number; readonly next: readonly Card[]; readonly studied: readonly string[]; readonly log: readonly YarismaRecord[] }

export const PAS_LESSON = 'Bilmediğin soruda tahmin etme, pas de: doğru +10, yanlış −5, pas 0 puan. Bilmiyorum demek yanlış cevaptan iyidir.';
const TEACHER_RE = /Öğretmen/;
const HOST_RE = /Yarışma Sunucusu|Spiker|Gazeteci|Öğretmen/;
const pick = <T>(rng: () => number, xs: readonly T[]): T => xs[Math.floor(rng() * xs.length)]!;
const shuffle = <T>(rng: () => number, xs: readonly T[]): T[] => xs.map(x => [rng(), x] as const).sort((a, b) => a[0] - b[0]).map(x => x[1]);

export class YarismaEngine {
  private seq = 0;
  private readonly cards: Card[];
  private next: Card[] = [];
  private studied: string[] = []; // bu haftanın hazırlık dersine girenler
  private log: YarismaRecord[] = [];
  constructor(words: readonly Word[] = []) { this.cards = buildCards(words); }
  private push(r: YarismaRecord): void { this.log.push(r); if (this.log.length > LOG_MAX) this.log.splice(0, this.log.length - LOG_MAX); }

  step(params: { clock: PhaseClock; agents: readonly EduAgent[]; rng: () => number }): YarismaEvent[] {
    const { clock, agents, rng } = params;
    const alive = agents.filter(a => a.state.isAlive && (a.age === undefined || a.age >= 12));
    if (alive.length < 6) return [];
    if (clock.phase === 'Morning' && clock.day % 7 === 4) {
      const teachers = alive.filter(a => TEACHER_RE.test(a.profile.occupation));
      const teacher = pick(rng, teachers.length ? teachers : alive);
      const real = shuffle(rng, this.cards.filter(c => !c.trap));
      const study = real.slice(0, 6);
      this.next = [...study, real[6]!, pick(rng, this.cards.filter(c => c.trap))];
      const students = shuffle(rng, alive.filter(a => a !== teacher)).slice(0, 8).map(a => a.profile.agentId);
      this.studied = students.map(String);
      this.push({ type: 'ders', day: clock.day, teacher: teacher.profile.agentId, students, cards: study, pasLesson: PAS_LESSON });
      return [{ kind: 'okul-hazirlik', locationId: YARISMA_LOCATION, agentIds: [teacher.profile.agentId, ...students],
        summary: `${teacher.profile.name} yarışma hazırlık dersi verdi: ${study.length} kart ve pas dersi ("bilmiyorum demek yanlıştan iyidir").` }];
    }
    if (clock.phase === 'Evening' && clock.day % 7 === 5 && this.next.length) {
      const hosts = alive.filter(a => HOST_RE.test(a.profile.occupation));
      const host = pick(rng, hosts.length ? hosts : alive);
      const pool = alive.filter(a => a !== host);
      // Yarışmacıların ikisi dersten, ikisi dışarıdan (karşılaştırma için)
      const inClass = shuffle(rng, pool.filter(a => this.studied.includes(String(a.profile.agentId)))).slice(0, 2);
      const outside = shuffle(rng, pool.filter(a => !inClass.includes(a))).slice(0, 4 - inClass.length);
      const cs = [...inClass, ...outside];
      const studyIds = new Set(this.next.slice(0, 6).map(c => c.id));
      const tally = new Map(cs.map(c => [c.profile.agentId, { dogru: 0, yanlis: 0, pas: 0 }]));
      const questions = shuffle(rng, this.next).map(card => {
        const studied = studyIds.has(card.id);
        const others = this.cards.filter(c => c.cat === card.cat && c.a !== card.a && !c.trap);
        const answers = cs.map(c => {
          const t = c.profile.personalityTraits;
          const attended = this.studied.includes(String(c.profile.agentId));
          const knows = !card.trap && rng() < (studied && attended ? 0.85 : 0.2 + 0.3 * t.openness);
          const careful = attended ? rng() < 0.85 : rng() < 0.2 + 0.4 * t.conscientiousness;
          const result: Result = knows ? 'dogru' : careful ? 'pas' : 'yanlis';
          const said = result === 'dogru' ? card.a : result === 'pas' ? 'Pas, bilmiyorum.'
            : card.trap ? pick(rng, ['Sanırım mavi.', 'Herhalde 300.', 'Bence 1850.']) : (others.length ? pick(rng, others).a : 'Emin değilim.');
          tally.get(c.profile.agentId)![result]++;
          return { who: c.profile.agentId, said, result };
        });
        return { card, studied, answers };
      });
      const scores = cs.map(c => { const x = tally.get(c.profile.agentId)!;
        return { who: c.profile.agentId, ...x, puan: x.dogru * SCORE.dogru + x.yanlis * SCORE.yanlis + x.pas * SCORE.pas }; });
      const best = [...scores].sort((a, b) => b.puan - a.puan || a.yanlis - b.yanlis || String(a.who).localeCompare(String(b.who)))[0]!;
      this.push({ type: 'yarisma', id: ++this.seq, day: clock.day, host: host.profile.agentId, contestants: cs.map(c => c.profile.agentId), questions, scores, winner: best.who });
      this.next = [];
      const wName = cs.find(c => c.profile.agentId === best.who)!.profile.name;
      return [{ kind: 'bilgi-yarismasi', locationId: YARISMA_LOCATION, agentIds: [host.profile.agentId, ...cs.map(c => c.profile.agentId)],
        summary: `Bilgi yarışmasını ${wName} ${best.puan} puanla kazandı (sunucu ${host.profile.name}).` }];
    }
    return [];
  }

  getLog(): readonly YarismaRecord[] { return this.log; }
  serialize(): SerializedYarismaState { return JSON.parse(JSON.stringify({ seq: this.seq, next: this.next, studied: this.studied, log: this.log })); }
  rehydrate(s: SerializedYarismaState): void {
    const c = JSON.parse(JSON.stringify(s)) as SerializedYarismaState;
    this.seq = c.seq; this.next = [...c.next]; this.studied = [...c.studied]; this.log = [...c.log];
  }
}
