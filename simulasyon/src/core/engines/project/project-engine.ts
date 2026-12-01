/**
 * Proje ve ekip yönetimi (P26, 2026-12-01) — Orion'un takım lideri Mike için "yönetme içgüdüsü" verisi.
 *
 * Kasabanın iş yerlerinde (Yazılım Evi, Tasarım Stüdyosu, Reklam Ajansı, Yayınevi...) ekipler vardır. Kasabadan
 * gelen bir projeyi ekip lideri:
 *  1. görevlere böler (proje şablonu), bağımlılıklara göre SIRALAR (önce yapılması gereken önce),
 *  2. her görevi gereken BECERİYE (mesleğe) sahip, iş yükü en az üyeye ATAR; uygun kimse yoksa başka ekipten
 *     ÖDÜNÇ ister (Mike'ın "işe alım" alt ajanı gibi),
 *  3. hafta içi her sabah kısa toplantı: üyeler ilerlemeyi söyler (özene göre hız), ENGEL çıkabilir
 *     (bağımlı görev bitmedi, bilgi eksik, hastalık),
 *  4. engeli ÇÖZER: bağımlılık → önce o görevi hızlandırır; bilgi eksik → müşteriye sorar; hastalık → görevi
 *     başka üyeye devreder; gecikme riski → teslim tarihini müşteriyle konuşur,
 *  5. teslimde değerlendirme yapar (zamanında/gecikmeli, en çok neyin geciktirdiği).
 * Her kararın GEREKÇESİ kayda yazılır. Belirlenimci: rastgelelik çağıranın tohumlu rng'sinden.
 */
import { AgentId, LocationId } from '../../domain/types.js';
import { PhaseClock } from '../../domain/phase-clock.js';
import { EduAgent } from '../education/education-engine.js';

const LOG_MAX = 4000;

export interface TaskTemplate { readonly id: string; readonly title: string; readonly skill: string; readonly effort: number; readonly after: readonly string[] }
export interface ProjectTemplate { readonly id: string; readonly title: string; readonly client: string; readonly days: number; readonly site: string; readonly tasks: readonly TaskTemplate[] }

/** Kasabanın ihtiyaçlarından proje şablonları (beceri = meslek adı) */
export const PROJECTS: readonly ProjectTemplate[] = Object.freeze([
  { id: 'randevu-app', title: 'Belediye randevu uygulaması', client: 'Belediye', days: 12, site: 'yazilim_evi', tasks: [
    { id: 'analiz', title: 'ihtiyaç analizi', skill: 'Ürün Yöneticisi', effort: 2, after: [] },
    { id: 'tasarim', title: 'ekran tasarımı', skill: 'Arayüz Tasarımcısı', effort: 3, after: ['analiz'] },
    { id: 'mimari', title: 'sistem mimarisi', skill: 'Sistem Mimarı', effort: 2, after: ['analiz'] },
    { id: 'kod', title: 'uygulamanın kodu', skill: 'Yazılımcı', effort: 5, after: ['tasarim', 'mimari'] },
    { id: 'inceleme', title: 'kod incelemesi', skill: 'Kod İnceleyici', effort: 1, after: ['kod'] },
    { id: 'test', title: 'testler', skill: 'Test Uzmanı', effort: 2, after: ['kod'] },
  ] },
  { id: 'fiyat-raporu', title: 'Pazar fiyatları raporu', client: 'Esnaf Odası', days: 6, site: 'yazilim_evi', tasks: [
    { id: 'veri', title: 'fiyat verisini toplama', skill: 'Veri Analisti', effort: 2, after: [] },
    { id: 'analiz', title: 'fiyat analizi', skill: 'Veri Analisti', effort: 2, after: ['veri'] },
    { id: 'grafik', title: 'rapor grafikleri', skill: 'Arayüz Tasarımcısı', effort: 1, after: ['analiz'] },
    { id: 'metin', title: 'rapor metni', skill: 'Metin Yazarı', effort: 1, after: ['analiz'] },
  ] },
  { id: 'festival', title: 'Kasaba festivali kampanyası', client: 'Belediye', days: 9, site: 'reklam_ajansi', tasks: [
    { id: 'plan', title: 'kampanya planı', skill: 'Reklamcı', effort: 2, after: [] },
    { id: 'metin', title: 'reklam metinleri', skill: 'Metin Yazarı', effort: 2, after: ['plan'] },
    { id: 'gorsel', title: 'afiş ve görseller', skill: 'Arayüz Tasarımcısı', effort: 3, after: ['plan'] },
    { id: 'seo', title: 'festival sayfasının SEO çalışması', skill: 'SEO Uzmanı', effort: 2, after: ['metin'] },
    { id: 'haber', title: 'basın bülteni', skill: 'Gazeteci', effort: 1, after: ['metin'] },
  ] },
  { id: 'esnaf-seo', title: 'Esnaf için SEO paketi', client: 'Esnaf Odası', days: 7, site: 'reklam_ajansi', tasks: [
    { id: 'anahtar', title: 'anahtar kelime araştırması', skill: 'SEO Uzmanı', effort: 2, after: [] },
    { id: 'icerik', title: 'site içerikleri', skill: 'Metin Yazarı', effort: 3, after: ['anahtar'] },
    { id: 'site', title: 'site düzeltmeleri', skill: 'Yazılımcı', effort: 2, after: ['anahtar'] },
  ] },
  { id: 'liman-ceviri', title: 'Liman belgelerinin çevirisi', client: 'Liman İdaresi', days: 6, site: 'ceviri_burosu', tasks: [
    { id: 'ceviri', title: 'belge çevirisi', skill: 'Çevirmen', effort: 4, after: [] },
    { id: 'kontrol', title: 'hukuki kontrol', skill: 'Avukat', effort: 1, after: ['ceviri'] },
  ] },
  { id: 'tarih-kitabi', title: 'Kasaba tarihi kitabı', client: 'Kütüphane', days: 14, site: 'yayinevi', tasks: [
    { id: 'arastirma', title: 'arşiv araştırması', skill: 'Araştırmacı', effort: 5, after: [] },
    { id: 'yazim', title: 'kitabın yazımı', skill: 'Metin Yazarı', effort: 5, after: ['arastirma'] },
    { id: 'kapak', title: 'kapak tasarımı', skill: 'Arayüz Tasarımcısı', effort: 1, after: [] },
    { id: 'duzelti', title: 'son okuma', skill: 'Gazeteci', effort: 2, after: ['yazim'] },
  ] },
  { id: 'butce', title: 'Mahalle bütçe planı', client: 'Belediye', days: 8, site: 'finans_burosu', tasks: [
    { id: 'gider', title: 'gider dökümü', skill: 'Muhasebeci', effort: 2, after: [] },
    { id: 'risk', title: 'risk analizi', skill: 'Finans Analisti', effort: 2, after: ['gider'] },
    { id: 'takvim', title: 'ödeme takvimi', skill: 'Kişisel Asistan', effort: 1, after: ['gider'] },
    { id: 'hukuk', title: 'sözleşme kontrolü', skill: 'Avukat', effort: 1, after: [] },
  ] },
]);

/** Ekip liderliğine uygun meslekler (yoksa ekibin en özenli ve dışa dönük üyesi) */
const LEAD_JOBS = ['Ürün Yöneticisi', 'Sistem Mimarı', 'Reklamcı', 'Araştırmacı', 'Finans Analisti'];

export interface PTask { readonly id: string; readonly title: string; readonly skill: string; readonly effort: number;
  readonly after: readonly string[]; owner: AgentId | null; left: number; done: boolean }
export interface Project { readonly projectId: number; readonly templateId: string; readonly title: string; readonly client: string;
  readonly site: LocationId; readonly lead: AgentId; readonly startDay: number; dueDay: number; readonly tasks: PTask[];
  finished?: number; extended: number }

export type ProjectRecord =
  | { readonly type: 'plan'; readonly day: number; readonly projectId: number; readonly title: string; readonly lead: AgentId;
      readonly dueDay: number; readonly order: readonly string[];
      readonly assignments: readonly { readonly task: string; readonly owner: AgentId | null; readonly reason: string }[] }
  | { readonly type: 'standup'; readonly day: number; readonly projectId: number;
      readonly reports: readonly { readonly task: string; readonly owner: AgentId; readonly progress: number; readonly left: number }[] }
  | { readonly type: 'blocker'; readonly day: number; readonly projectId: number; readonly task: string; readonly owner: AgentId;
      readonly kind: 'bagimlilik' | 'bilgi' | 'hastalik' | 'gecikme'; readonly decision: string; readonly reason: string; readonly newOwner?: AgentId }
  | { readonly type: 'delivery'; readonly day: number; readonly projectId: number; readonly title: string; readonly onTime: boolean;
      readonly late: number; readonly reason: string };

export interface ProjectEvent { readonly kind: 'project-planned' | 'project-blocker' | 'project-delivered'; readonly summary: string;
  readonly agentIds: readonly AgentId[]; readonly locationId: LocationId }

export interface SerializedProjectState { readonly projects: readonly Project[]; readonly log: readonly ProjectRecord[]; readonly next: number; readonly cursor: number }

export class ProjectEngine {
  private projects: Project[] = [];
  private log: ProjectRecord[] = [];
  private next = 1;
  private cursor = 0;

  private push(r: ProjectRecord): void {
    this.log.push(r);
    if (this.log.length > LOG_MAX) this.log.splice(0, this.log.length - LOG_MAX);
  }

  /** Kişinin bitmemiş iş günü; `extra` henüz kaydedilmemiş (aynı planda az önce verilen) görevleri de sayar */
  private load(id: AgentId, extra: readonly PTask[] = []): number {
    return [...this.projects.filter(p => !p.finished).flatMap(p => p.tasks), ...extra]
      .filter(t => t.owner === id && !t.done).reduce((s, t) => s + t.left, 0);
  }

  /** Bağımlılıklara göre sıra (topolojik; eşitlikte şablon sırası) */
  static order(tasks: readonly { id: string; after: readonly string[] }[]): string[] {
    const out: string[] = [];
    const left = [...tasks];
    while (left.length) {
      const i = left.findIndex(t => t.after.every(a => out.includes(a)));
      if (i < 0) break;
      out.push(left.splice(i, 1)[0]!.id);
    }
    return out;
  }

  step(params: { clock: PhaseClock; agents: readonly EduAgent[]; rng: () => number }): ProjectEvent[] {
    const { clock, agents, rng } = params;
    if (clock.phase !== 'Morning' || clock.day % 7 >= 5) return [];
    const day = clock.day;
    const events: ProjectEvent[] = [];
    const alive = agents.filter(a => a.state.isAlive && (a.age === undefined || a.age >= 16));
    const byId = new Map(alive.map(a => [a.profile.agentId, a] as const));
    const name = (id: AgentId | null) => (id && byId.get(id)?.profile.name) || 'kimse';

    // 1. Yeni proje: her pazartesi, sıradaki şablon, o iş yerinde boşta ekip varsa
    if (day % 7 === 0) {
      const tpl = PROJECTS[this.cursor++ % PROJECTS.length]!;
      const team = alive.filter(a => (a.state.agentId as string) && this.siteOf(a) === tpl.site);
      const busy = new Set(this.projects.filter(p => !p.finished).map(p => p.lead));
      const leads = team.filter(a => !busy.has(a.profile.agentId))
        .sort((x, y) => this.leadScore(y) - this.leadScore(x) || (x.profile.agentId < y.profile.agentId ? -1 : 1));
      const lead = leads[0];
      if (lead) {
        const tasks: PTask[] = tpl.tasks.map(t => ({ ...t, owner: null, left: t.effort, done: false }));
        const p: Project = { projectId: this.next++, templateId: tpl.id, title: tpl.title, client: tpl.client,
          site: lead.state.currentLocationId, lead: lead.profile.agentId, startDay: day, dueDay: day + tpl.days, tasks, extended: 0 };
        const assignments = tasks.map(t => {
          const skilled = alive.filter(a => a.profile.occupation === t.skill && a.profile.agentId !== lead.profile.agentId);
          const local = skilled.filter(a => this.siteOf(a) === tpl.site);
          const pool = local.length ? local : skilled;
          pool.sort((x, y) => this.load(x.profile.agentId, tasks) - this.load(y.profile.agentId, tasks) || (x.profile.agentId < y.profile.agentId ? -1 : 1));
          const who = pool[0];
          const before = who ? this.load(who.profile.agentId, tasks) : 0;
          t.owner = who?.profile.agentId ?? null;
          const reason = !who ? `Kasabada ${t.skill.toLowerCase()} yok; görev açık kaldı, dışarıdan biri bulunmalı.`
            : local.length ? `${t.skill} ve ekipte iş yükü en az kişi (${before} gün iş).`
            : `Ekipte ${t.skill.toLowerCase()} yok; başka iş yerinden ödünç alındı.`;
          return { task: t.title, owner: t.owner, reason };
        });
        this.projects.push(p);
        const order = ProjectEngine.order(tasks).map(id => tasks.find(t => t.id === id)!.title);
        this.push({ type: 'plan', day, projectId: p.projectId, title: p.title, lead: p.lead, dueDay: p.dueDay, order, assignments });
        events.push({ kind: 'project-planned', locationId: p.site, agentIds: [p.lead, ...tasks.map(t => t.owner).filter((x): x is AgentId => !!x)],
          summary: `${name(p.lead)} «${p.title}» projesini ${tasks.length} göreve böldü (teslim ${p.dueDay}. gün)` });
      }
    }

    // 2. Kısa toplantı + ilerleme + engeller
    for (const p of this.projects.filter(x => !x.finished)) {
      const reports: { task: string; owner: AgentId; progress: number; left: number }[] = [];
      for (const t of p.tasks.filter(x => !x.done && x.owner)) {
        const ready = t.after.every(a => p.tasks.find(x => x.id === a)?.done);
        const owner = byId.get(t.owner!);
        if (!owner) continue;
        if (!ready) {
          const blocking = t.after.map(a => p.tasks.find(x => x.id === a)!).filter(x => !x.done);
          if (rng() < 0.3 && blocking[0]) {
            this.push({ type: 'blocker', day, projectId: p.projectId, task: t.title, owner: t.owner!, kind: 'bagimlilik',
              decision: `önce «${blocking[0].title}» hızlandırılsın`,
              reason: `«${t.title}», «${blocking[0].title}» bitmeden başlayamaz; darboğaz o görev.` });
          }
          continue;
        }
        const r = rng();
        if (r < 0.06) {
          // Hastalık: görev başka uygun kişiye devredilir
          const alt = alive.filter(a => a.profile.occupation === t.skill && a.profile.agentId !== t.owner)
            .sort((x, y) => this.load(x.profile.agentId) - this.load(y.profile.agentId))[0];
          const prev = t.owner!;
          if (alt) t.owner = alt.profile.agentId;
          this.push({ type: 'blocker', day, projectId: p.projectId, task: t.title, owner: prev, kind: 'hastalik',
            decision: alt ? `görev ${name(alt.profile.agentId)} kişisine devredildi` : 'görev bekletildi',
            reason: alt ? `Hastalanan üye birkaç gün yok; aynı beceride iş yükü en az kişi ${name(alt.profile.agentId)}.`
              : 'Aynı beceride başka kimse yok; dönmesi beklenecek.', newOwner: alt?.profile.agentId });
          events.push({ kind: 'project-blocker', locationId: p.site, agentIds: [p.lead, prev],
            summary: `«${p.title}»: ${name(prev)} hastalandı, ${alt ? `görev ${name(alt.profile.agentId)} kişisine geçti` : 'görev bekliyor'}` });
          continue;
        }
        if (r < 0.12) {
          this.push({ type: 'blocker', day, projectId: p.projectId, task: t.title, owner: t.owner!, kind: 'bilgi',
            decision: `${p.client} ile görüşülüp eksik bilgi istendi`, reason: `«${t.title}» için gereken bilgi eksik; tahmin edip ilerlemek yanlış iş çıkarır.` });
          continue;
        }
        const c = owner.profile.personalityTraits.conscientiousness;
        const progress = Math.min(t.left, rng() < 0.35 + (c - 0.45) * 1.5 ? 1 : 0.5);
        t.left = Math.round((t.left - progress) * 10) / 10;
        if (t.left <= 0) { t.left = 0; t.done = true; }
        reports.push({ task: t.title, owner: t.owner!, progress, left: t.left });
      }
      if (reports.length) this.push({ type: 'standup', day, projectId: p.projectId, reports });

      // Gecikme riski: kalan iş (kritik yol yaklaşığı) > kalan gün → müşteriyle yeni tarih
      const remaining = p.tasks.filter(t => !t.done).reduce((s, t) => s + t.left, 0);
      const daysLeft = p.dueDay - day;
      if (!p.tasks.every(t => t.done) && remaining > daysLeft * 2 && p.extended < 2) {
        const extra = Math.ceil(remaining / 2 - daysLeft) + 1;
        p.dueDay += extra;
        p.extended++;
        this.push({ type: 'blocker', day, projectId: p.projectId, task: 'proje', owner: p.lead, kind: 'gecikme',
          decision: `teslim ${extra} gün ertelendi (${p.client} ile konuşuldu)`,
          reason: `Kalan iş ${remaining} gün, kalan süre ${daysLeft} gün; ekip günde ~2 gün iş bitiriyor, sessiz kalıp geç teslim etmek yerine erken haber verildi.` });
      }
      if (p.tasks.every(t => t.done)) {
        p.finished = day;
        const late = Math.max(0, day - p.dueDay);
        const blockers = this.log.filter(x => x.type === 'blocker' && x.projectId === p.projectId) as Extract<ProjectRecord, { type: 'blocker' }>[];
        const worst = ['bagimlilik', 'bilgi', 'hastalik', 'gecikme'].map(k => [k, blockers.filter(b => b.kind === k).length] as const)
          .sort((a, b) => b[1] - a[1])[0]!;
        const KTR: Record<string, string> = { bagimlilik: 'görevlerin birbirini beklemesi', bilgi: 'eksik bilgi', hastalik: 'hastalık', gecikme: 'iş yükünün süreyi aşması' };
        const reason = worst[1] === 0 ? 'Engel çıkmadı.' : `En çok zaman kaybettiren: ${KTR[worst[0]]} (${worst[1]} kez).`;
        this.push({ type: 'delivery', day, projectId: p.projectId, title: p.title, onTime: late === 0, late, reason });
        events.push({ kind: 'project-delivered', locationId: p.site, agentIds: [p.lead],
          summary: `«${p.title}» ${late === 0 ? 'zamanında' : `${late} gün gecikmeyle`} teslim edildi (lider ${name(p.lead)})` });
      }
    }
    this.projects = this.projects.filter(p => !p.finished || p.finished > day - 30);
    return events;
  }

  /** İş yeri: başlangıç yeri (sabah toplantısında herkes iş yerindedir; günlük düzen de öyle yerleştirir) */
  private siteOf(a: EduAgent): string {
    return (this.workplaces.get(a.profile.agentId) ?? a.state.currentLocationId) as string;
  }

  private leadScore(a: EduAgent): number {
    const p = a.profile.personalityTraits;
    return (LEAD_JOBS.includes(a.profile.occupation) ? 1 : 0) + (p.conscientiousness as number) + 0.5 * (p.extraversion as number);
  }

  private workplaces = new Map<AgentId, LocationId>();
  setWorkplaces(m: ReadonlyMap<AgentId, LocationId>): void { this.workplaces = new Map(m); }

  getLog(): readonly ProjectRecord[] { return this.log; }
  serialize(): SerializedProjectState {
    return { projects: JSON.parse(JSON.stringify(this.projects)), log: [...this.log], next: this.next, cursor: this.cursor };
  }
  rehydrate(s: SerializedProjectState): void {
    this.projects = JSON.parse(JSON.stringify(s.projects));
    this.log = [...s.log];
    this.next = s.next;
    this.cursor = s.cursor;
  }
}
