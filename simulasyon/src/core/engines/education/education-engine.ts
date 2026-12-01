/**
 * Okul ve Kütüphane motoru (P23, 2026-11-30).
 *
 * Sahne düzeni (TownOrchestrator) katılımcıları rastgele çağırır; okulun ise sabit sınıfı, öğretmeni, ödevi ve
 * okuma takibi vardır. Bu motor onları yürütür:
 *  - Hafta içi sabah ders: öğretmen bir konu anlatır (olay örgüsü, ana fikir...) ve kütüphaneden bir bölüm okutur;
 *    teslim günü her öğrenci özet verir, öğretmen eksiğini söyler.
 *  - Akşamları öğrenciler okur ya da okumaz (özen/düzen kişiliğine göre) — sonuç önceden yazılmaz (Anayasa 1.2).
 *  - Okumadan "okudum" diyen (hesapçı kişilik) öğretmenin ayrıntı sorusuyla ortaya çıkar.
 *  - Cumartesi kütüphaneden ödünç alma, pazar akşamı yetişkin okuma kulübü.
 * Özetler metin değil YAPIDIR (hangi parçalar: baş/orta/son, sıra doğru mu, ana fikir var mı): metni Orion'un veri
 * üreticisi lisansı doğrulanmış kaynaktan parçalara böler ve bu yapıdan doğruluğu kesin bir özet kurar.
 * Belirlenimci: tüm rastgelelik çağıranın verdiği tohumlu rng'den.
 */
import { AgentId, LocationId, makeLocationId } from '../../domain/types.js';
import { AgentProfile, AgentState } from '../../domain/agent.js';
import { PhaseClock } from '../../domain/phase-clock.js';
import { LIBRARY_CATALOG, LESSON_TOPICS, LibraryWork, SUMMARY_PARTS, SummaryPart } from '../../domain/library.js';

export const SCHOOL_LOCATION: LocationId = makeLocationId('okul_sf');
export const LIBRARY_LOCATION: LocationId = makeLocationId('kutuphane_sf');

export const TEACHER_JOB = 'Türkçe Öğretmeni';
export const LIBRARIAN_JOB = 'Kütüphaneci';
export const STUDENT_JOB = 'Öğrenci';
/** Kasabada doğan çocuk bu yaşta okula başlar */
export const SCHOOL_AGE = 7;
export const ADULT_FROM = 16;
/** Teslim süresi (gün) */
export const DUE_DAYS = 2;
export const CLUB_MAX = 8;
const LOG_MAX = 6000;
/**
 * Kişilik eğimleri. Dünya verisinde özellikler dar aralıkta (özen 0,50–0,71; hesapçılık en çok ~0,41): eğim yatık
 * olunca özenli ile özensiz öğrenci aynı okuyordu (test/p23 bunu yakaladı). Değerler bu aralığa göre ölçeklenir.
 */
export const BLUFF_MIN = 0.35;
const slope = (x: number, from: number, k: number, lo: number, hi: number): number => Math.max(lo, Math.min(hi, (x - from) * k));

export interface EduAgent {
  readonly profile: AgentProfile;
  readonly state: AgentState;
  readonly age?: number;
}

export interface Assignment {
  readonly assignId: number;
  readonly workId: string;
  readonly chapter: number;
  readonly topicId: string;
  readonly assignedDay: number;
  readonly dueDay: number;
  readonly group: 'sinif' | 'kulup';
}

export type EduRecord =
  | { readonly type: 'lesson'; readonly day: number; readonly teacher: AgentId; readonly students: readonly AgentId[];
      readonly topicId: string; readonly assignId: number; readonly workId: string; readonly chapter: number; readonly dueDay: number }
  | { readonly type: 'read'; readonly day: number; readonly agent: AgentId; readonly assignId: number }
  | { readonly type: 'summary'; readonly day: number; readonly agent: AgentId; readonly assignId: number; readonly group: 'sinif' | 'kulup';
      readonly read: boolean; readonly bluff: boolean; readonly parts: readonly SummaryPart[]; readonly orderOk: boolean;
      readonly mainIdea: boolean; readonly score: number; readonly feedback: string }
  | { readonly type: 'borrow'; readonly day: number; readonly agent: AgentId; readonly workId: string }
  | { readonly type: 'club'; readonly day: number; readonly members: readonly AgentId[]; readonly assignId: number };

export interface EduEvent {
  readonly kind: 'lesson-held' | 'summary-given' | 'book-borrowed' | 'reading-club';
  readonly summary: string;
  readonly agentIds: readonly AgentId[];
  readonly locationId: LocationId;
}

export interface SerializedEducationState {
  readonly assignments: readonly Assignment[];
  readonly readers: readonly (readonly [number, readonly AgentId[]])[];
  readonly grades: readonly (readonly [AgentId, readonly number[]])[];
  readonly progress: readonly (readonly [string, number])[];
  readonly log: readonly EduRecord[];
  readonly nextAssign: number;
  readonly topicCursor: number;
}

const r2 = (x: number): number => Math.round(x * 100) / 100;
const PART_TR: Readonly<Record<SummaryPart, string>> = { 'baş': 'başı', 'orta': 'ortası', 'son': 'sonu' };

export class EducationEngine {
  private assignments: Assignment[] = [];
  /** assignId → okuyanlar */
  private readers = new Map<number, AgentId[]>();
  private grades = new Map<AgentId, number[]>();
  /** "sinif"/"kulup" → katalogda okunan son (eser, bölüm) sırası */
  private progress = new Map<string, number>();
  private log: EduRecord[] = [];
  private nextAssign = 1;
  private topicCursor = 0;

  constructor(private readonly catalog: readonly LibraryWork[] = LIBRARY_CATALOG) {}

  // ------------------------------------------------------------------ roller

  private teacher(agents: readonly EduAgent[]): EduAgent | undefined {
    return agents.find(a => a.state.isAlive && a.profile.occupation === TEACHER_JOB);
  }

  private librarian(agents: readonly EduAgent[]): EduAgent | undefined {
    return agents.find(a => a.state.isAlive && a.profile.occupation === LIBRARIAN_JOB);
  }

  /** Öğrenciler: "Öğrenci" mesleği ya da okul çağındaki (7–15) kasaba çocukları */
  students(agents: readonly EduAgent[]): EduAgent[] {
    return agents.filter(a => a.state.isAlive && (a.profile.occupation === STUDENT_JOB
      || (a.age !== undefined && a.age >= SCHOOL_AGE && a.age < ADULT_FROM)));
  }

  /** Kulüp: okumayı seven yetişkinler (açıklık yüksek), en çok CLUB_MAX kişi, kimlik sırasıyla (belirlenimci) */
  clubMembers(agents: readonly EduAgent[]): EduAgent[] {
    return agents
      .filter(a => a.state.isAlive && (a.age === undefined || a.age >= ADULT_FROM)
        && a.profile.occupation !== STUDENT_JOB && a.profile.personalityTraits.openness >= 0.65)
      .sort((x, y) => (x.profile.agentId < y.profile.agentId ? -1 : 1))
      .slice(0, CLUB_MAX);
  }

  // ------------------------------------------------------------------ katalog ilerleyişi

  /** Grubun sıradaki (eser, bölüm) parçası; sınıf düzeyi notlara göre */
  private nextReading(group: 'sinif' | 'kulup', avgGrade: number): { work: LibraryWork; chapter: number } {
    const maxLevel = group === 'kulup' ? 3 : avgGrade >= 0.7 ? 3 : avgGrade >= 0.45 ? 2 : 1;
    const seq: { work: LibraryWork; chapter: number }[] = [];
    for (const work of this.catalog.filter(w => w.level <= maxLevel)) {
      for (let c = 1; c <= work.chapters; c++) seq.push({ work, chapter: c });
    }
    const i = this.progress.get(group) ?? 0;
    this.progress.set(group, i + 1);
    return seq[i % seq.length]!;
  }

  private avgGrade(ids: readonly AgentId[]): number {
    const all = ids.flatMap(id => (this.grades.get(id) ?? []).slice(-5));
    return all.length ? all.reduce((s, x) => s + x, 0) / all.length : 0.5;
  }

  private active(group: 'sinif' | 'kulup', day: number): Assignment | undefined {
    return this.assignments.find(a => a.group === group && a.dueDay >= day);
  }

  private push(rec: EduRecord): void {
    this.log.push(rec);
    if (this.log.length > LOG_MAX) this.log.splice(0, this.log.length - LOG_MAX);
  }

  // ------------------------------------------------------------------ özet (öğrencinin kararı)

  private summarize(agent: EduAgent, a: Assignment, day: number, rng: () => number): EduRecord & { type: 'summary' } {
    const p = agent.profile.personalityTraits;
    const didRead = (this.readers.get(a.assignId) ?? []).includes(agent.profile.agentId);
    const name = agent.profile.name;
    if (!didRead) {
      const bluff = p.machiavellianism >= BLUFF_MIN && rng() < 0.6;
      if (bluff) {
        const part = SUMMARY_PARTS[Math.floor(rng() * 3)]!;
        return { type: 'summary', day, agent: agent.profile.agentId, assignId: a.assignId, group: a.group, read: false, bluff: true,
          parts: [part], orderOk: false, mainIdea: false, score: 0,
          feedback: `${name} okumuş gibi konuştu; öğretmen bölümün sonunu sordu, cevap veremedi. Okumadığı anlaşıldı.` };
      }
      return { type: 'summary', day, agent: agent.profile.agentId, assignId: a.assignId, group: a.group, read: false, bluff: false,
        parts: [], orderOk: false, mainIdea: false, score: 0,
        feedback: `${name} okumadığını dürüstçe söyledi; öğretmen bir sonraki derse kadar okumasını istedi.` };
    }
    const keep = 0.3 + slope(p.conscientiousness, 0.45, 1.0, 0, 0.6);
    let parts = SUMMARY_PARTS.filter(() => rng() < keep);
    if (parts.length === 0) parts = [SUMMARY_PARTS[Math.floor(rng() * 3)]!];
    const orderOk = parts.length === 1 || rng() < 0.55 + slope(p.conscientiousness, 0.45, 1.2, 0, 0.4);
    const ordered = orderOk ? parts : [...parts].reverse();
    const mainIdea = rng() < 0.15 + slope(p.openness, 0.45, 1.2, 0, 0.7);
    const score = r2((parts.length / 3) * 0.6 + (orderOk ? 0.2 : 0) + (mainIdea ? 0.2 : 0));
    const missing = SUMMARY_PARTS.filter(x => !parts.includes(x));
    const fb: string[] = [];
    fb.push(missing.length === 0 ? 'Özette başı, ortası ve sonu var.'
      : `Özette ${parts.map(x => PART_TR[x]).join(' ve ')} var; ${missing.map(x => PART_TR[x]).join(' ve ')} eksik.`);
    if (parts.length > 1) fb.push(orderOk ? 'Sıra doğru.' : 'Sıra karışık: olayları kitaptaki sırayla anlatmalı.');
    fb.push(mainIdea ? 'Ana fikri de söyledi.' : 'Ana fikri söylemedi.');
    return { type: 'summary', day, agent: agent.profile.agentId, assignId: a.assignId, group: a.group, read: true, bluff: false,
      parts: ordered, orderOk, mainIdea, score, feedback: fb.join(' ') };
  }

  private session(group: 'sinif' | 'kulup', a: Assignment, people: readonly EduAgent[], day: number,
    rng: () => number, events: EduEvent[], loc: LocationId): void {
    const recs = people.map(s => this.summarize(s, a, day, rng));
    for (const rec of recs) {
      this.push(rec);
      const g = this.grades.get(rec.agent) ?? [];
      g.push(rec.score);
      this.grades.set(rec.agent, g.slice(-20));
    }
    const work = this.catalog.find(w => w.workId === a.workId);
    const read = recs.filter(r => r.read).length;
    const bluffs = recs.filter(r => r.bluff).length;
    events.push({
      kind: 'summary-given', locationId: loc, agentIds: recs.map(r => r.agent),
      summary: `${group === 'sinif' ? 'Türkçe dersi' : 'Okuma kulübü'}: «${work?.title ?? a.workId}» ${a.chapter}. bölüm özetlendi `
        + `(${recs.length} kişiden ${read} okumuş${bluffs ? `, ${bluffs} okumadan konuştu` : ''})`,
    });
  }

  // ------------------------------------------------------------------ faz adımı

  step(params: { clock: PhaseClock; agents: readonly EduAgent[]; rng: () => number }): EduEvent[] {
    const { clock, agents, rng } = params;
    const day = clock.day;
    const weekday = day % 7; // 5 = cumartesi, 6 = pazar (kasaba takvimi)
    const events: EduEvent[] = [];
    const teacher = this.teacher(agents);
    const students = this.students(agents);

    if (clock.phase === 'Morning' && weekday < 5 && teacher && students.length > 0) {
      const due = this.assignments.find(a => a.group === 'sinif' && a.dueDay === day);
      if (due) this.session('sinif', due, students, day, rng, events, SCHOOL_LOCATION);
      if (!this.active('sinif', day + 1) || due) {
        const topic = LESSON_TOPICS[this.topicCursor++ % LESSON_TOPICS.length]!;
        const ids = students.map(s => s.profile.agentId);
        const { work, chapter } = this.nextReading('sinif', this.avgGrade(ids));
        const a: Assignment = { assignId: this.nextAssign++, workId: work.workId, chapter, topicId: topic.id,
          assignedDay: day, dueDay: day + DUE_DAYS, group: 'sinif' };
        this.assignments.push(a);
        this.push({ type: 'lesson', day, teacher: teacher.profile.agentId, students: ids, topicId: topic.id,
          assignId: a.assignId, workId: work.workId, chapter, dueDay: a.dueDay });
        events.push({ kind: 'lesson-held', locationId: SCHOOL_LOCATION, agentIds: [teacher.profile.agentId, ...ids],
          summary: `${teacher.profile.name} ${topic.title} konusunu anlattı; ödev: «${work.title}» ${chapter}. bölüm (${a.dueDay}. güne kadar)` });
      }
    }

    // Akşam okuma: ödevi olan herkes, kişiliğine göre okur ya da okumaz
    if (clock.phase === 'Evening') {
      // Sınıf ödevi teslim sabahına kadar; kulüp ödevi pazar akşamına kadar (kulüp gece toplanır)
      for (const a of this.assignments.filter(x => x.dueDay > day || (x.group === 'kulup' && x.dueDay === day))) {
        const group = a.group === 'sinif' ? students : this.clubMembers(agents);
        const done = this.readers.get(a.assignId) ?? [];
        for (const s of group) {
          if (done.includes(s.profile.agentId)) continue;
          const p = s.profile.personalityTraits;
          const chance = 0.08 + slope(p.conscientiousness, 0.45, 1.3, 0, 0.8) + (a.group === 'kulup' ? 0.25 : 0);
          if (rng() < chance) {
            done.push(s.profile.agentId);
            this.push({ type: 'read', day, agent: s.profile.agentId, assignId: a.assignId });
          }
        }
        this.readers.set(a.assignId, done);
      }
    }

    // Cumartesi öğleden sonra: kulüp üyeleri kütüphaneden haftanın eserini ödünç alır
    const librarian = this.librarian(agents);
    if (clock.phase === 'Afternoon' && weekday === 5 && librarian) {
      const members = this.clubMembers(agents);
      if (members.length >= 2) {
        const ids = members.map(m => m.profile.agentId);
        const { work, chapter } = this.nextReading('kulup', this.avgGrade(ids));
        const a: Assignment = { assignId: this.nextAssign++, workId: work.workId, chapter, topicId: 'kulup',
          assignedDay: day, dueDay: day + 1, group: 'kulup' };
        this.assignments.push(a);
        for (const m of members) this.push({ type: 'borrow', day, agent: m.profile.agentId, workId: work.workId });
        events.push({ kind: 'book-borrowed', locationId: LIBRARY_LOCATION, agentIds: [librarian.profile.agentId, ...ids],
          summary: `Kütüphaneci ${librarian.profile.name}, okuma kulübüne «${work.title}» ${chapter}. bölümü verdi (${ids.length} kişi)` });
      }
    }

    // Pazar akşamı: okuma kulübü
    if (clock.phase === 'Night' && weekday === 6) {
      const a = this.assignments.find(x => x.group === 'kulup' && x.dueDay === day);
      const members = this.clubMembers(agents);
      if (a && members.length > 0) {
        this.push({ type: 'club', day, members: members.map(m => m.profile.agentId), assignId: a.assignId });
        events.push({ kind: 'reading-club', locationId: LIBRARY_LOCATION, agentIds: members.map(m => m.profile.agentId),
          summary: `Okuma kulübü toplandı (${members.length} kişi)` });
        this.session('kulup', a, members, day, rng, events, LIBRARY_LOCATION);
      }
    }

    // Eski ödevleri buda (okuyan listesiyle birlikte)
    const keepFrom = day - 14;
    for (const a of this.assignments.filter(x => x.dueDay < keepFrom)) this.readers.delete(a.assignId);
    this.assignments = this.assignments.filter(x => x.dueDay >= keepFrom);
    return events;
  }

  // ------------------------------------------------------------------ okuma modeli

  getLog(): readonly EduRecord[] { return this.log; }
  getAssignment(id: number): Assignment | undefined { return this.assignments.find(a => a.assignId === id); }
  getGrade(id: AgentId): number | undefined {
    const g = this.grades.get(id);
    return g && g.length ? r2(g.reduce((s, x) => s + x, 0) / g.length) : undefined;
  }

  serialize(): SerializedEducationState {
    return {
      assignments: [...this.assignments],
      readers: [...this.readers].map(([k, v]) => [k, [...v]] as const),
      grades: [...this.grades].map(([k, v]) => [k, [...v]] as const),
      progress: [...this.progress],
      log: [...this.log],
      nextAssign: this.nextAssign,
      topicCursor: this.topicCursor,
    };
  }

  rehydrate(s: SerializedEducationState): void {
    this.assignments = [...s.assignments];
    this.readers = new Map(s.readers.map(([k, v]) => [k, [...v]]));
    this.grades = new Map(s.grades.map(([k, v]) => [k, [...v]]));
    this.progress = new Map(s.progress);
    this.log = [...s.log];
    this.nextAssign = s.nextAssign;
    this.topicCursor = s.topicCursor;
  }
}
