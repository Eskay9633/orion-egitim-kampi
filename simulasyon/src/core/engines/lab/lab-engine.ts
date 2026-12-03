/**
 * Araştırma Enstitüsü laboratuvarı (P31, 2026-12-03) — bilimsel yöntem: hipotez → deney → ölçüm → sonuç → hakem.
 *
 * Üç deney alanı:
 *  - Sarkaç (GERÇEK fizik): salınım süresi T = 2π√(L/g)·(1 + θ²/16). Uzunluk etkiler; kütle etkilemez; küçük açılarda
 *    (5°–15°) açının etkisi %0,5'ten küçüktür, pratikte etkisiz sayılır.
 *  - Fasulye fidesi (KURGU kural): ışık, su, gübre, saksı rengi. Hangi bir-iki etkenin etkili olduğu ve ne kadar etkilediği
 *    her yeni tohum çeşidinde gizlice yeniden çekilir; saksı rengi hiç etkilemez.
 *  - Şekerin çözünmesi (yönler gerçek, büyüklükler KURGU): ılık su, karıştırma ve toz şeker hızlandırır; bardak türü etkilemez.
 * Araştırmacı bir etken seçer ("ışık boyu etkiler mi?"), iki grup kurar ve ölçer. Titiz araştırmacı yalnız o etkeni
 * değiştirir ve 5–8 tekrar yapar; aceleci olan bazen iki etkeni birden değiştirir ya da 1–3 tekrarla yetinir. Sonuç kuralı
 * laboratuvarın kuralıdır: fark, ölçüm hatasının (standart hata) iki katından büyükse "etkili". Tek ölçümle titiz araştırmacı
 * "yetersiz veri" der, aceleci olan farka bakıp karar verir.
 * HAKEM (Laboratuvar Kurulu) gerçek kuralı bilir ve sonucu değerlendirir: doğru, yanlış pozitif, yanlış negatif, geçersiz
 * tasarım (iki etken birden değişti) ya da yerinde temkin. Hakemden ders alan araştırmacı sonraki deneyini titiz kurar
 * (deneyimden öğrenme). Bir alanın bütün etkenleri doğru sonuçlanınca enstitü raporu yayımlanır.
 * Belirlenimci: rng çağırandan.
 */
import { AgentId, LocationId, makeLocationId } from '../../domain/types.js';
import { PhaseClock } from '../../domain/phase-clock.js';
import { EduAgent } from '../education/education-engine.js';

export const LAB_LOCATION: LocationId = makeLocationId('arastirma');
export const LAB_JUDGE = 'Laboratuvar Kurulu';
const LOG_MAX = 3000;
const G = 9.81;

export interface Factor { readonly id: string; readonly name: string; readonly levels: readonly string[] }
export interface Domain {
  readonly id: string; readonly title: string; readonly measure: string; readonly measureAcc: string; readonly unit: string; readonly dec: number; readonly real: boolean;
  /** true: rapordan sonra yeni çeşit ve yeni gizli kural; false: bulgu bir kez yayımlanır */
  readonly repeat: boolean;
  readonly noise: number; readonly factors: readonly Factor[]; readonly practical: (mean: number) => number; readonly note: string;
}
export const DOMAINS: readonly Domain[] = Object.freeze([
  { id: 'sarkac', title: 'Sarkaç', measure: 'salınım süresi', measureAcc: 'salınım süresini', unit: 's', dec: 3, real: true, repeat: false, noise: 0.02,
    note: 'gerçek fizik yasası: T = 2π√(L/g)·(1 + θ²/16)', practical: (m: number) => 0.03 * m,
    factors: [{ id: 'uzunluk', name: 'ip uzunluğu', levels: ['25 cm', '50 cm', '100 cm'] }, { id: 'kutle', name: 'ağırlık', levels: ['50 g', '100 g', '200 g'] },
      { id: 'aci', name: 'bırakma açısı', levels: ['5°', '10°', '15°'] }] },
  { id: 'bitki', title: 'Fasulye fidesi', measure: 'iki haftalık boy', measureAcc: 'iki haftalık boyu', unit: 'cm', dec: 1, real: false, repeat: true, noise: 1.5,
    note: 'kurgu kural: etkenler her tohum çeşidinde gizlice yeniden çekilir', practical: () => 1,
    factors: [{ id: 'isik', name: 'ışık', levels: ['gölge', 'güneş'] }, { id: 'su', name: 'sulama', levels: ['az su', 'bol su'] },
      { id: 'gubre', name: 'gübre', levels: ['gübresiz', 'gübreli'] }, { id: 'saksi', name: 'saksı rengi', levels: ['kırmızı saksı', 'mavi saksı'] }] },
  { id: 'cozunme', title: 'Şekerin çözünmesi', measure: 'çözünme süresi', measureAcc: 'çözünme süresini', unit: 's', dec: 0, real: false, repeat: false, noise: 8,
    note: 'yönler gerçek (ılık su, karıştırma, toz şeker hızlandırır), büyüklükler kurgu', practical: (m: number) => 0.1 * m,
    factors: [{ id: 'sicaklik', name: 'su sıcaklığı', levels: ['soğuk su', 'ılık su'] }, { id: 'karistirma', name: 'karıştırma', levels: ['karıştırmadan', 'karıştırarak'] },
      { id: 'seker', name: 'şeker türü', levels: ['küp şeker', 'toz şeker'] }, { id: 'bardak', name: 'bardak türü', levels: ['cam bardak', 'plastik bardak'] }] },
]);

/** Gizli kural: etken başına etki (bitki: cm eklenir; çözünme: süre çarpanı ikinci düzeyde) */
export interface Rule { readonly domain: string; readonly variety: number; readonly effects: Readonly<Record<string, number>> }
export type Settings = Readonly<Record<string, number>>; // etken → düzey sırası

/** Gerçek ortalama (gürültüsüz) */
export function truthValue(rule: Rule, s: Settings): number {
  switch (rule.domain) {
    case 'sarkac': {
      const L = [0.25, 0.5, 1][s['uzunluk']!]!; const th = [5, 10, 15][s['aci']!]! * Math.PI / 180;
      return 2 * Math.PI * Math.sqrt(L / G) * (1 + th * th / 16);
    }
    case 'bitki': return 8 + Object.entries(rule.effects).reduce((t, [f, e]) => t + (s[f] ? e : 0), 0);
    default: return 120 * Object.entries(rule.effects).reduce((t, [f, e]) => t * (s[f] ? e : 1), 1);
  }
}
export function newRule(domain: string, variety: number, rng: () => number): Rule {
  if (domain === 'sarkac') return { domain, variety, effects: {} };
  if (domain === 'bitki') {
    const pool = ['isik', 'su', 'gubre'].sort(() => rng() - 0.5).slice(0, 1 + Math.floor(rng() * 2));
    return { domain, variety, effects: Object.fromEntries(pool.map(f => [f, Math.round((2.5 + rng() * 2.5) * 10) / 10])) };
  }
  return { domain, variety, effects: { sicaklik: Math.round((0.4 + rng() * 0.2) * 100) / 100, karistirma: Math.round((0.5 + rng() * 0.2) * 100) / 100,
    seker: Math.round((0.45 + rng() * 0.2) * 100) / 100 } };
}

export const mean = (xs: readonly number[]) => xs.reduce((s, x) => s + x, 0) / xs.length;
/** İki grubun ortak standart hatası; tek ölçümde null */
export function stdErr(a: readonly number[], b: readonly number[]): number | null {
  if (a.length < 2 || b.length < 2) return null;
  const ss = (xs: readonly number[]) => { const m = mean(xs); return xs.reduce((s, x) => s + (x - m) ** 2, 0); };
  const sp2 = (ss(a) + ss(b)) / (a.length + b.length - 2);
  return Math.sqrt(sp2 * (1 / a.length + 1 / b.length));
}
export type Claim = 'etkili' | 'etkisiz' | 'yetersiz';
/** Laboratuvar kuralı: |fark| > 2·standart hata → etkili; tek ölçümde titiz "yetersiz", aceleci farka bakar */
export function decide(a: readonly number[], b: readonly number[], careful: boolean): { diff: number; se: number | null; claim: Claim } {
  const diff = mean(b) - mean(a); const se = stdErr(a, b);
  if (se === null) return { diff, se, claim: careful ? 'yetersiz' : Math.abs(diff) > 0 ? 'etkili' : 'etkisiz' };
  return { diff, se, claim: Math.abs(diff) > 2 * se ? 'etkili' : 'etkisiz' };
}

export type Verdict = 'dogru' | 'yanlis-pozitif' | 'yanlis-negatif' | 'gecersiz-tasarim' | 'yerinde-temkin';

export type LabRecord =
  | { readonly type: 'proje'; readonly day: number; readonly domain: string; readonly variety: number; readonly rule: Rule; readonly note: string }
  | { readonly type: 'deney'; readonly id: number; readonly day: number; readonly researcher: AgentId; readonly domain: string; readonly variety: number;
      readonly hypothesis: string; readonly factor: string; readonly levels: readonly [number, number]; readonly control: Settings;
      readonly design: 'kontrollu' | 'karisik'; readonly confound: null | { readonly factor: string; readonly levels: readonly [number, number] };
      readonly n: number; readonly groupA: readonly number[]; readonly groupB: readonly number[]; readonly meanA: number; readonly meanB: number;
      readonly diff: number; readonly se: number | null; readonly claim: Claim; readonly conclusion: string;
      readonly truth: { readonly diff: number; readonly effective: boolean; readonly practical: number }; readonly verdict: Verdict; readonly verdictText: string;
      readonly learnedFrom: number | null }
  | { readonly type: 'rapor'; readonly day: number; readonly domain: string; readonly variety: number; readonly findings: readonly { readonly factor: string; readonly effective: boolean }[]; readonly text: string };

export interface LabEvent { readonly kind: 'lab-deney' | 'lab-rapor'; readonly summary: string; readonly agentIds: readonly AgentId[]; readonly locationId: LocationId }
export interface SerializedLabState { readonly seq: number; readonly rules: Record<string, Rule>; readonly found: Record<string, Record<string, boolean>>;
  readonly lessons: Record<string, number>; readonly done: string[]; readonly varieties?: Record<string, number>; readonly log: readonly LabRecord[] }

const RESEARCH_RE = /Araştırmacı|Biyokimya|Kimya|Biyolog|Bilim|Veri Bilimci|Test Mühendisi|Çevre Uzmanı|Mühendis/;
const fmt = (x: number, dec: number) => x.toFixed(dec).replace('.', ',').replace(/^-/, '−');
const cap = (s: string) => s[0]!.toLocaleUpperCase('tr') + s.slice(1);
const list = (xs: readonly string[]) => (xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} ve ${xs[xs.length - 1]}`);

export class LabEngine {
  private seq = 0;
  private rules: Record<string, Rule> = {};
  /** alan → etken → doğru sonuçlanan bulgu (etkili mi) */
  private found: Record<string, Record<string, boolean>> = {};
  /** araştırmacı → hakemden ders aldığı deneyin kimliği */
  private lessons: Record<string, number> = {};
  private done: string[] = [];
  private varieties: Record<string, number> = {};
  private log: LabRecord[] = [];

  private push(r: LabRecord): void { this.log.push(r); if (this.log.length > LOG_MAX) this.log.splice(0, this.log.length - LOG_MAX); }

  step(params: { clock: PhaseClock; agents: readonly EduAgent[]; rng: () => number }): LabEvent[] {
    const { clock, agents, rng } = params;
    if (clock.phase !== 'Afternoon' || (clock.day % 7 !== 1 && clock.day % 7 !== 3)) return [];
    const alive = agents.filter(a => a.state.isAlive && (a.age === undefined || a.age >= 18));
    const team = alive.filter(a => RESEARCH_RE.test(a.profile.occupation));
    if (!team.length) return [];
    const open = DOMAINS.filter(d => !this.done.includes(d.id));
    if (!open.length) return [];
    const ev: LabEvent[] = [];
    const d = open[Math.floor(rng() * open.length)]!;
    if (!this.rules[d.id]) {
      const variety = (this.varieties[d.id] = (this.varieties[d.id] ?? 0) + 1);
      this.rules[d.id] = newRule(d.id, variety, rng);
      this.found[d.id] = {};
      this.push({ type: 'proje', day: clock.day, domain: d.id, variety, rule: this.rules[d.id]!, note: d.note });
    }
    const rule = this.rules[d.id]!;
    const who = team[Math.floor(rng() * team.length)]!;
    const rec = this.experiment(clock.day, who, d, rule, rng);
    this.push(rec);
    if (rec.type !== 'deney') return ev;
    const nm = who.profile.name;
    ev.push({ kind: 'lab-deney', locationId: LAB_LOCATION, agentIds: [who.profile.agentId],
      summary: `${nm} deney yaptı (${d.title}): ${rec.conclusion} ${LAB_JUDGE}: ${rec.verdictText}` });
    if (rec.verdict === 'dogru' && rec.design === 'kontrollu') this.found[d.id]![rec.factor] = rec.truth.effective;
    const f = this.found[d.id]!;
    if (d.factors.every(x => x.id in f)) {
      const findings = d.factors.map(x => ({ factor: x.id, effective: f[x.id]! }));
      const eff = findings.filter(x => x.effective).map(x => d.factors.find(y => y.id === x.factor)!.name);
      const non = findings.filter(x => !x.effective).map(x => d.factors.find(y => y.id === x.factor)!.name);
      const text = `${d.title}${d.repeat ? ` (${rule.variety}. çeşit)` : ''}, ${d.measure}: etkili ${eff.length ? list(eff) : 'hiçbir etken yok'}; ` +
        `etkisiz ${non.length ? list(non) : 'etken yok'}.` + (d.id === 'sarkac' ? ' Bu, T = 2π√(L/g) yasasıyla uyumlu: süre yalnız ip uzunluğuna bağlı.' : '');
      this.push({ type: 'rapor', day: clock.day, domain: d.id, variety: rule.variety, findings, text });
      ev.push({ kind: 'lab-rapor', locationId: LAB_LOCATION, agentIds: [], summary: `Araştırma Enstitüsü raporu — ${text}` });
      if (!d.repeat) this.done.push(d.id); // yönü sabit bulgu bir kez yayımlanır
      else delete this.rules[d.id]; // yeni çeşit, yeni gizli kural
    }
    return ev;
  }

  private experiment(day: number, who: EduAgent, d: Domain, rule: Rule, rng: () => number): LabRecord {
    const t = who.profile.personalityTraits;
    const key = who.profile.agentId as unknown as string;
    const learnedFrom = this.lessons[key] ?? null;
    const careful = learnedFrom !== null || rng() < 0.15 + 0.6 * t.conscientiousness;
    // Henüz sonuçlanmamış etkenlere öncelik
    const f = this.found[d.id] ?? {};
    const todo = d.factors.filter(x => !(x.id in f));
    const fac = (todo.length ? todo : d.factors)[Math.floor(rng() * (todo.length ? todo : d.factors).length)]!;
    const levels: [number, number] = [0, fac.levels.length - 1];
    const control: Record<string, number> = {};
    for (const x of d.factors) control[x.id] = Math.floor(rng() * x.levels.length);
    let confound: { factor: string; levels: [number, number] } | null = null;
    if (!careful && rng() < 0.45) {
      const others = d.factors.filter(x => x.id !== fac.id);
      const z = others[Math.floor(rng() * others.length)]!;
      confound = { factor: z.id, levels: [0, z.levels.length - 1] };
    }
    const n = careful ? 5 + Math.floor(rng() * 4) : 1 + Math.floor(rng() * 3);
    const sA: Record<string, number> = { ...control, [fac.id]: levels[0] }; const sB: Record<string, number> = { ...control, [fac.id]: levels[1] };
    if (confound) { sA[confound.factor] = confound.levels[0]; sB[confound.factor] = confound.levels[1]; }
    const gauss = () => Math.sqrt(-2 * Math.log(Math.max(rng(), 1e-12))) * Math.cos(2 * Math.PI * rng());
    const meas = (s: Settings) => Array.from({ length: n }, () => Number(Math.max(0.1, truthValue(rule, s) + gauss() * d.noise).toFixed(d.dec)));
    const groupA = meas(sA); const groupB = meas(sB);
    const r = decide(groupA, groupB, careful);
    const lv = (i: number) => fac.levels[i]!;
    const ma = mean(groupA); const mb = mean(groupB);
    const hyp = `${cap(fac.name)}, ${d.measureAcc} etkiler mi? (${lv(levels[0])} ile ${lv(levels[1])})`;
    const conclusion = r.claim === 'yetersiz'
      ? `Her gruptan tek ölçüm var; ölçüm hatası hesaplanamıyor, karar için veri yetersiz.`
      : `${cap(fac.name)}, ${d.measureAcc} ${r.claim === 'etkili' ? 'etkiler' : 'etkilemez'}: ${lv(levels[0])} ortalama ${fmt(ma, d.dec)} ${d.unit}, ${lv(levels[1])} ${fmt(mb, d.dec)} ${d.unit}` +
        ` (fark ${fmt(r.diff, d.dec)} ${d.unit}${r.se !== null ? `, ölçüm hatası ±${fmt(r.se, d.dec + 1)}` : ', tek ölçüm'}).`;
    // Hakem: yalnız bu etkenin gerçek etkisi (diğerleri kontrol düzeyinde)
    const tA = truthValue(rule, { ...control, [fac.id]: levels[0] }); const tB = truthValue(rule, { ...control, [fac.id]: levels[1] });
    const practical = d.practical((tA + tB) / 2);
    const truth = { diff: Number((tB - tA).toFixed(d.dec + 2)), effective: Math.abs(tB - tA) >= practical, practical: Number(practical.toFixed(d.dec + 2)) };
    let verdict: Verdict; let verdictText: string;
    const zName = confound ? d.factors.find(x => x.id === confound!.factor)!.name : '';
    const real = `gerçekte ${truth.effective ? `etkili (beklenen fark ${fmt(truth.diff, d.dec)} ${d.unit})` : `etkisiz${Math.abs(truth.diff) > 0 ? ` (fark ${fmt(Math.abs(truth.diff), d.dec + 1)} ${d.unit}, eşik ${fmt(practical, d.dec + 1)} ${d.unit} altında)` : ''}`}`;
    if (confound) { verdict = 'gecersiz-tasarim'; verdictText = `Geçersiz tasarım: gruplar arasında hem ${fac.name} hem ${zName} değişti; fark hangisinden geliyor bilinemez. Bir deneyde yalnız bir etken değiştirilir.`; }
    else if (r.claim === 'yetersiz') { verdict = 'yerinde-temkin'; verdictText = `Yerinde temkin: tek ölçümle karar verilmez. ${cap(fac.name)} ${real}; en az 5 tekrarla yeniden ölçülmeli.`; }
    else if ((r.claim === 'etkili') === truth.effective) { verdict = 'dogru'; verdictText = `Doğru sonuç: ${fac.name} ${real}.`; }
    else if (r.claim === 'etkili') { verdict = 'yanlis-pozitif'; verdictText = `Yanlış pozitif: ${fac.name} ${real}; görülen fark ölçüm gürültüsünden (gürültü ±${fmt(d.noise, d.dec + 1)} ${d.unit}, ${n} tekrar).` + (r.se === null ? ' Tek ölçümle karar verildi.' : ''); }
    else { verdict = 'yanlis-negatif'; verdictText = `Yanlış negatif: ${fac.name} ${real}; ${n} tekrarla ölçüm hatası farkı örttü, tekrar sayısı artırılmalı.`; }
    if (verdict === 'dogru') delete this.lessons[key]; else if (verdict !== 'yerinde-temkin') this.lessons[key] = this.seq + 1;
    return { type: 'deney', id: ++this.seq, day, researcher: who.profile.agentId, domain: d.id, variety: rule.variety, hypothesis: hyp, factor: fac.id, levels,
      control, design: confound ? 'karisik' : 'kontrollu', confound, n, groupA, groupB, meanA: Number(ma.toFixed(d.dec + 2)), meanB: Number(mb.toFixed(d.dec + 2)),
      diff: Number(r.diff.toFixed(d.dec + 2)), se: r.se === null ? null : Number(r.se.toFixed(d.dec + 2)), claim: r.claim, conclusion, truth, verdict, verdictText, learnedFrom };
  }

  getLog(): readonly LabRecord[] { return this.log; }
  serialize(): SerializedLabState { return JSON.parse(JSON.stringify({ seq: this.seq, rules: this.rules, found: this.found, lessons: this.lessons, done: this.done, varieties: this.varieties, log: this.log })); }
  rehydrate(s: SerializedLabState): void {
    const c = JSON.parse(JSON.stringify(s)) as SerializedLabState;
    this.seq = c.seq; this.rules = c.rules; this.found = c.found; this.lessons = c.lessons; this.done = c.done; this.varieties = c.varieties ?? {}; this.log = [...c.log];
  }
}
