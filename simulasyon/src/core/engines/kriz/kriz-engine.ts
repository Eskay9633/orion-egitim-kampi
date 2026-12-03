/**
 * Kriz Masası (P30, 2026-12-03) — sınırlı kaynakla öncelik belirleme. Orion'un plan becerisi için deneyim verisi.
 *
 * Ara sıra kasabada kriz çıkar (elektrik kesintisi, su kıtlığı, sel, grip salgını). Kriz Merkezi'nde masa toplanır:
 *  1. DAĞITIM: yetmeyen kaynak (jeneratör, tanker, kurtarma ekibi, aşı kutusu) yerlere paylaştırılır. Her yerin bir
 *     önem derecesi (hayati > kritik > önemli > konfor), ihtiyacı (birim) ve etkilenen kişi sayısı vardır; bir yer ya
 *     tam ihtiyacıyla karşılanır ya hiç. Ölçü SIRALIDIR (önce can): önce hayati kişi sayısı, eşitse kritik, sonra önemli,
 *     sonra konfor. En iyi plan kodla KESİN bulunur (bütün alt kümeler denenir; en çok 8 yer).
 *  2. SIRA (bazı krizlerde): tek ekip işleri sırayla yapar; her işin süresi ve son saati var. Son saatinden önce biten iş
 *     kurtarılmış sayılır; ölçü yine sıralı. En iyi sıra bütün sıralamalar denenerek bulunur (en çok 6 iş).
 * Uzmanlar kendi kurallarıyla plan önerir (en acil önce, en kalabalık önce, en çok yer, oran; sırada: en erken son saat,
 * en kısa iş). Koordinatör önerileri ölçüyle karşılaştırıp en iyisini seçer; HAKEM en iyi planı bilir ve seçilenin eksiğini
 * gerekçesiyle yazar. Ertesi sabah değerlendirme: karşılanmayan yerlerin bedeli ve hangi kuralın bu kasabada kaç krizde en
 * iyi çıktığı (deneyimden öğrenme). Belirlenimci: rng çağırandan.
 */
import { AgentId, LocationId, makeLocationId } from '../../domain/types.js';
import { PhaseClock } from '../../domain/phase-clock.js';
import { EduAgent } from '../education/education-engine.js';

export const KRIZ_LOCATION: LocationId = makeLocationId('kriz');
const LOG_MAX = 3000;

export type Level = 'hayati' | 'kritik' | 'önemli' | 'konfor';
export const LEVELS: readonly Level[] = ['hayati', 'kritik', 'önemli', 'konfor'];
export interface Site { readonly name: string; readonly level: Level; readonly need: number; readonly people: number }
export interface Job { readonly name: string; readonly level: Level; readonly hours: number; readonly due: number; readonly people: number }
/** Sıralı ölçü: [hayati, kritik, önemli, konfor] kişi sayıları */
export type Score = readonly [number, number, number, number];

interface SiteSpec { readonly name: string; readonly level: Level; readonly people: readonly [number, number]; readonly need: readonly [number, number] }
interface CrisisType {
  readonly id: string; readonly title: string; readonly unit: string; readonly units: string; readonly sites: readonly SiteSpec[];
  readonly team?: string; readonly jobs?: readonly (Omit<Job, 'people' | 'hours' | 'due'> & { people: readonly [number, number]; hours: readonly [number, number] })[];
  readonly harm: Readonly<Record<Level, string>>;
}

export const CRISES: readonly CrisisType[] = Object.freeze([
  { id: 'elektrik', title: 'Elektrik kesintisi', unit: 'jeneratör', units: 'jeneratör', team: 'arıza ekibi',
    sites: [
      { name: 'Sağlık Ocağı', level: 'hayati', people: [20, 60], need: [2, 4] }, { name: 'Huzurevi', level: 'hayati', people: [15, 40], need: [1, 3] },
      { name: 'Eczane soğuk dolabı', level: 'hayati', people: [10, 30], need: [1, 2] }, { name: 'Su pompası istasyonu', level: 'kritik', people: [300, 900], need: [2, 4] },
      { name: 'Belediye kriz odası', level: 'kritik', people: [100, 300], need: [1, 2] }, { name: 'Fırın', level: 'önemli', people: [150, 500], need: [1, 3] },
      { name: 'Pazar soğuk hava deposu', level: 'önemli', people: [100, 400], need: [1, 3] }, { name: 'Okul', level: 'önemli', people: [120, 300], need: [2, 4] },
      { name: 'Kütüphane', level: 'konfor', people: [30, 120], need: [1, 2] }, { name: 'Çay ocağı', level: 'konfor', people: [20, 80], need: [1, 2] },
    ],
    jobs: [
      { name: 'Trafo onarımı', level: 'kritik', people: [400, 900], hours: [3, 5] }, { name: 'Hastane hattı', level: 'hayati', people: [20, 60], hours: [1, 3] },
      { name: 'Sokak lambaları', level: 'önemli', people: [100, 300], hours: [1, 2] }, { name: 'Liman vinci', level: 'önemli', people: [50, 150], hours: [2, 3] },
      { name: 'Huzurevi asansörü', level: 'hayati', people: [10, 30], hours: [1, 2] }, { name: 'Park aydınlatması', level: 'konfor', people: [30, 100], hours: [1, 2] },
    ],
    harm: { hayati: 'hastalar ve yaşlılar başka binaya taşındı', kritik: 'hizmet durdu', önemli: 'iş aksadı', konfor: 'kapalı kaldı' } },
  { id: 'su', title: 'Su kıtlığı', unit: 'tanker', units: 'tanker',
    sites: [
      { name: 'Sağlık Ocağı', level: 'hayati', people: [20, 60], need: [1, 3] }, { name: 'Huzurevi', level: 'hayati', people: [15, 40], need: [1, 3] },
      { name: 'Mahalle çeşmeleri', level: 'kritik', people: [400, 1200], need: [3, 4] }, { name: 'Çiftlik hayvanları', level: 'kritik', people: [60, 200], need: [1, 3] },
      { name: 'Fırın', level: 'önemli', people: [150, 500], need: [1, 2] }, { name: 'Okul', level: 'önemli', people: [120, 300], need: [1, 3] },
      { name: 'Hamam', level: 'konfor', people: [40, 150], need: [2, 3] }, { name: 'Park sulaması', level: 'konfor', people: [50, 200], need: [1, 3] },
    ],
    harm: { hayati: 'hastalar başka kasabaya sevk edildi', kritik: 'susuz kaldı', önemli: 'iş aksadı', konfor: 'kapalı kaldı' } },
  { id: 'sel', title: 'Sel baskını', unit: 'kurtarma ekibi', units: 'kurtarma ekibi', team: 'iş makinesi ekibi',
    sites: [
      { name: 'Su basan evler', level: 'hayati', people: [8, 30], need: [2, 4] }, { name: 'Okul tahliyesi', level: 'hayati', people: [60, 200], need: [2, 4] },
      { name: 'Köprü başı', level: 'kritik', people: [200, 600], need: [1, 3] }, { name: 'Ana yol', level: 'kritik', people: [300, 800], need: [2, 3] },
      { name: 'Ahırlar', level: 'önemli', people: [30, 120], need: [1, 2] }, { name: 'Çarşı dükkânları', level: 'önemli', people: [100, 300], need: [1, 3] },
      { name: 'Bodrum katları', level: 'önemli', people: [40, 150], need: [1, 3] }, { name: 'Spor sahası', level: 'konfor', people: [50, 150], need: [1, 2] },
    ],
    jobs: [
      { name: 'Dere yatağı açma', level: 'kritik', people: [300, 800], hours: [3, 5] }, { name: 'Mahsur araç', level: 'hayati', people: [2, 6], hours: [1, 2] },
      { name: 'Köprü desteği', level: 'kritik', people: [200, 500], hours: [2, 4] }, { name: 'Çamur temizliği', level: 'önemli', people: [80, 250], hours: [2, 3] },
      { name: 'Ahır duvarı', level: 'önemli', people: [20, 80], hours: [1, 2] }, { name: 'Park yolu', level: 'konfor', people: [30, 100], hours: [1, 2] },
    ],
    harm: { hayati: 'insanlar saatlerce mahsur kaldı', kritik: 'kasabanın yolu kesildi', önemli: 'mallar ve hayvanlar zarar gördü', konfor: 'kullanılamadı' } },
  { id: 'salgin', title: 'Grip salgını', unit: 'aşı kutusu', units: 'aşı kutusu',
    sites: [
      { name: 'Huzurevi sakinleri', level: 'hayati', people: [15, 40], need: [1, 2] }, { name: 'Sağlık çalışanları', level: 'hayati', people: [10, 30], need: [1, 2] },
      { name: 'Kronik hastalar', level: 'hayati', people: [30, 90], need: [2, 4] }, { name: 'Öğretmenler', level: 'kritik', people: [20, 50], need: [1, 2] },
      { name: 'Okul çocukları', level: 'kritik', people: [150, 400], need: [3, 4] }, { name: 'Esnaf', level: 'önemli', people: [80, 250], need: [2, 4] },
      { name: 'Liman işçileri', level: 'önemli', people: [60, 200], need: [2, 3] }, { name: 'Genç yetişkinler', level: 'konfor', people: [100, 300], need: [2, 4] },
    ],
    harm: { hayati: 'hastaneye yatış arttı', kritik: 'hastalık yayıldı, okul ve ders aksadı', önemli: 'iş aksadı', konfor: 'hastalık yayıldı' } },
]);

// ---------------------------------------------------------------- saf hesaplar (test edilir)

export const scoreOf = (items: readonly { level: Level; people: number }[]): Score => {
  const s = [0, 0, 0, 0];
  for (const x of items) s[LEVELS.indexOf(x.level)] += x.people;
  return s as unknown as Score;
};
/** Sıralı karşılaştırma: a daha iyiyse pozitif */
export const cmpScore = (a: Score, b: Score) => (a[0] - b[0]) || (a[1] - b[1]) || (a[2] - b[2]) || (a[3] - b[3]);

/** En iyi dağıtım: bütün alt kümeler; eşitlikte daha az kaynak harcayan, sonra adı sözlükte önce gelen kümeler */
export function bestAllocation(sites: readonly Site[], capacity: number): { pick: number[]; score: Score; used: number } {
  let best = { pick: [] as number[], score: [0, 0, 0, 0] as Score, used: 0 };
  for (let mask = 0; mask < 1 << sites.length; mask++) {
    const pick = sites.map((_, i) => i).filter(i => mask & (1 << i));
    const used = pick.reduce((s, i) => s + sites[i]!.need, 0);
    if (used > capacity) continue;
    const score = scoreOf(pick.map(i => sites[i]!));
    const c = cmpScore(score, best.score);
    if (c > 0 || (c === 0 && used < best.used)) best = { pick, score, used };
  }
  return best;
}

export type AllocRule = 'aciliyet' | 'kalabalik' | 'cok-yer' | 'oran';
export const ALLOC_RULES: Readonly<Record<AllocRule, string>> = {
  aciliyet: 'en acil önce (önem derecesi, sonra kişi sayısı)',
  kalabalik: 'en kalabalık önce (önem derecesine bakmadan)',
  'cok-yer': 'en çok yere yetişsin (en az ihtiyaç önce)',
  oran: 'önem derecesi içinde birim başına en çok kişi',
};
/** Açgözlü kural: sıraya diz, sığanı al */
export function greedyAllocation(sites: readonly Site[], capacity: number, rule: AllocRule): number[] {
  const idx = sites.map((_, i) => i);
  const lv = (i: number) => LEVELS.indexOf(sites[i]!.level);
  const key: Record<AllocRule, (a: number, b: number) => number> = {
    aciliyet: (a, b) => lv(a) - lv(b) || sites[b]!.people - sites[a]!.people,
    kalabalik: (a, b) => sites[b]!.people - sites[a]!.people,
    'cok-yer': (a, b) => sites[a]!.need - sites[b]!.need || lv(a) - lv(b),
    oran: (a, b) => lv(a) - lv(b) || sites[b]!.people / sites[b]!.need - sites[a]!.people / sites[a]!.need,
  };
  idx.sort((a, b) => key[rule](a, b) || a - b);
  const pick: number[] = []; let left = capacity;
  for (const i of idx) if (sites[i]!.need <= left) { pick.push(i); left -= sites[i]!.need; }
  return pick.sort((a, b) => a - b);
}

/** Sırayı uygula: hangi işler son saatinden önce bitti */
export function runOrder(jobs: readonly Job[], order: readonly number[]): { done: number[]; finish: number[] } {
  let t = 0; const done: number[] = []; const finish: number[] = [];
  for (const i of order) { t += jobs[i]!.hours; finish.push(t); if (t <= jobs[i]!.due) done.push(i); }
  return { done, finish };
}
function permutations(n: number): number[][] {
  if (n === 0) return [[]];
  return permutations(n - 1).flatMap(p => Array.from({ length: n }, (_, k) => [...p.slice(0, k), n - 1, ...p.slice(k)]));
}
/** En iyi sıra: bütün sıralamalar; eşitlikte toplam bitiş süresi az olan, sonra sözlük sırası */
export function bestOrder(jobs: readonly Job[]): { order: number[]; score: Score } {
  let best = { order: jobs.map((_, i) => i), score: [-1, 0, 0, 0] as Score, total: Infinity };
  for (const order of permutations(jobs.length).sort((a, b) => a.join().localeCompare(b.join()))) {
    const r = runOrder(jobs, order);
    const score = scoreOf(r.done.map(i => jobs[i]!));
    const total = r.finish.reduce((s, x) => s + x, 0);
    const c = cmpScore(score, best.score);
    if (c > 0 || (c === 0 && total < best.total)) best = { order, score, total };
  }
  return { order: best.order, score: best.score };
}
export type OrderRule = 'son-saat' | 'kisa-is' | 'aciliyet';
export const ORDER_RULES: Readonly<Record<OrderRule, string>> = {
  'son-saat': 'son saati en erken olan önce',
  'kisa-is': 'en kısa iş önce',
  aciliyet: 'önem derecesi yüksek olan önce',
};
export function ruleOrder(jobs: readonly Job[], rule: OrderRule): number[] {
  const lv = (i: number) => LEVELS.indexOf(jobs[i]!.level);
  const key: Record<OrderRule, (a: number, b: number) => number> = {
    'son-saat': (a, b) => jobs[a]!.due - jobs[b]!.due || lv(a) - lv(b),
    'kisa-is': (a, b) => jobs[a]!.hours - jobs[b]!.hours || lv(a) - lv(b),
    aciliyet: (a, b) => lv(a) - lv(b) || jobs[a]!.due - jobs[b]!.due,
  };
  return jobs.map((_, i) => i).sort((a, b) => key[rule](a, b) || a - b);
}

const capFirst = (s: string) => s[0]!.toLocaleUpperCase('tr') + s.slice(1);
export const scoreText = (s: Score) => LEVELS.map((l, i) => `${l} ${s[i]}`).join(', ');
/** İki skor arasındaki farkı insan diliyle: ilk ayrışan derece belirleyicidir */
export function whyBetter(best: Score, got: Score): string {
  const i = [0, 1, 2, 3].find(k => best[k] !== got[k]);
  if (i === undefined) return 'iki plan aynı ölçüde';
  const l = LEVELS[i]!;
  return `ilk ayrışan derece "${l}": en iyi plan ${best[i]} kişiye ulaşıyor, bu plan ${got[i]}` + (i > 0 ? ` (daha yüksek derecelerde ikisi eşit)` : '');
}

// ---------------------------------------------------------------- motor

export interface Proposal { readonly expert: AgentId; readonly rule: string; readonly ruleText: string; readonly plan: readonly string[]; readonly score: Score }
export type KrizRecord =
  | { readonly type: 'karar'; readonly id: number; readonly day: number; readonly crisis: string; readonly title: string; readonly coordinator: AgentId;
      readonly dagitim: { readonly unit: string; readonly capacity: number; readonly sites: readonly Site[]; readonly proposals: readonly Proposal[];
        readonly chosen: number; readonly chosenBy: 'olcu' | 'ikna'; readonly best: readonly string[]; readonly bestScore: Score; readonly bestUsed: number; readonly optimal: boolean; readonly verdict: string };
      readonly sira: null | { readonly team: string; readonly jobs: readonly Job[]; readonly proposals: readonly Proposal[]; readonly chosen: number;
        readonly best: readonly string[]; readonly bestScore: Score; readonly optimal: boolean; readonly verdict: string } }
  | { readonly type: 'degerlendirme'; readonly id: number; readonly day: number; readonly crisis: string; readonly coordinator: AgentId;
      readonly unserved: readonly { readonly name: string; readonly level: Level; readonly people: number; readonly harm: string }[];
      readonly late: readonly { readonly name: string; readonly level: Level; readonly finish: number; readonly due: number }[];
      readonly lessons: readonly string[]; readonly ruleRecord: Readonly<Record<string, readonly [number, number]>> };

export interface KrizEvent { readonly kind: 'kriz-basladi' | 'kriz-karar' | 'kriz-degerlendirme'; readonly summary: string; readonly agentIds: readonly AgentId[]; readonly locationId: LocationId }
export interface SerializedKrizState { readonly nextDay: number; readonly seq: number; readonly pending: KrizRecord | null; readonly record: Record<string, [number, number]>; readonly log: readonly KrizRecord[] }

const COORD_JOBS = ['Belediye Başkanı', 'Sivil Savunma Uzmanı', 'Güvenlik Analisti', 'İstihbarat Direktörü', 'Uluslararası İlişkiler'];
const EXPERT_RE = /Sağlık|Hemşire|Doktor|Mühendis|Enerji|Lojistik|Sivil Savunma|Güvenlik|Nakliye|İnşaat|Çevre|Veteriner|Analist/;
const ri = (rng: () => number, [a, b]: readonly [number, number]) => a + Math.floor(rng() * (b - a + 1));

export class KrizEngine {
  private nextDay = 6;
  private seq = 0;
  private pending: KrizRecord | null = null;
  /** kural → [en iyi çıktığı kriz, denendiği kriz] (bu kasabanın deneyimi) */
  private record: Record<string, [number, number]> = {};
  private log: KrizRecord[] = [];

  private push(r: KrizRecord): void { this.log.push(r); if (this.log.length > LOG_MAX) this.log.splice(0, this.log.length - LOG_MAX); }

  step(params: { clock: PhaseClock; agents: readonly EduAgent[]; rng: () => number }): KrizEvent[] {
    const { clock, agents, rng } = params;
    if (clock.phase !== 'Morning') return [];
    const alive = agents.filter(a => a.state.isAlive && (a.age === undefined || a.age >= 18));
    const name = (id: AgentId) => alive.find(a => a.profile.agentId === id)?.profile.name ?? 'koordinatör';
    const ev: KrizEvent[] = [];
    if (this.pending && this.pending.type === 'karar' && clock.day > this.pending.day) {
      const d = this.evaluate(this.pending, clock.day);
      this.push(d); this.pending = null;
      ev.push({ kind: 'kriz-degerlendirme', locationId: KRIZ_LOCATION, agentIds: [d.coordinator],
        summary: `Kriz değerlendirmesi: ${d.unserved.length ? `${d.unserved.length} yer karşılanamadı (${d.unserved.map(u => u.name).join(', ')})` : 'bütün yerler karşılandı'}. ${d.lessons[0] ?? ''}`.trim() });
    }
    if (clock.day < this.nextDay) return ev;
    this.nextDay = clock.day + 8 + Math.floor(rng() * 8);
    // Masayı nöbetçi yönetir: Kriz Merkezi'nden biri (kriz başına değişir)
    const coords = alive.filter(a => COORD_JOBS.includes(a.profile.occupation));
    const coord = coords.length ? coords[Math.floor(rng() * coords.length)]! : alive[0];
    const pool = alive.filter(a => EXPERT_RE.test(a.profile.occupation) && a !== coord);
    if (!coord || pool.length < 3) return ev;
    const experts = [...pool].sort(() => rng() - 0.5).slice(0, 3);
    const k = this.crisis(clock.day, coord, experts, rng);
    this.push(k); this.pending = k;
    if (k.type !== 'karar') return ev;
    const ids = [coord.profile.agentId, ...experts.map(e => e.profile.agentId)];
    ev.push({ kind: 'kriz-basladi', locationId: KRIZ_LOCATION, agentIds: ids,
      summary: `${k.title}: ${k.dagitim.sites.length} yer ${k.dagitim.sites.reduce((s, x) => s + x.need, 0)} ${k.dagitim.unit} istiyor, elde ${k.dagitim.capacity} var. Kriz masası toplandı.` });
    const ch = k.dagitim.proposals[k.dagitim.chosen]!;
    ev.push({ kind: 'kriz-karar', locationId: KRIZ_LOCATION, agentIds: ids,
      summary: `${name(coord.profile.agentId)}, ${k.dagitim.chosenBy === 'olcu' ? 'önerileri ölçüyle karşılaştırıp ' : ''}${name(ch.expert)} adlı uzmanın planını seçti (${ch.ruleText}). ${k.dagitim.optimal ? 'Hakem: en iyi plan.' : `Hakem: daha iyisi vardı — ${k.dagitim.verdict}`}` });
    return ev;
  }

  private crisis(day: number, coord: EduAgent, experts: readonly EduAgent[], rng: () => number): KrizRecord {
    const t = CRISES[Math.floor(rng() * CRISES.length)]!;
    const n = 6 + Math.floor(rng() * 3);
    const specs = [...t.sites].sort(() => rng() - 0.5).slice(0, Math.min(n, t.sites.length));
    const sites: Site[] = specs.map(s => ({ name: s.name, level: s.level, need: ri(rng, s.need), people: ri(rng, s.people) }));
    const total = sites.reduce((s, x) => s + x.need, 0);
    const capacity = Math.max(2, Math.round(total * (0.35 + rng() * 0.2)));
    // Uzman kural seçimi kişiliğe bağlı: titiz → aciliyet/oran, açık → oran/çok yer, düşük titizlik → kalabalık
    const pickRule = (e: EduAgent, used: Set<string>): AllocRule => {
      const c = e.profile.personalityTraits.conscientiousness; const o = e.profile.personalityTraits.openness;
      const pref: AllocRule[] = c > 0.6 ? (o > 0.5 ? ['oran', 'aciliyet'] : ['aciliyet', 'oran']) : o > 0.6 ? ['cok-yer', 'oran'] : ['kalabalik', 'aciliyet'];
      // Kişilik eğilimi belirler ama mutlak değildir: uzman bazen o günkü sezgisine göre başka kurala yaslanır.
      const rules: AllocRule[] = ['aciliyet', 'oran', 'cok-yer', 'kalabalik'];
      if (rng() < 0.4) pref.unshift(rules[Math.floor(rng() * rules.length)]!);
      const all: AllocRule[] = [...pref, ...rules];
      return all.find(r => !used.has(r)) ?? pref[0]!;
    };
    const used = new Set<string>();
    const proposals: Proposal[] = experts.map(e => {
      const r = pickRule(e, used); used.add(r);
      const pick = greedyAllocation(sites, capacity, r);
      return { expert: e.profile.agentId, rule: r, ruleText: ALLOC_RULES[r], plan: pick.map(i => sites[i]!.name), score: scoreOf(pick.map(i => sites[i]!)) };
    });
    // Koordinatör: titizse önerileri ölçüyle karşılaştırır; değilse en ikna edici (dışa dönük) uzmana uyar.
    const byMeasure = coord.profile.personalityTraits.conscientiousness > 0.6 || rng() < 0.3;
    const loudest = experts.reduce((b, e, i) => (e.profile.personalityTraits.extraversion > experts[b]!.profile.personalityTraits.extraversion ? i : b), 0);
    const bestProp = proposals.reduce((b, p, i) => (cmpScore(p.score, proposals[b]!.score) > 0 ? i : b), 0);
    const chosen = byMeasure ? bestProp : loudest;
    const best = bestAllocation(sites, capacity);
    const bestNames = best.pick.map(i => sites[i]!.name);
    const ch = proposals[chosen]!;
    const optimal = cmpScore(ch.score, best.score) === 0;
    const onTable = !optimal && cmpScore(proposals[bestProp]!.score, ch.score) > 0
      ? ` Masadaki "${proposals[bestProp]!.ruleText}" önerisi bile daha iyiydi; öneriler ölçüyle karşılaştırılmalı.` : '';
    const verdict = optimal ? `Seçilen plan en iyi planla aynı ölçüde (${scoreText(best.score)}).`
      : `En iyi plan: ${bestNames.join(', ')} (${best.used}/${capacity} ${t.unit}). ${capFirst(whyBetter(best.score, ch.score))}. ` +
        `Seçilen planda olup en iyide olmayan: ${ch.plan.filter(x => !bestNames.includes(x)).join(', ') || 'yok'}; en iyide olup seçilende olmayan: ${bestNames.filter(x => !ch.plan.includes(x)).join(', ') || 'yok'}.` + onTable;
    for (const p of proposals) {
      const r = (this.record[p.rule] ??= [0, 0]); r[1]++; if (cmpScore(p.score, best.score) === 0) r[0]++;
    }
    let sira: (KrizRecord & { type: 'karar' })['sira'] = null;
    if (t.jobs && t.team && rng() < 0.6) {
      const js = [...t.jobs].sort(() => rng() - 0.5).slice(0, 4 + Math.floor(rng() * 2));
      const jobs: Job[] = js.map(j => { const hours = ri(rng, j.hours); return { name: j.name, level: j.level, hours, people: ri(rng, j.people), due: hours + Math.floor(rng() * 7) }; });
      const rules: OrderRule[] = ['son-saat', 'kisa-is', 'aciliyet'];
      const props: Proposal[] = experts.map((e, i) => {
        const r = rules[i % 3]!; const order = ruleOrder(jobs, r);
        return { expert: e.profile.agentId, rule: r, ruleText: ORDER_RULES[r], plan: order.map(x => jobs[x]!.name), score: scoreOf(runOrder(jobs, order).done.map(x => jobs[x]!)) };
      });
      const c2 = props.reduce((b, p, i) => (cmpScore(p.score, props[b]!.score) > 0 ? i : b), 0);
      const bo = bestOrder(jobs);
      const opt2 = cmpScore(props[c2]!.score, bo.score) === 0;
      for (const p of props) { const r = (this.record[p.rule] ??= [0, 0]); r[1]++; if (cmpScore(p.score, bo.score) === 0) r[0]++; }
      sira = { team: t.team, jobs, proposals: props, chosen: c2, best: bo.order.map(x => jobs[x]!.name), bestScore: bo.score, optimal: opt2,
        verdict: opt2 ? `Seçilen sıra en iyiyle aynı ölçüde (${scoreText(bo.score)}).` : `En iyi sıra: ${bo.order.map(x => jobs[x]!.name).join(' → ')}. ${capFirst(whyBetter(bo.score, props[c2]!.score))}.` };
    }
    return { type: 'karar', id: ++this.seq, day, crisis: t.id, title: t.title, coordinator: coord.profile.agentId,
      dagitim: { unit: t.unit, capacity, sites, proposals, chosen, chosenBy: byMeasure ? 'olcu' : 'ikna', best: bestNames, bestScore: best.score, bestUsed: best.used, optimal, verdict }, sira };
  }

  private evaluate(k: KrizRecord & { type: 'karar' }, day: number): KrizRecord & { type: 'degerlendirme' } {
    const t = CRISES.find(c => c.id === k.crisis)!;
    const plan = k.dagitim.proposals[k.dagitim.chosen]!.plan;
    const unserved = k.dagitim.sites.filter(s => !plan.includes(s.name)).map(s => ({ name: s.name, level: s.level, people: s.people, harm: `${s.name}: ${t.harm[s.level]}` }));
    let late: { name: string; level: Level; finish: number; due: number }[] = [];
    if (k.sira) {
      const order = k.sira.proposals[k.sira.chosen]!.plan.map(n => k.sira!.jobs.findIndex(j => j.name === n));
      const r = runOrder(k.sira.jobs, order);
      late = order.map((i, p) => ({ i, finish: r.finish[p]! })).filter(x => !r.done.includes(x.i))
        .map(x => ({ name: k.sira!.jobs[x.i]!.name, level: k.sira!.jobs[x.i]!.level, finish: x.finish, due: k.sira!.jobs[x.i]!.due }));
    }
    const lessons: string[] = [];
    const ch = k.dagitim.proposals[k.dagitim.chosen]!;
    if (!k.dagitim.optimal) lessons.push(`Dağıtımda "${ch.ruleText}" kuralı bu kez yetmedi; ${whyBetter(k.dagitim.bestScore, ch.score)}.`);
    else lessons.push(`Dağıtımda "${ch.ruleText}" kuralı en iyi planı buldu.`);
    if (k.sira) lessons.push(k.sira.optimal ? `Ekip sırası en iyiydi ("${k.sira.proposals[k.sira.chosen]!.ruleText}").` : `Ekip sırasında daha iyisi vardı: ${k.sira.best.join(' → ')}.`);
    const rec = Object.entries(this.record).sort((a, b) => b[1][0] / b[1][1] - a[1][0] / a[1][1]);
    if (rec.length) {
      const [r, [w, n]] = rec[0]!;
      lessons.push(`Bu kasabanın deneyimi: "${ALLOC_RULES[r as AllocRule] ?? ORDER_RULES[r as OrderRule]}" kuralı denendiği ${n} kararda ${w} kez en iyi çıktı.`);
    }
    return { type: 'degerlendirme', id: k.id, day, crisis: k.crisis, coordinator: k.coordinator, unserved, late, lessons,
      ruleRecord: JSON.parse(JSON.stringify(this.record)) };
  }

  getLog(): readonly KrizRecord[] { return this.log; }
  serialize(): SerializedKrizState { return JSON.parse(JSON.stringify({ nextDay: this.nextDay, seq: this.seq, pending: this.pending, record: this.record, log: this.log })); }
  rehydrate(s: SerializedKrizState): void {
    const c = JSON.parse(JSON.stringify(s)) as SerializedKrizState;
    this.nextDay = c.nextDay; this.seq = c.seq; this.pending = c.pending; this.record = c.record; this.log = [...c.log];
  }
}
