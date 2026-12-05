/**
 * İlçe dışa aktarımı (2026-12-04; sahibin isteği: "kasabalar kurulmalı, ilçe olmalı, nüfus artmalı").
 *
 * Her ilçe tohumu: merkez Şafak + beş kasaba, altı SimulationRunner aynı fazda ilerler; her gecenin sonunda
 * IlceEngine kasabalar arasını yürütür (otobüs, göç, sayım, meclis, pazar, gazete). Her kasabanın halkı ilçe
 * tohumundan yeniden adlandırılır (aynı rol, farklı kişiler; geçmiş metinlerindeki adlar da birlikte değişir),
 * metinlerdeki "ŞAFAK" kasabanın kendi adı olur. Kasaba satırları export-kurgu ile aynı biçimdedir (kurgu.py okur);
 * ilçe kaydı ayrı dosyaya yazılır (kurgu_ilce.py okur).
 *
 * Tohumlar: kasaba tohumu = ilçe tohumu × 8 + sıra. Sınav kasabaları (900–904) için ilçe tohumu ≥ 1000 olmalı.
 *
 * Kullanım: npx esbuild scripts/export-ilce.ts --bundle --platform=node --format=esm --outfile=/tmp/ilce.mjs
 *           node /tmp/ilce.mjs <kasabalar.jsonl> <ilce.jsonl> <ilçe-tohumu-başı> <ilçe-sayısı> <faz>
 */
import { writeFileSync, appendFileSync } from 'fs';
import { createPhaseClock } from '../src/core/domain/phase-clock.js';
import { AgentId, makeAgentId } from '../src/core/domain/types.js';
import { AgentProfile, AgentState } from '../src/core/domain/agent.js';
import { SimulationRunner } from '../src/core/simulation/simulation-runner.js';
import { HistoricalEventEngine } from '../src/core/history/historical-event-engine.js';
import { buildSafakAgents, SAFAK_GUILDS, SAFAK_DISTRICTS, VEIL_ORG, BEACON_ORG } from '../src/core/world/safak-world-data.js';
import { FIRST, LAST } from '../src/core/world/safak-extra-agents.js';
import { createSeededRng } from '../src/core/rng/seeded-rng.js';
import { WORLDS } from '../src/core/ilce/evren.js';
import { headlines } from '../src/core/engines/tv/tv-engine.js';
import { IlceEngine, ILCE_TOWNS, ILCE_NAME, BUS, HOSPITAL, BUDGET, ROAD, LEAGUE, COOP, ALT_DIFF, TownPort, Person, departures, travelMin, hhmm } from '../src/core/ilce/ilce-engine.js';
import { LANGUAGE, fixOrion, sceneRows, townRecord, Scene } from './town-export.js';

// Ad havuzu genişletildi: ilçede 1600+ kişi, ad-soyad çifti ilçe içinde tekrar etmez
const FIRST_X = [...FIRST, 'Arda', 'Ayşe', 'Barış', 'Berna', 'Caner', 'Damla', 'Ebru', 'Emre', 'Gizem', 'Hasan', 'Irmak', 'Kaan', 'Leyla',
  'Mehmet', 'Melis', 'Nazlı', 'Oğuz', 'Selma', 'Tolga', 'Umay', 'Yavuz', 'Zehra', 'Bora', 'Ceren', 'Gamze', 'Hüseyin', 'Meltem', 'Serdar'];
const LAST_X = [...LAST, 'Acar', 'Aksoy', 'Arıkan', 'Bayram', 'Çakır', 'Dinç', 'Erdem', 'Göksu', 'Ilgaz', 'Kılınç', 'Korkmaz', 'Kurt',
  'Özdemir', 'Polat', 'Sevim', 'Şen', 'Tekin', 'Toprak', 'Uysal', 'Yaman', 'Yazıcı', 'Yücel', 'Ateş', 'Bozkurt', 'Ergin', 'Güler',
  'Kaplan', 'Önal', 'Soylu', 'Tan', 'Ünal', 'Kalkan', 'Esen', 'Aydemir', 'Başaran', 'Çetin', 'Gül', 'Koç', 'Sezer', 'Yurt'];

const [outTowns, outIlce, startArg, countArg, phasesArg] = process.argv.slice(2);
const start = Number(startArg ?? 1000);
const count = Number(countArg ?? 1);
const phases = Number(phasesArg ?? 1200);
if (start < 1000) throw new Error('ilçe tohumu ≥ 1000 olmalı (sınav kasabaları 900–904)');

writeFileSync(outTowns, '');
writeFileSync(outIlce, '');
const re = (s: string): RegExp => new RegExp(s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'g');

for (let D = start; D < start + count; D++) {
  const t0 = Date.now();
  const nameRng = createSeededRng(D * 104729 + 17);
  const used = new Set<string>();
  const newName = (): string => {
    for (let i = 0; i < 10000; i++) {
      const n = `${FIRST_X[Math.floor(nameRng() * FIRST_X.length)]} ${LAST_X[Math.floor(nameRng() * LAST_X.length)]}`;
      if (!used.has(n)) { used.add(n); return n; }
    }
    throw new Error('ad havuzu tükendi');
  };

  interface Town { readonly id: string; readonly name: string; readonly runner: SimulationRunner; readonly fix: (s: string) => string;
    readonly scenes: Scene[]; readonly heads: Map<number, string>; arrivals: number; readonly popStart: number }
  const towns: Town[] = ILCE_TOWNS.map((t, k) => {
    // Aynı roller, yeni kişiler: adlar ilçe tohumundan; geçmiş/hedef metinlerindeki eski adlar da değişir
    const base = buildSafakAgents(createPhaseClock());
    const map = new Map(base.map((e) => [e.profile.name, newName()]));
    const swap = (s: string): string => { let o = s; for (const [a, b] of map) if (o.includes(a)) o = o.replace(re(a), b); return o; };
    const entries = base.map((e) => ({ ...e, profile: Object.freeze({ ...e.profile, name: map.get(e.profile.name)!, backstory: swap(e.profile.backstory),
      publicGoals: e.profile.publicGoals.map((g) => ({ ...g, description: swap(g.description) })),
      privateGoals: e.profile.privateGoals.map((g) => ({ ...g, description: swap(g.description) })) }) as AgentProfile }));
    const runner = new SimulationRunner({
      agentEntries: entries, guilds: SAFAK_GUILDS, secretOrgs: [VEIL_ORG, BEACON_ORG], founderIds: new Set([makeAgentId('s01')]),
      districts: SAFAK_DISTRICTS, historicalEngine: new HistoricalEventEngine(), education: true,
      games: k === 0 && D % 4 === 0, seed: D * 8 + k,
      // İlçe: tavan göçle dolar (IlceEngine en çok 480); doğum tavanı onun üstünde
      config: { populationFloor: 200, populationCeiling: 600 }, language: LANGUAGE,
    });
    const fix = (s: string): string => fixOrion(s).replace(/ŞAFAK/g, t.name);
    return { id: t.id, name: t.name, runner, fix, scenes: [], heads: new Map(), arrivals: 0,
      popStart: runner.getAllAgentIds().length };
  });

  const living = (r: SimulationRunner): Person[] => r.getAllAgentIds().filter((id) => r.getAgentState(id)?.isAlive)
    .map((id) => { const p = r.getAgentProfile(id)!; return { id: String(id), name: p.name, job: p.occupation, age: r.getAgeOf(id) }; });
  const ports = new Map<string, TownPort>(towns.map((T) => [T.id, {
    living: () => living(T.runner),
    prosperity: () => T.runner.getSocietyMetrics().prosperity,
    entry: (id: string) => ({ profile: T.runner.getAgentProfile(makeAgentId(id)), state: T.runner.getAgentState(makeAgentId(id)) }),
    admit: (p) => {
      const tm = p.template as { profile: AgentProfile; state: AgentState };
      const id = makeAgentId(`${T.id}-g${++T.arrivals}`) as AgentId;
      const goals = tm.profile.publicGoals.map((g, i) => ({ ...g, goalId: `${String(id)}-pub-${i + 1}` }));
      const profile = Object.freeze({ ...tm.profile, agentId: id, name: p.name, backstory: p.backstory, publicGoals: goals, privateGoals: [] }) as AgentProfile;
      const state = Object.freeze({ ...tm.state, agentId: id, isAlive: true, isJailed: false, activeGoals: goals }) as AgentState;
      T.runner.admitAgent({ profile, state }, p.age);
      return String(id);
    },
    depart: (id, to) => T.runner.departAgent(makeAgentId(id), to),
    headline: (day) => T.heads.get(day) ?? null,
  } satisfies TownPort]));
  const ilce = new IlceEngine(ports, newName, 480, D);

  for (let ph = 0; ph < phases; ph++) {
    for (const T of towns) {
      const step = T.runner.stepPhase();
      const name = (id: string): string => T.fix(T.runner.getAgentProfile(makeAgentId(id))?.name ?? id);
      T.scenes.push(...sceneRows(step, name, T.fix));
    }
    if (ph % 4 === 3) {
      const day = Math.floor(ph / 4) + 1;
      for (const T of towns) { // günün manşeti (yalnız bugünün olayları)
        const h = headlines(T.runner.getEventsSince((day - 1) * 4), 1)[0];
        if (h) T.heads.set(day, T.fix(h));
      }
      ilce.stepDay(day, createSeededRng(D * 7919 + day));
      for (const T of towns) T.heads.delete(day);
    }
  }

  for (const T of towns) {
    const r = T.runner;
    const departed = [...r.getDeparted()].map(([id, to]) => ({ name: T.fix(r.getAgentProfile(id)?.name ?? String(id)), to }));
    appendFileSync(outTowns, JSON.stringify(townRecord(r, { town: T.name, seed: D * 8 + ILCE_TOWNS.findIndex((t) => t.id === T.id), phases,
      scenes: T.scenes, fix: T.fix, extra: { ilce: ILCE_NAME, ilce_seed: D, town_id: T.id, departed } })) + '\n');
  }
  const popEnd = towns.map((T) => living(T.runner).length);
  appendFileSync(outIlce, JSON.stringify({
    ilce: ILCE_NAME, seed: D, phases,
    towns: ILCE_TOWNS.map((t, i) => ({ ...t, departures: departures(t).map(hhmm), minutes: travelMin(t.km), pop_start: towns[i]!.popStart, pop_end: popEnd[i] })),
    bus: BUS, hospital: HOSPITAL, budget: BUDGET, road: ROAD, league: LEAGUE, coop: COOP,
    alt: Object.fromEntries(ILCE_TOWNS.map((t) => [t.name, ALT_DIFF[t.id]])),
    log: ilce.getLog(),
    telefon: ilce.getPhoneLog(), mesaj: ilce.getMessageLog(), asistan: ilce.getAssistantLog(), yasam: ilce.getLifeLog(),
    evrenler: WORLDS, evren: ilce.getUniverseLog(), atolye: ilce.getWorkshopLog(),
  }) + '\n');
  console.log(`ilçe ${D}: ${towns.map((T, i) => `${T.name} ${T.popStart}→${popEnd[i]}`).join(', ')} (${Math.round((Date.now() - t0) / 1000)} sn)`);
}
