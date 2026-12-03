/**
 * Kurgu kasaba dışa aktarımı (2026-11-30) — Orion'un "kurgu evren" eğitim verisi için.
 *
 * Her tohum ayrı bir ŞAFAK tarihi üretir (belirlenimci: aynı tohum aynı dünya). Çıktı satır başına bir kasaba (JSONL):
 * ajanların açık profili ve gizli hedefi (gizli olduğu işaretli), sahneler (kim kime ne yaptı, ne dedi, niyet),
 * mahallelerin başı/sonu, oluşan dostluk/düşmanlıklar, doğum/ölüm/seçim olayları.
 * "Orion Vale" adı "Arin Vale" olur: Orion'un kendi kimliğiyle karışmasın.
 *
 * Kullanım: npx esbuild scripts/export-kurgu.ts --bundle --platform=node --format=esm --outfile=/tmp/k.mjs
 *           node /tmp/k.mjs <çıktı.jsonl> <tohum-başı> <tohum-sayısı> <faz>
 */
import { writeFileSync, readFileSync, existsSync } from 'fs';
import { createPhaseClock } from '../src/core/domain/phase-clock.js';
import { makeAgentId } from '../src/core/domain/types.js';
import { SimulationRunner, PHASE_LABEL_TR, SCENE_LABEL_TR } from '../src/core/simulation/simulation-runner.js';
import { HistoricalEventEngine } from '../src/core/history/historical-event-engine.js';
import { buildSafakAgents, SAFAK_GUILDS, SAFAK_DISTRICTS, VEIL_ORG, BEACON_ORG } from '../src/core/world/safak-world-data.js';
import { locationNameTr } from '../src/core/world/location-names.js';
import { ACTION_LABEL_TR } from '../src/core/engines/agent-decision/deterministic-fallback.js';
import { LIBRARY_CATALOG, LESSON_TOPICS } from '../src/core/domain/library.js';
import { TOWN_LAWS } from '../src/core/engines/court/court-engine.js';
import { PROJECTS } from '../src/core/engines/project/project-engine.js';
import { REGIONS } from '../src/core/engines/turizm/turizm-engine.js';
import { statusOn, STATUS_TR, SHIPPING } from '../src/core/engines/siparis/siparis-engine.js';
import { SCORE, PAS_LESSON } from '../src/core/engines/yarisma/yarisma-engine.js';

// Kasaba 2.0: Lexi'nin sözlüğü ve kalıp defteri (shared/language; açık depoda ../shared, Jarvis'te ../../../shared)
function loadLanguage(): { words: { w: string; tur?: string; an: [string, string][] }[]; phrases: { tr: string; en: string; note?: string }[] } {
  const dir = ['../shared/language', '../../../shared/language'].find((d) => existsSync(`${d}/sozluk.json`));
  if (!dir) return { words: [], phrases: [] };
  const sz = JSON.parse(readFileSync(`${dir}/sozluk.json`, 'utf8'));
  const kp = JSON.parse(readFileSync(`${dir}/kaliplar.json`, 'utf8'));
  return { words: sz.en ?? [], phrases: (kp.phrases ?? []).map((p: { tr: string; en: string; note?: string }) => ({ tr: p.tr, en: p.en, note: p.note })) };
}
const LANGUAGE = loadLanguage();

// Orion adı kasabada hiç geçmesin (kişi, hitap "Orion,", mekân "Orion Laboratuvarı", geçmiş metinleri): hepsi "Arin"
const fix = (s: string): string => s.replace(/\bOrion\b/g, 'Arin');

const [out, startArg, countArg, phasesArg] = process.argv.slice(2);
const start = Number(startArg ?? 0);
const count = Number(countArg ?? 1);
const phases = Number(phasesArg ?? 400);

const lines: string[] = [];
for (let seed = start; seed < start + count; seed++) {
  const hist = new HistoricalEventEngine();
  const runner = new SimulationRunner({
    agentEntries: buildSafakAgents(createPhaseClock()),
    guilds: SAFAK_GUILDS,
    secretOrgs: [VEIL_ORG, BEACON_ORG],
    founderIds: new Set([makeAgentId('s01')]),
    districts: SAFAK_DISTRICTS,
    historicalEngine: hist,
    education: true,
    games: seed % 4 === 0, // P29: Oyun Kulübü (ağır; her dört kasabadan birinde)
    seed,
    // Kasaba 2.0 (2026-12-03, sahibin isteği "kasaba nüfusu artmalı"): 100–260 → 200–320
    config: { populationFloor: 200, populationCeiling: 320 },
    language: LANGUAGE,
  });
  const steps = runner.stepPhases(phases);
  const name = (id: string): string => fix(runner.getAgentProfile(makeAgentId(id))?.name ?? id);

  // P25: kalabalık kasabada fazın yan sahneleri de dışa aktarılır
  const flat = steps.flatMap((x) => [{ clock: x.clock, frame: x.frame, outcome: x.outcome },
    ...(x.extras ?? []).map((e) => ({ clock: x.clock, frame: e.frame, outcome: e.outcome }))]);
  const scenes = flat.map((x) => ({
    day: x.clock.day,
    phase: PHASE_LABEL_TR[x.clock.phase] ?? x.clock.phase,
    type: SCENE_LABEL_TR[x.frame.sceneType] ?? x.frame.sceneType,
    place: fix(locationNameTr(x.frame.location)),
    people: x.frame.participantIds.map((id) => name(id)),
    acts: x.outcome.orderedActions.map((a) => ({
      who: name(a.agentId),
      to: a.targets.length ? name(a.targets[0] as string) : null,
      act: ACTION_LABEL_TR[a.actionType],
      kind: a.actionType,
      said: fix(a.content.split('): ').slice(1).join('): ')),
      intent: a.intent,
    })),
  }));

  const agents = runner.getAllAgentIds().map((id) => {
    const p = runner.getAgentProfile(id)!;
    const st = runner.getAgentState(id)!;
    return {
      name: fix(p.name),
      job: fix(p.occupation),
      story: fix(p.backstory),
      goal: p.publicGoals[0]?.description ? fix(p.publicGoals[0].description) : null,
      secret_goal: p.privateGoals[0]?.description ? fix(p.privateGoals[0].description) : null,
      alive: st.isAlive,
    };
  });

  const rels = (runner as unknown as { relationshipEngine: { getAllRelationships(): { fromAgentId: string; toAgentId: string; relationshipType: string; trust: number; affinity: number }[] } })
    .relationshipEngine.getAllRelationships()
    .filter((r) => r.relationshipType !== 'Neutral')
    .map((r) => ({ from: name(r.fromAgentId), to: name(r.toAgentId), type: r.relationshipType,
      trust: Math.round(r.trust * 100) / 100, affinity: Math.round(r.affinity * 100) / 100 }));

  const events = runner.events.getAll()
    .filter((e) => e.kind !== 'scene-resolved')
    .map((e) => ({ phase: e.phaseIndex, day: Math.floor(e.phaseIndex / 4) + 1, kind: e.kind, text: fix(e.summary) }));

  lines.push(JSON.stringify({
    town: 'ŞAFAK', seed, phases,
    districts_start: SAFAK_DISTRICTS.map((d) => ({ name: d.name, prosperity: d.prosperityIndex, unrest: d.unrestIndex })),
    districts_end: runner.getDistricts().map((d) => ({ name: d.name, prosperity: d.prosperityIndex, unrest: d.unrestIndex })),
    agents, scenes, rels, events,
    // P23: okul ve kütüphane kaydı (adlar çözülmüş; eser kimlikleri katalogla ve indirilen metinle birleşir)
    library: LIBRARY_CATALOG.map((w) => ({ id: w.workId, title: w.title, author: w.author, kind: w.kind, chapters: w.chapters, level: w.level, source: w.sourcePage })),
    topics: LESSON_TOPICS,
    school: (runner.getEducation()?.getLog() ?? []).map((x) => {
      const n = (id: string) => name(id);
      switch (x.type) {
        case 'lesson': return { ...x, teacher: n(x.teacher), students: x.students.map(n) };
        case 'read': return { ...x, agent: n(x.agent) };
        case 'summary': return { ...x, agent: n(x.agent), feedback: fix(x.feedback) };
        case 'borrow': return { ...x, agent: n(x.agent) };
        case 'club': return { ...x, members: x.members.map(n) };
      }
    }),
    // P24: pazar (alışveriş, matematik dersi) ve adliye (yasalar, davalar, ifadeler)
    market: (runner.getMarket()?.getLog() ?? []).filter((x) => x.type !== 'prices').map((x) => {
      if (x.type === 'purchase') return { ...x, buyer: name(x.buyer) };
      if (x.type === 'math') return { ...x, teacher: name(x.teacher), purchase: { ...x.purchase, buyer: name(x.purchase.buyer) },
        answers: x.answers.map((a) => ({ ...a, student: name(a.student) })) };
      return x;
    }),
    laws: TOWN_LAWS,
    court: (runner.getCourt()?.getCases() ?? []).map((c) => ({ ...c, accused: name(c.accused), complainant: name(c.complainant),
      place: fix(locationNameTr(c.place)), said: fix(c.said), reason: c.reason ? fix(c.reason) : c.reason,
      testimonies: c.testimonies.map((t) => ({ ...t, witness: name(t.witness) })) })),
    // P27: proje ekipleri (plan, toplantı, engel, teslim; adlar çözülmüş, meslek eklenmiş)
    projects: (runner.getProjects()?.getLog() ?? []).map((x) => {
      const job = (id: string) => fix(runner.getAgentProfile(makeAgentId(id))?.occupation ?? '');
      switch (x.type) {
        case 'plan': {
          const tpl = PROJECTS.find((t) => t.title === x.title);
          const tt = (id: string) => tpl?.tasks.find((t) => t.id === id)?.title ?? id;
          return { ...x, lead: name(x.lead), lead_job: job(x.lead), client: tpl?.client,
          tasks: (tpl?.tasks ?? []).map((t) => ({ task: t.title, skill: t.skill, effort: t.effort, after: t.after.map(tt) })),
          assignments: x.assignments.map((a) => ({ ...a, owner: a.owner ? name(a.owner) : null, job: a.owner ? job(a.owner) : null })) };
        }
        case 'standup': return { ...x, reports: x.reports.map((q) => ({ ...q, owner: name(q.owner) })) };
        case 'blocker': return { ...x, owner: name(x.owner), decision: fix(x.decision), newOwner: x.newOwner ? name(x.newOwner) : undefined };
        default: return x;
      }
    }),
    // P28: kasaba borsası (emirler ve dersler; cevaplar ta.ts = EK BOT tanımları). Kurgu coinler, yatırım tavsiyesi değildir.
    borsa: (runner.getBorsa()?.getLog() ?? []).map((x) =>
      x.type === 'order' ? { ...x, agent: name(x.agent) }
        : { ...x, teacher: name(x.teacher), questions: x.questions.map((q) => ({ ...q, answers: q.answers.map((a) => ({ ...a, student: name(a.student) })) })) }),
    // P29: Oyun Kulübü (Orion alt ajanları; adlar zaten kart adı). Hamleler, hakem kararları, itirazlar, tablolar.
    oyun: runner.getOyun()?.getLog() ?? [],
    // P30: kriz masası (dağıtım/sıra kararları, hakemin en iyi planı, değerlendirme). P31: laboratuvar (deney, hakem, rapor).
    kriz: (runner.getKriz()?.getLog() ?? []).map((x) => x.type === 'karar'
      ? { ...x, coordinator: name(x.coordinator),
          dagitim: { ...x.dagitim, proposals: x.dagitim.proposals.map((p) => ({ ...p, expert: name(p.expert) })) },
          sira: x.sira ? { ...x.sira, proposals: x.sira.proposals.map((p) => ({ ...p, expert: name(p.expert) })) } : null }
      : { ...x, coordinator: name(x.coordinator) }),
    lab: (runner.getLab()?.getLog() ?? []).map((x) => (x.type === 'deney' ? { ...x, researcher: name(x.researcher) } : x)),
    // Kasaba 2.0 (2026-12-03): okul + bilgi yarışması, Kasaba TV + arşiv, yeni bölgeler + turist rehberi, sipariş
    yarisma: { score: SCORE, pas_lesson: PAS_LESSON, log: (runner.getYarisma()?.getLog() ?? []).map((x) => x.type === 'ders'
      ? { ...x, teacher: name(x.teacher), students: x.students.map(name) }
      : { ...x, host: name(x.host), contestants: x.contestants.map(name), winner: name(x.winner),
          questions: x.questions.map((q) => ({ ...q, answers: q.answers.map((a) => ({ ...a, who: name(a.who) })) })),
          scores: x.scores.map((r) => ({ ...r, who: name(r.who) })) }) },
    tv: (runner.getTv()?.getLog() ?? []).map((x) => ({ ...x, anchor: name(x.anchor), ...(x.type === 'yayin' ? { headlines: x.headlines.map(fix) } : {}) })),
    regions: REGIONS,
    turizm: (runner.getTurizm()?.getLog() ?? []).map((x) => (x.type === 'tur' ? { ...x, guide: name(x.guide) } : { ...x, hunter: name(x.hunter) })),
    siparis: { shipping: SHIPPING, log: (runner.getSiparis()?.getLog() ?? []).map((x) => ({ ...x, buyer: name(x.buyer),
      confirmed: fix(x.confirmed),
      status_tr: x.timeline.map((t) => ({ ...t, tr: STATUS_TR[t.status] })), final: statusOn(x, 1e9)?.status })) },
  }));
}
writeFileSync(out, lines.join('\n') + '\n');
console.log(`${lines.length} kasaba → ${out}`);
