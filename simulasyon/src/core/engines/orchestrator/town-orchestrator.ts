import { AgentId, LocationId, SceneType, makeSceneId } from '../../domain/types.js';
import { AgentProfile, AgentState } from '../../domain/agent.js';
import { PhaseClock } from '../../domain/phase-clock.js';
import { SceneFrame, SceneOutcome, createSceneFrame } from '../../domain/scene.js';
import { SocietyMetrics } from '../../domain/town-state.js';
import { createSeededRng } from '../../rng/seeded-rng.js';
import { SITUATION_TR } from '../agent-decision/dialogue-tr.js';
import { PHASE_LABEL_TR } from '../../world/location-names.js';
import {
  SCENE_CATALOG,
  CatalogEntry,
  SceneTheme,
  RARITY_COOLDOWN_PHASES,
} from './scene-catalog.js';
import { FatigueLedger, RecentSceneRecord } from './fatigue-ledger.js';
import { OpenThread, ThreadStatus, THREAD_SCENE_RELEVANCE } from './open-thread.js';

// ============================================================
// Public types
// ============================================================

export interface AgentEntry {
  readonly profile: AgentProfile;
  readonly state: AgentState;
}

export interface OrchestratorInputs {
  readonly clock: PhaseClock;
  readonly metrics: SocietyMetrics;
  readonly mayorId?: AgentId;
  readonly agents: readonly AgentEntry[];
  readonly locations: readonly LocationId[];
  /**
   * İki ajanın tanışıklık gücü [0, 1] (isteğe bağlı). Verilirse oyuncu seçimi sosyal ağa göre
   * kümelenir: insanlar çoğunlukla tanıdıklarıyla, iş arkadaşlarıyla, aynı yerdekilerle karşılaşır.
   * Yalnız kimin sahneye çağrılacağını etkiler; sahnede ne olacağına karışmaz (Anayasa 1.3).
   */
  readonly socialTie?: (a: AgentId, b: AgentId) => number;
}

/** Oyunculardan birinin bulunduğu mekânın seçilme çarpanı */
export const LOCALITY_BONUS = 3;

/** Sosyal kümelenme katsayıları (yalnız socialTie verildiğinde) */
export const CASTING_AFFINITY = Object.freeze({
  sameLocation: 1.8,
  sameOccupation: 1.5,
  tieWeight: 12,
});

export interface SerializedOrchestratorState {
  readonly fatigue: ReturnType<FatigueLedger['serialize']>;
  readonly threads: readonly OpenThread[];
  readonly sceneCounter: number;
}

// ============================================================
// Weight helpers (pure, exported for testing)
// ============================================================

/** Fatigue penalty: 4× just after use, decaying linearly back to 1× over cooldown window. */
export function computeFatiguePenalty(
  entry: CatalogEntry,
  fatigue: FatigueLedger,
  currentPhaseIndex: number,
): number {
  const lastUsed = fatigue.getSceneTypeLastUsed(entry.sceneType);
  if (lastUsed === undefined) return 1.0;
  const phasesAgo = Math.max(0, currentPhaseIndex - lastUsed);
  const cooldown = RARITY_COOLDOWN_PHASES[entry.rarity];
  if (phasesAgo >= cooldown) return 1.0;
  return 1 + 3.0 * (1 - phasesAgo / cooldown);
}

/** Thread-pull multiplier: +50% per heat unit on relevant scenes, capped at 2.5×. */
export function computeThreadPull(
  entry: CatalogEntry,
  threads: readonly OpenThread[],
): number {
  let pull = 1.0;
  for (const thread of threads) {
    if (thread.status !== 'open' && thread.status !== 'advancing') continue;
    if (THREAD_SCENE_RELEVANCE[thread.kind].includes(entry.sceneType)) {
      pull += thread.heat * 0.5;
    }
  }
  return Math.min(pull, 2.5);
}

/** State bias: low stability/high unrest → crisis/conflict up; chaos → 2× boost. */
export function computeStateBias(
  entry: CatalogEntry,
  metrics: SocietyMetrics,
): number {
  const { stability, unrest, corruption } = metrics;
  let bias = 1.0;

  if (stability < 0.4 || unrest > 0.6) {
    if (entry.theme === 'crisis' || entry.theme === 'economic') bias *= 1.5;
    if (entry.theme === 'cultural') bias *= 0.7;
  }

  if (stability > 0.7 && unrest < 0.3) {
    if (entry.theme === 'social' || entry.theme === 'cultural') bias *= 1.3;
  }

  if (corruption > 0.5) {
    if (entry.theme === 'civic') bias *= 1.3;
    if (entry.sceneType === 'Investigation') bias *= 1.4;
  }

  // Chaos boost: critical instability → 2× for Conflict and PublicEvent
  if (stability < 0.3 && unrest > 0.7) {
    if (entry.sceneType === 'Conflict' || entry.sceneType === 'PublicEvent') bias *= 2.0;
  }

  return bias;
}

/** Diversity bonus: under-represented themes get up to 1.5×; dominant themes get 0.7×. (exported for testing) */
export function computeDiversityBonus(
  entry: CatalogEntry,
  fatigue: FatigueLedger,
): number {
  const total = fatigue.getRecentScenes().length;
  if (total === 0) return 1.0;

  const share = fatigue.getThemeCount(entry.theme) / total;
  if (share < 0.1) return 1.5;
  if (share > 0.4) return 0.7;
  return 1.0;
}

// ============================================================
// Agent + location casting helpers
// ============================================================

function weightedSelectIndex(weights: number[], rng: () => number): number {
  const total = weights.reduce((s, w) => s + w, 0);
  if (total <= 0) return 0;
  let cursor = rng() * total;
  for (let i = 0; i < weights.length; i++) {
    cursor -= weights[i]!;
    if (cursor <= 0) return i;
  }
  return weights.length - 1;
}

function selectParticipants(
  entry: CatalogEntry,
  agents: readonly AgentEntry[],
  fatigue: FatigueLedger,
  threads: readonly OpenThread[],
  rng: () => number,
  socialTie?: (a: AgentId, b: AgentId) => number,
): AgentId[] {
  const alive = agents.filter((a) => a.state.isAlive && !a.state.isJailed);
  if (alive.length === 0) throw new Error('No alive agents available for casting');

  const avg = fatigue.getAverageSpotlight();

  // Agents in active threads get a casting bonus
  const threadInvolved = new Set<AgentId>();
  for (const t of threads) {
    if (t.status === 'open' || t.status === 'advancing') {
      for (const id of t.involvedAgentIds) threadInvolved.add(id);
    }
  }

  const scores = alive.map((a) => {
    const spotlight = fatigue.getAgentSpotlightCount(a.profile.agentId);
    let score = 1.0;
    if (avg > 0) {
      if (spotlight < avg * 0.7) {
        // Under-exposed: growing bonus
        score *= 1 + ((avg - spotlight) / avg) * 0.5;
      } else if (spotlight > avg * 1.5) {
        // Over-exposed: strong penalty
        score *= 0.4;
      }
    }
    if (threadInvolved.has(a.profile.agentId)) score *= 1.3;
    return Math.max(0.01, score);
  });

  // Pick count in [minParticipants, maxParticipants], capped by alive count
  const spread = entry.maxParticipants - entry.minParticipants;
  const targetCount = entry.minParticipants + Math.floor(rng() * (spread + 1));
  const count = Math.max(1, Math.min(targetCount, alive.length));

  const pool = alive.map((a, i) => ({ id: a.profile.agentId, score: scores[i]! }));
  const selected: AgentId[] = [];

  const byId = new Map(alive.map((a) => [a.profile.agentId, a]));
  for (let i = 0; i < count; i++) {
    if (pool.length === 0) break;
    let weights = pool.map((p) => p.score);
    if (socialTie && selected.length > 0) {
      // İlk oyuncudan sonra: seçilenlerle bağı olanlar öne çıkar
      weights = pool.map((p) => {
        const cand = byId.get(p.id)!;
        let w = p.score;
        let tie = 0;
        let sameLoc = false;
        let sameOcc = false;
        for (const sid of selected) {
          tie = Math.max(tie, socialTie(sid, p.id));
          const other = byId.get(sid);
          if (other && other.state.currentLocationId === cand.state.currentLocationId) sameLoc = true;
          if (other && other.profile.occupation === cand.profile.occupation) sameOcc = true;
        }
        if (sameLoc) w *= CASTING_AFFINITY.sameLocation;
        if (sameOcc) w *= CASTING_AFFINITY.sameOccupation;
        return w * (1 + CASTING_AFFINITY.tieWeight * tie);
      });
    }
    const idx = weightedSelectIndex(weights, rng);
    selected.push(pool[idx]!.id);
    pool.splice(idx, 1);
  }

  return selected;
}

function selectLocation(
  locations: readonly LocationId[],
  fatigue: FatigueLedger,
  currentPhaseIndex: number,
  rng: () => number,
  participantLocations: ReadonlySet<LocationId> = new Set(),
): LocationId {
  if (locations.length === 1) return locations[0]!;

  // Stale locations get a bonus; recently used get a mild penalty
  const scores = locations.map((loc) => {
    const lastUsed = fatigue.getLocationLastUsed(loc);
    // İnsanlar bulundukları yerde karşılaşır: oyunculardan birinin bulunduğu mekân öne çıkar
    const here = participantLocations.has(loc) ? LOCALITY_BONUS : 1;
    if (lastUsed === undefined) return 2.0 * here;
    const phasesAgo = currentPhaseIndex - lastUsed;
    return (1 + Math.min(phasesAgo * 0.15, 1.0)) * here;
  });

  return locations[weightedSelectIndex(scores, rng)]!;
}

function composeSituation(sceneType: SceneType, phase: string): string {
  const p = PHASE_LABEL_TR[phase] ?? phase;
  return `${p.charAt(0).toLocaleUpperCase('tr')}${p.slice(1)}: ${SITUATION_TR[sceneType] ?? 'bir sahne açılıyor.'}`;
}

// ============================================================
// TownOrchestrator
// ============================================================

/**
 * TownOrchestrator — sole producer of SceneFrames.
 *
 * Invariants:
 * - selectScene() outputs a SceneFrame ONLY — never an AgentDecision or SceneOutcome.
 * - observe() reads SceneOutcomes read-only; never mutates them.
 * - All weighting affects offer-probability only; no outcome is ever decided here.
 * - Selection is stochastic (seeded RNG) so identical inputs never yield a deterministic script.
 * - Fatigue, threads, and variety guards are enforced per ORCHESTRATOR_POLICY §2–§8.
 */
export class TownOrchestrator {
  private readonly fatigue = new FatigueLedger();
  private readonly threads: OpenThread[] = [];
  private sceneCounter = 0;

  // ----------------------------------------------------------
  // Scene selection
  // ----------------------------------------------------------

  /**
   * Selects and frames a scene.
   *
   * Pipeline: candidate set → weights → stochastic sample → cast → location → SceneFrame.
   * Same seed + same inputs produces the same frame. Different seeds may differ.
   */
  selectScene(inputs: OrchestratorInputs, seed: number): SceneFrame {
    const { clock, metrics, agents, locations } = inputs;

    if (agents.length === 0) throw new Error('TownOrchestrator.selectScene: no agents provided');
    if (locations.length === 0) throw new Error('TownOrchestrator.selectScene: no locations provided');

    const rng = createSeededRng(seed);
    const activeThreads = this.getOpenThreads();

    // 1. Filter candidates by phase suitability
    const candidates = SCENE_CATALOG.filter(
      (e) => e.suitablePhases.length === 0 || e.suitablePhases.includes(clock.phase),
    );
    if (candidates.length === 0) {
      throw new Error(`TownOrchestrator: no scene types available for phase '${clock.phase}'`);
    }

    // 2. Compute composite weights
    const weights = candidates.map((e) => {
      let w = e.baseWeight;
      w *= computeThreadPull(e, activeThreads);
      w *= computeStateBias(e, metrics);
      w *= computeDiversityBonus(e, this.fatigue);
      w /= computeFatiguePenalty(e, this.fatigue, clock.phaseIndex);
      return Math.max(0.001, w);
    });

    // 3. Stochastic weighted selection
    const idx = weightedSelectIndex(weights, rng);
    const entry = candidates[idx]!;

    // 4. Cast participants (spotlight-fair, thread-aware)
    const participantIds = selectParticipants(entry, agents, this.fatigue, activeThreads, rng, inputs.socialTie);

    // 5. Pick location (diversity-weighted)
    const participantLocations = new Set<LocationId>();
    for (const a of agents) {
      if (participantIds.includes(a.profile.agentId)) participantLocations.add(a.state.currentLocationId);
    }
    const location = selectLocation(locations, this.fatigue, clock.phaseIndex, rng, participantLocations);

    // 6. Compose situation string (invitation, no outcome)
    const situation = composeSituation(entry.sceneType, clock.phase);

    // 7. Emit SceneFrame — frozen, no outcome fields
    return createSceneFrame({
      sceneId: makeSceneId(`orchestrator-scene-${++this.sceneCounter}`),
      sceneType: entry.sceneType,
      location,
      participantIds,
      situation,
      constraints: [],
      proposedBy: 'orchestrator',
      createdAt: clock,
    });
  }

  /**
   * Exposes composite weights for every phase-eligible scene type at the
   * current moment — useful for testing and debugging.
   * Does NOT change any state.
   */
  computeWeights(inputs: OrchestratorInputs): ReadonlyMap<SceneType, number> {
    const { clock, metrics } = inputs;
    const activeThreads = this.getOpenThreads();
    const result = new Map<SceneType, number>();

    for (const e of SCENE_CATALOG) {
      if (e.suitablePhases.length > 0 && !e.suitablePhases.includes(clock.phase)) continue;
      let w = e.baseWeight;
      w *= computeThreadPull(e, activeThreads);
      w *= computeStateBias(e, metrics);
      w *= computeDiversityBonus(e, this.fatigue);
      w /= computeFatiguePenalty(e, this.fatigue, clock.phaseIndex);
      result.set(e.sceneType, Math.max(0.001, w));
    }

    return result;
  }

  // ----------------------------------------------------------
  // Observation (read-only — never mutates SceneOutcome)
  // ----------------------------------------------------------

  /**
   * Update fatigue ledgers from a resolved SceneOutcome.
   * SceneOutcome is never modified.
   */
  observe(outcome: SceneOutcome): void {
    const theme = this.lookupTheme(outcome.sceneType);
    const rec: RecentSceneRecord = {
      sceneType: outcome.sceneType,
      theme,
      participantIds: [...outcome.participantIds],
      locationId: outcome.location,
      phaseIndex: outcome.endedAt.phaseIndex,
    };
    this.fatigue.record(rec);
  }

  // ----------------------------------------------------------
  // Open-Thread management
  // ----------------------------------------------------------

  openThread(thread: OpenThread): void {
    this.threads.push(thread);
  }

  advanceThread(threadId: string): void {
    const i = this.threads.findIndex((t) => t.threadId === threadId);
    if (i < 0) return;
    const t = this.threads[i]!;
    this.threads[i] = { ...t, status: 'advancing', heat: Math.min(1, t.heat + 0.1) };
  }

  resolveThread(threadId: string): void {
    const i = this.threads.findIndex((t) => t.threadId === threadId);
    if (i < 0) return;
    this.threads[i] = { ...this.threads[i]!, status: 'resolved-by-agents' };
  }

  getOpenThreads(): readonly OpenThread[] {
    return this.threads.filter(
      (t) => t.status === 'open' || t.status === 'advancing',
    );
  }

  // ----------------------------------------------------------
  // State inspection (for testing + future serialization)
  // ----------------------------------------------------------

  getFatigue(): FatigueLedger {
    return this.fatigue;
  }

  // ----------------------------------------------------------
  // Serialization (P6 hook — not yet called in P4)
  // ----------------------------------------------------------

  serialize(): SerializedOrchestratorState {
    return {
      fatigue: this.fatigue.serialize(),
      threads: [...this.threads],
      sceneCounter: this.sceneCounter,
    };
  }

  rehydrate(state: SerializedOrchestratorState): void {
    this.fatigue.rehydrate(state.fatigue);
    this.threads.length = 0;
    this.threads.push(...state.threads);
    this.sceneCounter = state.sceneCounter;
  }

  // ----------------------------------------------------------
  // Private helpers
  // ----------------------------------------------------------

  private lookupTheme(sceneType: SceneType): SceneTheme {
    return SCENE_CATALOG.find((e) => e.sceneType === sceneType)?.theme ?? 'social';
  }
}
