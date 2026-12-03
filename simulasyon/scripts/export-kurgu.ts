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
import { writeFileSync } from 'fs';
import { createPhaseClock } from '../src/core/domain/phase-clock.js';
import { makeAgentId } from '../src/core/domain/types.js';
import { SimulationRunner } from '../src/core/simulation/simulation-runner.js';
import { HistoricalEventEngine } from '../src/core/history/historical-event-engine.js';
import { buildSafakAgents, SAFAK_GUILDS, SAFAK_DISTRICTS, VEIL_ORG, BEACON_ORG } from '../src/core/world/safak-world-data.js';
import { LANGUAGE, fixOrion as fix, sceneRows, townRecord } from './town-export.js';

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
  const scenes = steps.flatMap((x) => sceneRows(x, name, fix));
  lines.push(JSON.stringify(townRecord(runner, { town: 'ŞAFAK', seed, phases, scenes, fix })));
}
writeFileSync(out, lines.join('\n') + '\n');
console.log(`${lines.length} kasaba → ${out}`);
