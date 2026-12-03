import { ActionType, AgentId, DistrictId, LocationId, makeLocationId, makeTownId, PHASES } from '../domain/types.js';
import { AgentProfile, AgentState } from '../domain/agent.js';
import { PhaseClock } from '../domain/phase-clock.js';
import { Relationship } from '../domain/relationship.js';
import {
  AgentDecision,
  SceneFrame,
  SceneOutcome,
  createSceneOutcome,
  createProposedDeltas,
  RelationshipShift,
  SocietyEffect,
  MemoryEvent,
} from '../domain/scene.js';
import { SceneEngine } from '../engines/scene/scene-engine.js';
import { TownOrchestrator, AgentEntry, OrchestratorInputs } from '../engines/orchestrator/town-orchestrator.js';
import { MemoryEngine } from '../engines/memory/memory-engine.js';
import { RelationshipEngine } from '../engines/relationship/relationship-engine.js';
import { SocietyEngine } from '../engines/society/society-engine.js';
import { ElectionEngine } from '../engines/election/election-engine.js';
import { GuildInfluenceEngine } from '../engines/guild/guild-influence-engine.js';
import { LifecycleEngine } from '../engines/lifecycle/lifecycle-engine.js';
import { WorldOrchestrator } from '../engines/orchestrator/world-orchestrator.js';
import { ContextAssembler } from '../engines/agent-decision/context-assembler.js';
import { DeterministicFallbackEngine } from '../engines/agent-decision/deterministic-fallback.js';
import { DEFAULT_WORLD_CONFIG, WorldConfig, createTownSlice } from '../domain/world-state.js';
import { GuildState } from '../domain/guild.js';
import { SecretOrgState, AnyOrgState } from '../domain/organization.js';
import { ObserverEventBus, ObserverEvent, ObserverEventKind } from './observer-event.js';
import { createSeededRng } from '../rng/seeded-rng.js';
import { HistoricalEventEngine } from '../history/historical-event-engine.js';
import type { SerializedSceneState } from '../engines/scene/scene-engine.js';
import type { SerializedOrchestratorState } from '../engines/orchestrator/town-orchestrator.js';
import type { SerializedMemoryState } from '../engines/memory/memory-engine.js';
import type { SerializedRelationshipState } from '../engines/relationship/relationship-engine.js';
import type { SerializedSocietyState } from '../engines/society/society-engine.js';
import type { SerializedElectionState } from '../engines/election/election-engine.js';
import type { SerializedGuildInfluenceState } from '../engines/guild/guild-influence-engine.js';
import type { SerializedLifecycleState } from '../engines/lifecycle/lifecycle-engine.js';
import type { SerializedObserverEvents } from './observer-event.js';
import type { SerializedHistoricalState } from '../history/historical-event-engine.js';
import { District } from '../domain/district.js';
import { EducationEngine, SerializedEducationState } from '../engines/education/education-engine.js';
import { MarketEngine, SerializedMarketState } from '../engines/market/market-engine.js';
import { CourtEngine, SerializedCourtState } from '../engines/court/court-engine.js';
import { ProjectEngine, SerializedProjectState } from '../engines/project/project-engine.js';
import { BorsaEngine, SerializedBorsaState } from '../engines/borsa/borsa-engine.js';
import { OyunEngine, SerializedOyunState } from '../engines/oyun/oyun-engine.js';
import { KrizEngine, SerializedKrizState } from '../engines/kriz/kriz-engine.js';
import { LabEngine, SerializedLabState } from '../engines/lab/lab-engine.js';
// Kasaba 2.0 (2026-12-03): okul + bilgi yarışması, Kasaba TV, yeni bölgeler + turist rehberi, sipariş
import { YarismaEngine, SerializedYarismaState, Word } from '../engines/yarisma/yarisma-engine.js';
import { TvEngine, SerializedTvState } from '../engines/tv/tv-engine.js';
import { TurizmEngine, SerializedTurizmState, Phrase } from '../engines/turizm/turizm-engine.js';
import { SiparisEngine, SerializedSiparisState } from '../engines/siparis/siparis-engine.js';
import {
  districtLocations, locationNameTr, SCENE_LABEL_TR, PHASE_LABEL_TR, sceneLabelTr, townNameTr,
} from '../world/location-names.js';
export { SCENE_LABEL_TR, PHASE_LABEL_TR, sceneLabelTr, townNameTr };

// ============================================================
// Scene type → synthetic society effects
// ============================================================

// Antagonistic pairs: peaceful scenes lower unrest; conflict raises it.
// This prevents runaway saturation of all metrics simultaneously.
const SCENE_SOCIETY_EFFECTS: Record<string, readonly SocietyEffect[]> = {
  Conversation:    [
    { effectType: 'stability', description: 'Dialogue builds trust',            magnitude:  0.005 },
    { effectType: 'unrest',    description: 'Dialogue de-escalates tensions',   magnitude: -0.008 },
  ],
  SocialGathering: [
    { effectType: 'stability',  description: 'Community bonds form',             magnitude:  0.006 },
    { effectType: 'prosperity', description: 'Economic activity',                magnitude:  0.003 },
    { effectType: 'unrest',     description: 'Community cohesion reduces friction', magnitude: -0.007 },
  ],
  CouncilMeeting:  [
    { effectType: 'stability', description: 'Governance affirmed',              magnitude:  0.012 },
    { effectType: 'unrest',    description: 'Decisions reduce uncertainty',     magnitude: -0.012 },
  ],
  Conflict:        [
    { effectType: 'unrest',     description: 'Tensions escalate',               magnitude:  0.025 },
    { effectType: 'stability',  description: 'Order strained',                  magnitude: -0.018 },
    { effectType: 'prosperity', description: 'Conflict disrupts commerce',      magnitude: -0.008 },
  ],
  Negotiation:     [
    { effectType: 'stability', description: 'Compromise reached',               magnitude:  0.010 },
    { effectType: 'unrest',    description: 'Compromise reduces tension',       magnitude: -0.012 },
  ],
  Investigation:   [
    { effectType: 'corruption', description: 'Scrutiny applied',                magnitude: -0.010 },
    { effectType: 'unrest',     description: 'Investigation creates uncertainty', magnitude:  0.006 },
  ],
  ElectionDebate:  [
    { effectType: 'unrest',    description: 'Political tensions rise',          magnitude:  0.012 },
    { effectType: 'stability', description: 'Democratic contest strains order', magnitude: -0.005 },
  ],
  PrivateMeeting:  [
    { effectType: 'stability', description: 'Back-channel deals',               magnitude:  0.004 },
    { effectType: 'unrest',    description: 'Private resolution eases tensions', magnitude: -0.005 },
  ],
  Announcement:    [
    { effectType: 'stability', description: 'Information shared',               magnitude:  0.006 },
    { effectType: 'unrest',    description: 'Transparency eases uncertainty',   magnitude: -0.006 },
  ],
  PublicEvent:     [
    { effectType: 'stability',  description: 'Public engagement',               magnitude:  0.008 },
    { effectType: 'prosperity', description: 'Economic activity',               magnitude:  0.006 },
    { effectType: 'unrest',     description: 'Public goodwill reduces friction', magnitude: -0.008 },
  ],
  Trade:           [
    { effectType: 'prosperity', description: 'Commerce flows',                  magnitude:  0.015 },
    { effectType: 'stability',  description: 'Trade builds interdependence',    magnitude:  0.004 },
  ],
};

function deriveSocietyEffects(sceneType: string): readonly SocietyEffect[] {
  return SCENE_SOCIETY_EFFECTS[sceneType] ?? [{ effectType: 'stability', description: 'Scene resolves', magnitude: 0.005 }];
}

// ============================================================
// Eylem tabanlı etkiler (2026-11-29)
// Önceden ilişki değişimi yalnız sahne türünden rastgele türetiliyordu: ajanın suçlaması ya da
// savunması hiçbir iz bırakmıyordu (Anayasa 1.2: sonuç ajan kararlarından doğmalı).
// Kenar anlamı: from → to = "from'un to hakkındaki görüşü". A, B'yi suçlarsa B'nin A'ya güveni düşer.
// ============================================================

interface ActionEffect {
  /** Muhatabın eylemi yapana bakışı (to → actor) */
  readonly trust: number;
  readonly affinity: number;
  /** Eylemi yapanın muhataba bakışı (actor → to) */
  readonly selfAffinity: number;
  readonly society?: { readonly effectType: string; readonly description: string; readonly magnitude: number };
  /** Muhatap için anının duygu yönü */
  readonly valence: number;
}

export const ACTION_EFFECTS: Readonly<Partial<Record<ActionType, ActionEffect>>> = {
  Speak:    { trust: 0.005, affinity: 0.01,  selfAffinity: 0.005, valence: 0.1 },
  Whisper:  { trust: 0.01,  affinity: 0.02,  selfAffinity: 0.01,  valence: 0.1 },
  Accuse:   { trust: -0.05, affinity: -0.05, selfAffinity: -0.02, valence: -0.5,
              society: { effectType: 'unrest', description: 'Açık suçlama', magnitude: 0.003 } },
  Defend:   { trust: 0.04,  affinity: 0.04,  selfAffinity: 0.02,  valence: 0.4 },
  Propose:  { trust: 0.01,  affinity: 0.005, selfAffinity: 0,     valence: 0.1,
              society: { effectType: 'stability', description: 'Yapıcı öneri', magnitude: 0.002 } },
  Agree:    { trust: 0.03,  affinity: 0.03,  selfAffinity: 0.02,  valence: 0.3 },
  Disagree: { trust: -0.01, affinity: -0.02, selfAffinity: -0.01, valence: -0.2 },
  Threaten: { trust: -0.07, affinity: -0.06, selfAffinity: -0.02, valence: -0.7,
              society: { effectType: 'unrest', description: 'Tehdit', magnitude: 0.004 } },
  Bribe:    { trust: -0.02, affinity: 0.02,  selfAffinity: 0,     valence: 0,
              society: { effectType: 'corruption', description: 'Rüşvet teklifi', magnitude: 0.004 } },
  Reveal:   { trust: 0.03,  affinity: 0.01,  selfAffinity: 0.01,  valence: 0.2 },
  // Aldatılan o an fark etmez: güveni bir süre artar (gizli niyet; kayıtta intent=deceptive)
  Deceive:  { trust: 0.01,  affinity: 0.005, selfAffinity: -0.01, valence: 0.05,
              society: { effectType: 'corruption', description: 'Aldatma', magnitude: 0.002 } },
};


const ELECTION_REASON_TR: Readonly<Record<string, string>> = {
  vacancy: 'başkanlık boş', term_limit: 'görev süresi doldu', crisis: 'kriz',
};


const r3 = (x: number): number => Math.round(x * 1000) / 1000;

/**
 * İlişki ölçeği: kasabada günde dört sahne ve 70+ kişi var; bir ikili yılda ancak 10-15 kez
 * karşılaşıyor. Ölçek 1'de 1200 adımda tek bir dostluk ya da düşmanlık oluşmuyordu (hepsi "Neutral").
 */
export const RELATIONSHIP_SCALE = 3;

/** Kaç kişiye bir sahne (fazda sahne sayısı = round(nüfus / POP_PER_SCENE), en az 1) */
export const POP_PER_SCENE = 45;
/** Bir fazda en çok kaç sahne (188 kişide 4) */
export const MAX_SCENES = 6;

/** İş arkadaşlığının tanışıklığa katkısı (socialTie) */
export const WORKPLACE_TIE = 1;

/** Sahneye çağrılabilme yaşı */
export const ADULT_AGE = 16;
const BIRTH_PLACES = ['hastane', 'acil', 'hospital', 'konut'];
const BABY_NAMES = ['Deniz', 'Ada', 'Ege', 'Elif', 'Yusuf', 'Zeynep', 'Kerem', 'Defne', 'Alp', 'Nehir', 'Can', 'Asya', 'Umut', 'Lale', 'Arda', 'Mira'];
const BABY_SURNAMES = ['Yılmaz', 'Kaya', 'Demir', 'Şahin', 'Çelik', 'Aydın', 'Özkan', 'Arslan'];

/** Mahalle yerel etki çarpanı (SocietyEngine'in %20'sini tam güce çıkarır) */
export const DISTRICT_LOCAL_SCALE = 5;
/** Mahallenin her sahnede kasaba geneline yaklaşma payı */
export const DISTRICT_DIFFUSION = 0.0015;

function deriveRelationshipShifts(
  actions: readonly AgentDecision[],
  rng: () => number,
): readonly RelationshipShift[] {
  const acc = new Map<string, { from: AgentId; to: AgentId; trust: number; affinity: number }>();
  const add = (from: AgentId, to: AgentId, t: number, a: number) => {
    if (from === to) return;
    const k = `${from}->${to}`;
    const cur = acc.get(k) ?? { from, to, trust: 0, affinity: 0 };
    cur.trust += t; cur.affinity += a;
    acc.set(k, cur);
  };
  for (const act of actions) {
    const eff = ACTION_EFFECTS[act.actionType];
    if (!eff) continue;
    for (const target of act.targets) {
      const j = (0.8 + rng() * 0.4) * RELATIONSHIP_SCALE; // ±%20 oynama: aynı eylem her ilişkide birebir aynı iz bırakmasın
      add(target, act.agentId, eff.trust * j, eff.affinity * j);
      add(act.agentId, target, 0, eff.selfAffinity * j);
    }
  }
  return Object.freeze([...acc.values()]
    .map(v => ({ fromAgentId: v.from, toAgentId: v.to, trustDelta: r3(v.trust), affinityDelta: r3(v.affinity) }))
    .filter(v => v.trustDelta !== 0 || v.affinityDelta !== 0));
}

/**
 * Toplum geri beslemesi (2026-11-29). Önceden etkiler doğrusal toplanıyordu: 400 adımda istikrar 1'e
 * yapışıyor, huzursuzluk 0'a iniyordu (yalnız olumlu sahneler birikiyordu). İki kural:
 * 1) Azalan getiri: sınıra yaklaştıkça aynı olay daha az iter (olumlu etki × (1 − x), olumsuz × x).
 * 2) Bağlantılar: huzursuzluk ve yolsuzluk istikrarı aşındırır, düzensizlik huzursuzluk doğurur,
 *    yolsuzluk kendiliğinden yavaşça açığa çıkar. Sayılar açık, katsayılar aşağıda.
 */
export const SOCIETY_FEEDBACK = Object.freeze({
  unrestErodesStability: 0.008,
  corruptionErodesStability: 0.004,
  corruptionFeedsUnrest: 0.002,
  disorderFeedsUnrest: 0.004,
  corruptionExposure: 0.003,
});

function softenEffects(effects: readonly SocietyEffect[], m: Readonly<Record<string, number>>): SocietyEffect[] {
  return effects.map(e => {
    const x = m[e.effectType];
    if (x === undefined) return e;
    const k = e.magnitude >= 0 ? 1 - x : x;
    return { ...e, magnitude: Math.round(e.magnitude * k * 1e6) / 1e6 };
  });
}

function feedbackEffects(m: Readonly<Record<string, number>>): SocietyEffect[] {
  const f = SOCIETY_FEEDBACK;
  const s = m['stability'] ?? 0.5, u = m['unrest'] ?? 0, c = m['corruption'] ?? 0;
  const out: SocietyEffect[] = [
    { effectType: 'stability', description: 'Huzursuzluk ve yolsuzluk düzeni aşındırıyor',
      magnitude: -(f.unrestErodesStability * u + f.corruptionErodesStability * c) },
    { effectType: 'unrest', description: 'Düzensizlik ve yolsuzluk huzursuzluk doğuruyor',
      magnitude: f.disorderFeedsUnrest * (1 - s) + f.corruptionFeedsUnrest * c },
    { effectType: 'corruption', description: 'Yolsuzluk zamanla açığa çıkıyor',
      magnitude: -f.corruptionExposure * c },
  ];
  return out.map(e => ({ ...e, magnitude: Math.round(e.magnitude * 1e6) / 1e6 })).filter(e => e.magnitude !== 0);
}

function deriveActionSocietyEffects(actions: readonly AgentDecision[]): SocietyEffect[] {
  const out: SocietyEffect[] = [];
  for (const act of actions) {
    const eff = ACTION_EFFECTS[act.actionType];
    if (eff?.society && act.targets.length > 0) out.push(eff.society);
  }
  return out;
}

function deriveMemoryEvents(
  participantIds: readonly AgentId[],
  sceneType: string,
  locationId: LocationId,
  clock: PhaseClock,
  actions: readonly AgentDecision[],
): readonly MemoryEvent[] {
  const when = `${clock.day}. gün ${PHASE_LABEL_TR[clock.phase] ?? clock.phase}`;
  const scene = SCENE_LABEL_TR[sceneType] ?? sceneType;
  return participantIds.map(agentId => {
    const own = actions.filter(a => a.agentId === agentId).map(a => a.content);
    const toMe = actions.filter(a => a.targets.includes(agentId));
    let valence = sceneType === 'Conflict' ? -0.3 : 0.2;
    let importance = sceneType === 'Conflict' ? 0.7 : 0.4;
    for (const a of toMe) {
      const v = ACTION_EFFECTS[a.actionType]?.valence ?? 0;
      valence += v * 0.5;
      if (v <= -0.5) importance = Math.max(importance, 0.8); // suçlanmak/tehdit edilmek akılda kalır
    }
    const parts = [`${when}, ${locationId}: ${scene}.`, ...own, ...toMe.map(a => a.content)];
    return Object.freeze({
      agentId,
      description: [...new Set(parts)].join(' '),
      importance: r3(Math.min(1, importance)),
      memoryType: 'event',
      emotionalValence: r3(Math.max(-1, Math.min(1, valence))),
    });
  });
}

// ============================================================
// SimulationRunnerStatus
// ============================================================

export interface SimulationRunnerStatus {
  readonly clock: PhaseClock;
  readonly totalPhases: number;
  readonly totalAgents: number;
  readonly livingAgents: number;
  readonly founderCount: number;
  readonly birthsTotal: number;
  readonly deathsTotal: number;
  readonly activeTownName: string;
  readonly societyMetrics: { stability: number; prosperity: number; unrest: number; corruption: number };
  readonly memoryCount: number;
  readonly relationshipCount: number;
  readonly electionCount: number;
  readonly activeOrganizationCount: number;
}

export const RUNNER_STATE_VERSION = 1;

export interface SerializedRunnerState {
  readonly runnerVersion: number;
  readonly seedOffset: number;
  readonly locations: readonly LocationId[];
  readonly counters: {
    readonly phaseCount: number;
    readonly birthsTotal: number;
    readonly deathsTotal: number;
    readonly electionsTotal?: number;
    readonly currentMayorId: AgentId | null;
    readonly mayorPhasesServed: number;
    readonly crisisStartPhase: number | null;
    readonly electionCooldownUntilPhase: number;
    readonly departed?: readonly (readonly [AgentId, string])[];
    readonly arrivalsTotal?: number;
  };
  readonly agentProfiles: readonly AgentProfile[];
  readonly agentStates: readonly AgentState[];
  readonly districts: readonly District[];
  readonly lastOrgEventPhase: readonly (readonly [string, number])[];
  readonly lastFrame: SceneFrame | null;
  readonly lastOutcome: SceneOutcome | null;
  readonly engines: {
    readonly scene: SerializedSceneState;
    readonly orchestrator: SerializedOrchestratorState;
    readonly memory: SerializedMemoryState;
    readonly relationship: SerializedRelationshipState;
    readonly society: SerializedSocietyState;
    readonly election: SerializedElectionState;
    readonly guild: SerializedGuildInfluenceState;
    readonly lifecycle: SerializedLifecycleState;
  };
  readonly events: SerializedObserverEvents;
  readonly history: SerializedHistoricalState | null;
  readonly education?: SerializedEducationState | null;
  readonly market?: SerializedMarketState | null;
  readonly court?: SerializedCourtState | null;
  readonly projects?: SerializedProjectState | null;
  readonly borsa?: (SerializedBorsaState & { lastDay?: number }) | null;
  readonly oyun?: SerializedOyunState | null;
  readonly kriz?: SerializedKrizState | null;
  readonly lab?: SerializedLabState | null;
  readonly yarisma?: SerializedYarismaState | null;
  readonly tv?: SerializedTvState | null;
  readonly turizm?: SerializedTurizmState | null;
  readonly siparis?: SerializedSiparisState | null;
}

export interface SimulationStepResult {
  readonly clock: PhaseClock;
  readonly frame: SceneFrame;
  readonly outcome: SceneOutcome;
  /** P25: aynı fazın yan sahneleri (kalabalık kasabada) */
  readonly extras?: readonly { readonly frame: SceneFrame; readonly outcome: SceneOutcome }[];
}

// ============================================================
// SimulationRunner
// ============================================================

/**
 * SimulationRunner — integrates all P17 engines and runs phases end-to-end.
 *
 * This class is the single wiring point between:
 * - SceneEngine (clock + scene resolution)
 * - TownOrchestrator (scene selection)
 * - DeterministicFallbackEngine (agent decisions, no LLM required)
 * - MemoryEngine, RelationshipEngine, SocietyEngine, ElectionEngine
 * - GuildInfluenceEngine, LifecycleEngine, WorldOrchestrator
 *
 * All steps per phase:
 *   1. Advance clock
 *   2. Select scene via TownOrchestrator
 *   3. Generate decisions via DeterministicFallbackEngine
 *   4. Resolve scene into SceneOutcome (with derived effects)
 *   5. Propagate to all downstream engines
 *   6. Lifecycle checks (births/deaths)
 *   7. Election trigger checks
 *   8. Emit ObserverEvents
 */
export class SimulationRunner {
  // Engines
  private readonly sceneEngine: SceneEngine;
  private readonly orchestrator: TownOrchestrator;
  private readonly memoryEngine: MemoryEngine;
  private readonly relationshipEngine: RelationshipEngine;
  private readonly societyEngine: SocietyEngine;
  private readonly electionEngine: ElectionEngine;
  private readonly guildEngine: GuildInfluenceEngine;
  private readonly lifecycleEngine: LifecycleEngine;
  private readonly worldOrchestrator: WorldOrchestrator;
  private readonly assembler: ContextAssembler;
  private readonly fallback: DeterministicFallbackEngine;

  // Agent state
  private readonly agentProfiles: Map<AgentId, AgentProfile>;
  private readonly agentStates: Map<AgentId, AgentState>;
  private readonly workplace: Map<AgentId, LocationId>;
  private readonly routineEnabled: boolean;
  private readonly founderIds: ReadonlySet<AgentId>;

  // Org state
  private readonly secretOrgs: readonly SecretOrgState[];

  // Locations
  private readonly locations: readonly LocationId[];

  // Config
  private readonly config: WorldConfig;

  // Mahalleler (değişen durum) ve mekân → mahalle eşlemesi
  private districts: District[];
  private readonly locationToDistrict: ReadonlyMap<LocationId, DistrictId>;

  // P23: okul ve kütüphane (isteğe bağlı)
  private readonly education: EducationEngine | undefined;
  private readonly market: MarketEngine | undefined;
  private readonly court: CourtEngine | undefined;
  private readonly projects: ProjectEngine | undefined;
  private readonly borsa: BorsaEngine | undefined;
  private readonly oyun: OyunEngine | undefined;
  private readonly kriz: KrizEngine | undefined;
  private readonly lab: LabEngine | undefined;
  private readonly yarisma: YarismaEngine | undefined;
  private readonly tv: TvEngine | undefined;
  private readonly turizm: TurizmEngine | undefined;
  private readonly siparis: SiparisEngine | undefined;

  // Dünya tohumu (tüm rastgele seçimlere eklenir)
  private readonly seedOffset: number;

  // Counters
  private phaseCount = 0;
  private birthsTotal = 0;
  /** İlçe (2026-12-04): başka kasabaya taşınan → gittiği yer (yaşıyor ama bu kasabada değil) */
  private departed = new Map<AgentId, string>();
  private arrivalsTotal = 0;
  private deathsTotal = 0;
  private electionsTotal = 0;

  // Election / governance tracking (synthetic TownSlice for trigger checks)
  private currentMayorId: AgentId | null = null;
  private mayorPhasesServed = 0;
  private crisisStartPhase: number | undefined;
  private electionCooldownUntilPhase = 0;

  // Event bus
  readonly events: ObserverEventBus;

  // Historical narrative engine (optional)
  private readonly historicalEngine: HistoricalEventEngine | undefined;

  // Rate-limit tracker for org activity events (orgId → last emission phase)
  private readonly lastOrgEventPhase = new Map<string, number>();

  // Last scene info (for observer)
  private lastFrame: SceneFrame | undefined;
  private lastOutcome: SceneOutcome | undefined;

  constructor(params: {
    agentEntries: readonly AgentEntry[];
    guilds?: readonly GuildState[];
    secretOrgs?: readonly SecretOrgState[];
    founderIds?: ReadonlySet<AgentId>;
    locations?: readonly LocationId[];
    config?: Partial<WorldConfig>;
    historicalEngine?: HistoricalEventEngine;
    /** Dünya tohumu: aynı tohum aynı tarihi, farklı tohum farklı tarihi verir (varsayılan 0) */
    seed?: number;
    /**
     * Kasabanın mahalleleri. Verilirse sahneler mahallelerin kendi mekânlarında geçer ve her
     * mahallenin refahı/huzursuzluğu orada olan sahnelerle değişir (önceden mahalleler yalnız
     * haritada duruyordu; sahneler 9 genel mekânda kuruluyordu).
     */
    districts?: readonly District[];
    /** P23: okul ve kütüphane motoru (öğretmen/öğrenci/kütüphaneci olan dünyalarda) */
    education?: boolean;
    /** P29: Oyun Kulübü (Türk daması turnuvası; ağır, yalnız istenince — kurgu dışa aktarımı açar) */
    games?: boolean;
    /** Kasaba 2.0: Lexi'nin sözlüğü (günün kelimesi, kelime kartları) ve kalıp defteri (turist rehberi); yoksa boş */
    language?: { readonly words: readonly Word[]; readonly phrases: readonly Phrase[] };
  }) {
    this.education = params.education ? new EducationEngine() : undefined;
    // P24: kasaba kurumları okul bayrağıyla birlikte açılır (pazar + matematik, adliye)
    this.market = params.education ? new MarketEngine() : undefined;
    this.court = params.education ? new CourtEngine() : undefined;
    // P26: proje ekipleri ve yönetim (Mike için)
    this.projects = params.education ? new ProjectEngine() : undefined;
    // P28: kasaba borsası (EK BOT için)
    this.borsa = params.education ? new BorsaEngine() : undefined;
    // P29: oyun kulübü (Orion alt ajanları Türk daması turnuvasında)
    this.oyun = params.education && params.games ? new OyunEngine() : undefined;
    // P30: kriz masası (sınırlı kaynakla öncelik), P31: laboratuvar (bilimsel yöntem)
    this.kriz = params.education ? new KrizEngine() : undefined;
    this.lab = params.education ? new LabEngine() : undefined;
    // Kasaba 2.0 (2026-12-03)
    this.yarisma = params.education ? new YarismaEngine(params.language?.words ?? []) : undefined;
    this.tv = params.education ? new TvEngine(params.language?.words ?? []) : undefined;
    this.turizm = params.education ? new TurizmEngine(params.language?.phrases ?? []) : undefined;
    this.siparis = params.education ? new SiparisEngine() : undefined;
    this.seedOffset = Math.trunc(params.seed ?? 0) * 1_000_003;
    this.config = Object.freeze({ ...DEFAULT_WORLD_CONFIG, ...(params.config ?? {}) });
    this.districts = params.districts ? [...params.districts] : [];
    this.locationToDistrict = new Map(
      this.districts.flatMap(d => d.locationIds.map(l => [l, d.districtId] as const)),
    );
    this.locations = params.locations
      ?? (this.districts.length > 0 ? districtLocations(this.districts) : DEFAULT_LOCATIONS);
    this.secretOrgs = params.secretOrgs ?? [];
    this.founderIds = params.founderIds ?? new Set();
    this.events = new ObserverEventBus();
    this.historicalEngine = params.historicalEngine;

    // Initialize agent maps
    this.agentProfiles = new Map(params.agentEntries.map(e => [e.profile.agentId, e.profile]));
    this.agentStates = new Map(params.agentEntries.map(e => [e.state.agentId, e.state]));
    // İş yeri: dünya verisindeki başlangıç yeri (sahne yerleri değiştikçe bu değişmez)
    this.workplace = new Map(params.agentEntries.map(e => [e.state.agentId, e.state.currentLocationId]));
    // Günlük düzen yalnız evi (konut) olan dünyada (ŞAFAK); eski 9 genel mekânlı dünyalar eskisi gibi
    this.routineEnabled = (params.locations ?? (params.districts?.length ? districtLocations([...params.districts]) : DEFAULT_LOCATIONS))
      .some(l => (l as string) === 'konut');

    // Initialize engines
    this.sceneEngine = new SceneEngine();
    this.orchestrator = new TownOrchestrator();
    this.memoryEngine = new MemoryEngine();
    this.relationshipEngine = new RelationshipEngine();
    this.societyEngine = new SocietyEngine();
    this.electionEngine = new ElectionEngine();
    this.guildEngine = new GuildInfluenceEngine(params.guilds ?? []);

    // Collect initial ages from world data (via optional initialAge field on AgentEntry)
    const initialAges = new Map<AgentId, number>();
    for (const entry of params.agentEntries) {
      const age = (entry as { initialAge?: number }).initialAge;
      if (typeof age === 'number') initialAges.set(entry.profile.agentId, age);
    }
    this.lifecycleEngine = new LifecycleEngine({
      config: this.config,
      protectedIds: params.founderIds,
      initialAges,
    });
    this.worldOrchestrator = new WorldOrchestrator();
    this.assembler = new ContextAssembler(this.memoryEngine, this.relationshipEngine, this.societyEngine);
    this.fallback = new DeterministicFallbackEngine();
    this.projects?.setWorkplaces(this.workplace);
  }

  // ----------------------------------------------------------
  // Phase execution
  // ----------------------------------------------------------

  stepPhase(): SimulationStepResult {
    // 1. Advance clock
    const clock = this.sceneEngine.stepPhase();
    const phaseIndex = clock.phaseIndex;
    this.phaseCount++;

    // 2. Build alive agent entries
    const agentEntries = this.buildAgentEntries();

    // 3–8, 12–14. Sahneler. P25: nüfusa göre fazda birden çok sahne (yaklaşık POP_PER_SCENE kişiye bir sahne).
    // 188 kişilik kasabada tek sahneyle bir ikili 300 günde en çok ~10 kez karşılaşıyor, hiç ilişki oluşmuyordu.
    // Sahibin önerisi (2026-12-01): aynı anda birkaç sahne, FARKLI yerlerde ve farklı kişilerle (biri aynı anda iki
    // yerde olamaz). Sahne sayısı nüfusa göre, en çok MAX_SCENES.
    const sceneCount = this.config.scenesPerPhase
      ?? Math.min(MAX_SCENES, Math.max(1, Math.round(agentEntries.length / POP_PER_SCENE)));
    const scenes: { frame: SceneFrame; outcome: SceneOutcome }[] = [];
    const busy = new Set<AgentId>();
    const usedLoc = new Set<LocationId>();
    if (this.routineEnabled) {
      // P26: sahne, o vakit bir yerde GERÇEKTEN bulunanlarla kurulur (günlük düzen: ev/iş/okul/akşam/gece)
      const placed = this.applyRoutine(clock, agentEntries);
      const rng = createSeededRng(this.phaseCount * 7717 + 3 + this.seedOffset);
      for (let k = 0; k < sceneCount; k++) {
        const byLoc = new Map<LocationId, AgentEntry[]>();
        for (const e of placed) {
          if (busy.has(e.profile.agentId) || usedLoc.has(e.state.currentLocationId)) continue;
          const arr = byLoc.get(e.state.currentLocationId) ?? [];
          arr.push(e);
          byLoc.set(e.state.currentLocationId, arr);
        }
        const cands = [...byLoc.entries()].filter(([, a]) => a.length >= 2).sort((x, y) => (x[0] < y[0] ? -1 : 1));
        if (cands.length === 0) break;
        // Kalabalık yer daha çok sahne çıkarır ama yorgunluk (aynı yer üst üste) orkestratörde
        const total = cands.reduce((s2, [, a]) => s2 + Math.sqrt(a.length), 0);
        let r = rng() * total;
        let pick = cands[cands.length - 1]!;
        for (const c of cands) { r -= Math.sqrt(c[1].length); if (r <= 0) { pick = c; break; } }
        const sc = this.runScene(clock, phaseIndex, pick[1], k, [pick[0]]);
        for (const id of sc.frame.participantIds) busy.add(id);
        usedLoc.add(sc.frame.location);
        scenes.push(sc);
      }
    }
    if (scenes.length === 0) for (let k = 0; k < sceneCount; k++) {
      const free = agentEntries.filter(e => !busy.has(e.profile.agentId));
      const locs = this.locations.filter(l => !usedLoc.has(l));
      if (free.length < 2 || locs.length === 0) break;
      const sc = this.runScene(clock, phaseIndex, k === 0 ? agentEntries : free, k, k === 0 ? undefined : locs);
      for (const id of sc.frame.participantIds) busy.add(id);
      usedLoc.add(sc.frame.location);
      scenes.push(sc);
    }
    const { frame, outcome } = scenes[0]!;

    // 9. Lifecycle checks
    this.runLifecycleChecks(clock);

    // 10. Age increment (once per simulated year)
    if (this.phaseCount % this.config.phasesPerYear === 0) {
      for (const agentId of this.agentProfiles.keys()) {
        const state = this.agentStates.get(agentId);
        if (state?.isAlive) this.lifecycleEngine.incrementAge(agentId);
      }
    }

    // 11. Election trigger checks
    this.checkElectionTriggers(clock);

    // 15. Okul ve kütüphane (P23): ders, okuma, özet, kulüp — sahnelerden ayrı, sabit sınıfla
    if (this.education) {
      const eduAgents = [...this.agentProfiles.values()].map(profile => ({
        profile, state: this.agentStates.get(profile.agentId)!, age: this.lifecycleEngine.getAge(profile.agentId),
      })).filter(a => a.state);
      const eduRng = createSeededRng(clock.phaseIndex * 104729 + 17 + this.seedOffset);
      for (const ev of this.education.step({ clock, agents: eduAgents, rng: eduRng })) {
        this.emitEvent(ev.kind, phaseIndex, ev.summary, { agentIds: [...ev.agentIds], locationId: ev.locationId });
      }
      // P24: pazar + matematik dersi; adliye (sahne çıktısından şikâyet, sabah duruşma)
      const byId = new Map(eduAgents.map(a => [a.profile.agentId, a] as const));
      const evs = [
        ...(this.market?.step({ clock, agents: eduAgents, rng: createSeededRng(clock.phaseIndex * 130363 + 29 + this.seedOffset) }) ?? []),
        ...scenes.flatMap((sc, k) => this.court?.observe({ clock, outcome: sc.outcome, agents: byId,
          rng: createSeededRng(clock.phaseIndex * 155921 + 41 + this.seedOffset + k * 7_000_003),
          relationship: (a, b) => this.relationshipEngine.getRelationship(a, b) }) ?? []),
        ...(this.court?.step({ clock, agents: byId }) ?? []),
        ...(this.projects?.step({ clock, agents: eduAgents, rng: createSeededRng(clock.phaseIndex * 180181 + 53 + this.seedOffset) }) ?? []),
        ...(this.borsa?.step({ clock, agents: eduAgents, rng: createSeededRng(clock.phaseIndex * 190207 + 61 + this.seedOffset) }) ?? []),
        ...(this.oyun?.step({ clock, rng: createSeededRng(clock.phaseIndex * 200183 + 67 + this.seedOffset) }) ?? []),
        ...(this.kriz?.step({ clock, agents: eduAgents, rng: createSeededRng(clock.phaseIndex * 210209 + 71 + this.seedOffset) }) ?? []),
        ...(this.lab?.step({ clock, agents: eduAgents, rng: createSeededRng(clock.phaseIndex * 220217 + 73 + this.seedOffset) }) ?? []),
        ...(this.yarisma?.step({ clock, agents: eduAgents, rng: createSeededRng(clock.phaseIndex * 230203 + 79 + this.seedOffset) }) ?? []),
        ...(this.turizm?.step({ clock, agents: eduAgents, rng: createSeededRng(clock.phaseIndex * 240209 + 83 + this.seedOffset) }) ?? []),
        ...(this.siparis?.step({ clock, agents: eduAgents, rng: createSeededRng(clock.phaseIndex * 250223 + 89 + this.seedOffset) }) ?? []),
      ];
      for (const ev of evs) {
        this.emitEvent(ev.kind, phaseIndex, ev.summary, { agentIds: [...ev.agentIds], locationId: ev.locationId });
      }
      // Kasaba TV en son: akşam bülteni günün (bu fazınki dahil) olaylarını okur
      const dayNo = Math.floor(phaseIndex / PHASES.length);
      for (const ev of this.tv?.step({ clock, agents: eduAgents, rng: createSeededRng(clock.phaseIndex * 260231 + 97 + this.seedOffset),
        today: () => this.events.getAll().filter(e => Math.floor(e.phaseIndex / PHASES.length) === dayNo).map(e => ({ kind: e.kind, summary: e.summary })) }) ?? []) {
        this.emitEvent(ev.kind, phaseIndex, ev.summary, { agentIds: [...ev.agentIds], locationId: ev.locationId });
      }
    }

    return { clock, frame, outcome, extras: scenes.slice(1) };
  }

  /**
   * Bir sahne: seçim → kararlar → çözüm → motorlara yayılım → yer güncellemesi → olay. k=0 ana sahne (eski tohumlar:
   * tek sahneli kasabalar birebir eskisi gibi), k>0 aynı fazın yan sahneleri.
   */
  private runScene(clock: PhaseClock, phaseIndex: number, agentEntries: AgentEntry[], k: number,
    locations?: readonly LocationId[]): { frame: SceneFrame; outcome: SceneOutcome } {

    // 3. Select scene
    const inputs: OrchestratorInputs = {
      clock,
      metrics: this.societyEngine.getMetrics(),
      agents: agentEntries,
      locations: locations ?? this.locations,
      socialTie: (a, b) => {
        const ab = this.relationshipEngine.getRelationship(a, b);
        const ba = this.relationshipEngine.getRelationship(b, a);
        const mag = (r?: Relationship) => r ? (Math.abs(r.trust as number) + Math.abs(r.affinity as number)) / 2 : 0;
        // P25: iş arkadaşları (aynı iş yeri) birbirini tanır. 188 kişilik kasabada bir ikili yılda birkaç kez
        // karşılaşıyordu ve hiç dostluk/düşmanlık oluşmuyordu; insanlar en çok iş yerinde karşılaşır.
        const sameWork = this.workplace.get(a) !== undefined && this.workplace.get(a) === this.workplace.get(b);
        return Math.min(1, Math.max(mag(ab), mag(ba)) * 4 + (sameWork ? WORKPLACE_TIE : 0)); // 0,25 ortalama bağ = tam tanışıklık
      },
    };
    const frame = this.orchestrator.selectScene(inputs, this.phaseCount + this.seedOffset + k * 50_000_017);
    this.lastFrame = frame;

    // 4. Open scene session
    let session = this.sceneEngine.openScene(frame);

    // Build secret org lookup for context assembler
    const secretOrgLookup = this.buildSecretOrgLookup();

    // 5. Generate decisions for each participant
    const participantNames = new Map<AgentId, string>();
    for (const id of frame.participantIds) {
      const p = this.agentProfiles.get(id);
      if (p) participantNames.set(id, p.name);
    }
    for (let i = 0; i < frame.participantIds.length; i++) {
      const agentId = frame.participantIds[i]!;
      const profile = this.agentProfiles.get(agentId);
      const state = this.agentStates.get(agentId);
      if (!profile || !state || !state.isAlive) continue;

      const context = this.assembler.assemble(
        agentId, profile, state, frame, clock,
        [...session.decisions], // priorTurns
        secretOrgLookup,
      );
      const decision = this.fallback.generate({ ...context, participantNames }, this.phaseCount * 100 + i + this.seedOffset + k * 10_000_019);
      session = this.sceneEngine.recordDecision(session, decision);
    }

    // 6. Resolve scene
    const baseOutcome = this.sceneEngine.resolveScene(session);

    // 7. Enrich outcome with synthetic effects
    const rng = createSeededRng(this.phaseCount * 31337 + this.seedOffset + k * 20_000_003);
    const outcome = this.enrichOutcome(baseOutcome, frame, rng);
    this.lastOutcome = outcome;

    // 8. Propagate to downstream engines
    this.societyEngine.apply(outcome, clock);
    if (this.districts.length > 0) this.updateDistricts(outcome);
    this.memoryEngine.commit(outcome, clock);
    this.relationshipEngine.apply(outcome, clock);
    this.electionEngine.observe(outcome, clock);
    this.guildEngine.apply(outcome);
    this.orchestrator.observe(outcome);

    // 12. Update participant locations to the scene location
    for (const agentId of frame.participantIds) {
      const state = this.agentStates.get(agentId);
      if (state?.isAlive) {
        this.agentStates.set(agentId, Object.freeze({ ...state, currentLocationId: frame.location }));
      }
    }

    // 13. Emit scene event
    this.emitEvent('scene-resolved', phaseIndex,
      `${sceneLabelTr(frame.sceneType)} — ${locationNameTr(frame.location)} (${frame.participantIds.length} kişi)`,
      { agentIds: [...frame.participantIds], locationId: frame.location, sceneType: frame.sceneType },
    );

    // 14. Check if any secret org operatives participated in notable scenes
    this.checkOrgActivity(frame, clock);

    return { frame, outcome };
  }

  /**
   * İlçe (2026-12-04): göç. Gelen kişi doğumdaki gibi kayda girer (kimliği çağıran verir, eşsiz olmalı);
   * giden kişi bu kasabada artık yaşamaz (isAlive=false) ama ölmemiştir: gittiği yer `departed` kaydındadır.
   */
  admitAgent(entry: { readonly profile: AgentProfile; readonly state: AgentState }, age: number): void {
    const id = entry.profile.agentId;
    if (this.agentProfiles.has(id)) throw new Error(`kimlik zaten var: ${String(id)}`);
    this.agentProfiles.set(id, entry.profile);
    this.agentStates.set(id, entry.state);
    this.lifecycleEngine.setAge(id, age);
    this.arrivalsTotal++;
  }
  departAgent(id: AgentId, to: string): boolean {
    const st = this.agentStates.get(id);
    if (!st || !st.isAlive) return false;
    this.agentStates.set(id, Object.freeze({ ...st, isAlive: false }));
    this.departed.set(id, to);
    return true;
  }
  getDeparted(): ReadonlyMap<AgentId, string> { return this.departed; }
  getArrivalsTotal(): number { return this.arrivalsTotal; }
  getAgeOf(id: AgentId): number | undefined { return this.lifecycleEngine.getAge(id); }

  stepDay(): SimulationStepResult[] {
    const results: SimulationStepResult[] = [];
    for (let i = 0; i < 4; i++) {
      results.push(this.stepPhase());
    }
    return results;
  }

  stepPhases(n: number): SimulationStepResult[] {
    const results: SimulationStepResult[] = [];
    for (let i = 0; i < n; i++) {
      results.push(this.stepPhase());
    }
    return results;
  }

  // ----------------------------------------------------------
  // Status
  // ----------------------------------------------------------

  /**
   * Mahalle güncellemesi. SocietyEngine yerel etkiyi %20 uygular; 1200 adımda mahalleler ancak
   * ±0,01 oynuyor, kasaba huzursuzluğu 0,51 iken mahalleler başlangıç değerinde donuyordu.
   * Yerel olay tam güçle (DISTRICT_LOCAL_SCALE × %20) işlenir, sonra her mahalle kasaba geneline
   * yavaşça yaklaşır (DISTRICT_DIFFUSION): kasabanın havası mahallelere de siner.
   */
  private updateDistricts(outcome: SceneOutcome): void {
    const scaled = {
      ...outcome,
      proposedDeltas: {
        ...outcome.proposedDeltas,
        societyEffects: outcome.proposedDeltas.societyEffects.map(e => ({ ...e, magnitude: e.magnitude * DISTRICT_LOCAL_SCALE })),
      },
    } as SceneOutcome;
    const town = this.societyEngine.getMetrics();
    this.districts = this.societyEngine
      .applyDistrictEffects({ outcome: scaled, districts: this.districts, locationToDistrictId: this.locationToDistrict })
      .map(d => Object.freeze({
        ...d,
        prosperityIndex: r3(d.prosperityIndex + DISTRICT_DIFFUSION * (town.prosperity - d.prosperityIndex)),
        unrestIndex: r3(d.unrestIndex + DISTRICT_DIFFUSION * (town.unrest - d.unrestIndex)),
      }));
  }

  // ----------------------------------------------------------
  // Kayıt (P22): tam durum. Rastgele sayılar sayaçlardan türetildiği için geri yüklenen dünya,
  // hiç durmamış dünyayla adım adım aynı devam eder (test/p22/save-load.test.ts bağlar).
  // ----------------------------------------------------------

  serialize(): SerializedRunnerState {
    return {
      runnerVersion: RUNNER_STATE_VERSION,
      seedOffset: this.seedOffset,
      locations: [...this.locations],
      counters: {
        phaseCount: this.phaseCount, birthsTotal: this.birthsTotal, departed: [...this.departed], arrivalsTotal: this.arrivalsTotal, deathsTotal: this.deathsTotal, electionsTotal: this.electionsTotal,
        currentMayorId: this.currentMayorId, mayorPhasesServed: this.mayorPhasesServed,
        crisisStartPhase: this.crisisStartPhase ?? null, electionCooldownUntilPhase: this.electionCooldownUntilPhase,
      },
      agentProfiles: [...this.agentProfiles.values()],
      agentStates: [...this.agentStates.values()],
      districts: [...this.districts],
      lastOrgEventPhase: [...this.lastOrgEventPhase],
      lastFrame: this.lastFrame ?? null,
      lastOutcome: this.lastOutcome ?? null,
      engines: {
        scene: this.sceneEngine.serialize(),
        orchestrator: this.orchestrator.serialize(),
        memory: this.memoryEngine.serialize(),
        relationship: this.relationshipEngine.serialize(),
        society: this.societyEngine.serialize(),
        election: this.electionEngine.serialize(),
        guild: this.guildEngine.serialize(),
        lifecycle: this.lifecycleEngine.serialize(),
      },
      events: this.events.serialize(),
      history: this.historicalEngine?.serialize() ?? null,
      education: this.education?.serialize() ?? null,
      market: this.market?.serialize() ?? null,
      court: this.court?.serialize() ?? null,
      projects: this.projects?.serialize() ?? null,
      borsa: this.borsa?.serialize() ?? null,
      oyun: this.oyun?.serialize() ?? null,
      kriz: this.kriz?.serialize() ?? null,
      lab: this.lab?.serialize() ?? null,
      yarisma: this.yarisma?.serialize() ?? null,
      tv: this.tv?.serialize() ?? null,
      turizm: this.turizm?.serialize() ?? null,
      siparis: this.siparis?.serialize() ?? null,
    };
  }

  /**
   * Kaydı bu koşucuya yükler. Koşucu aynı dünya verisiyle (aynı tohum, aynı mekânlar) kurulmuş
   * olmalı; uymuyorsa hiçbir şey değiştirilmeden hata fırlatılır.
   */
  restore(state: SerializedRunnerState): void {
    if (state.runnerVersion !== RUNNER_STATE_VERSION) {
      throw new Error(`Kayıt sürümü uyumsuz: ${state.runnerVersion} (beklenen ${RUNNER_STATE_VERSION})`);
    }
    if (state.seedOffset !== this.seedOffset) throw new Error('Kayıt başka bir dünya tohumuna ait');
    if (state.locations.join('|') !== this.locations.join('|')) throw new Error('Kayıt başka bir kasabanın mekânlarına ait');
    this.phaseCount = state.counters.phaseCount;
    this.birthsTotal = state.counters.birthsTotal;
    this.departed = new Map(state.counters.departed ?? []);
    this.arrivalsTotal = state.counters.arrivalsTotal ?? 0;
    this.deathsTotal = state.counters.deathsTotal;
    this.electionsTotal = state.counters.electionsTotal ?? 0;
    this.currentMayorId = state.counters.currentMayorId;
    this.mayorPhasesServed = state.counters.mayorPhasesServed;
    this.crisisStartPhase = state.counters.crisisStartPhase ?? undefined;
    this.electionCooldownUntilPhase = state.counters.electionCooldownUntilPhase;
    this.agentProfiles.clear();
    for (const p of state.agentProfiles) this.agentProfiles.set(p.agentId, p);
    this.agentStates.clear();
    for (const st of state.agentStates) this.agentStates.set(st.agentId, st);
    this.districts = [...state.districts];
    this.lastOrgEventPhase.clear();
    for (const [k, v] of state.lastOrgEventPhase) this.lastOrgEventPhase.set(k, v);
    this.lastFrame = state.lastFrame ?? undefined;
    this.lastOutcome = state.lastOutcome ?? undefined;
    this.sceneEngine.rehydrate(state.engines.scene);
    this.orchestrator.rehydrate(state.engines.orchestrator);
    this.memoryEngine.rehydrate(state.engines.memory);
    this.relationshipEngine.rehydrate(state.engines.relationship);
    this.societyEngine.rehydrate(state.engines.society);
    this.electionEngine.rehydrate(state.engines.election);
    this.guildEngine.rehydrate(state.engines.guild);
    this.lifecycleEngine.rehydrate(state.engines.lifecycle);
    this.events.rehydrate(state.events);
    if (this.historicalEngine && state.history) this.historicalEngine.rehydrate(state.history);
    if (this.education && state.education) this.education.rehydrate(state.education);
    if (this.market && state.market) this.market.rehydrate(state.market);
    if (this.court && state.court) this.court.rehydrate(state.court);
    if (this.projects && state.projects) this.projects.rehydrate(state.projects);
    if (this.borsa && state.borsa) this.borsa.rehydrate(state.borsa);
    if (this.oyun && state.oyun) this.oyun.rehydrate(state.oyun);
    if (this.kriz && state.kriz) this.kriz.rehydrate(state.kriz);
    if (this.lab && state.lab) this.lab.rehydrate(state.lab);
    if (this.yarisma && state.yarisma) this.yarisma.rehydrate(state.yarisma);
    if (this.tv && state.tv) this.tv.rehydrate(state.tv);
    if (this.turizm && state.turizm) this.turizm.rehydrate(state.turizm);
    if (this.siparis && state.siparis) this.siparis.rehydrate(state.siparis);
  }

  getMarket(): MarketEngine | undefined { return this.market; }
  getCourt(): CourtEngine | undefined { return this.court; }
  getProjects(): ProjectEngine | undefined { return this.projects; }
  getBorsa(): BorsaEngine | undefined { return this.borsa; }
  getOyun(): OyunEngine | undefined { return this.oyun; }
  getKriz(): KrizEngine | undefined { return this.kriz; }
  getLab(): LabEngine | undefined { return this.lab; }
  getYarisma(): YarismaEngine | undefined { return this.yarisma; }
  getTv(): TvEngine | undefined { return this.tv; }
  getTurizm(): TurizmEngine | undefined { return this.turizm; }
  getSiparis(): SiparisEngine | undefined { return this.siparis; }

  /** Okul ve kütüphane motoru (kurulmadıysa undefined) */
  getEducation(): EducationEngine | undefined {
    return this.education;
  }

  /**
   * Günlük düzen (P26). Ev: 'konut'. Hafta içi sabah/öğleden sonra yetişkin iş yerinde (bazen ayak işi),
   * öğrenci okulda; akşam ev ya da sosyal yerler; gece çoğu evde, gece kuşları (özeni düşük) dışarıda.
   * Hafta sonu çoğu evde, pazarda, sosyal yerlerde. Tamamen tohumdan (belirlenimci).
   */
  private applyRoutine(clock: PhaseClock, entries: AgentEntry[]): AgentEntry[] {
    const rng = createSeededRng(clock.phaseIndex * 92821 + 11 + this.seedOffset);
    const has = (l: string) => this.locations.includes(makeLocationId(l));
    const pickOf = (xs: readonly string[]): LocationId => {
      const ok = xs.filter(has);
      return makeLocationId(ok.length ? ok[Math.floor(rng() * ok.length)]! : 'konut');
    };
    const weekday = clock.day % 7 < 5;
    const out: AgentEntry[] = [];
    for (const e of entries) {
      const id = e.profile.agentId;
      const work = this.workplace.get(id) ?? makeLocationId('konut');
      const age = this.lifecycleEngine.getAge(id);
      const student = e.profile.occupation === 'Öğrenci' || (age !== undefined && age < 16);
      const p = e.profile.personalityTraits;
      const u = rng();
      let loc: LocationId;
      if (clock.phase === 'Morning' || clock.phase === 'Afternoon') {
        if (weekday) {
          loc = student ? (has('okul_sf') ? makeLocationId('okul_sf') : work)
            : u < 0.88 ? work : pickOf(['pazar_sf', 'eczane', 'finans_burosu', 'saglik_ocagi', 'ticaret']);
        } else {
          loc = u < 0.4 ? makeLocationId('konut') : pickOf(['pazar_sf', 'sosyal', 'kutuphane_sf', 'liman', 'ticaret']);
        }
      } else if (clock.phase === 'Evening') {
        loc = u < 0.45 ? makeLocationId('konut')
          : pickOf(student ? ['kutuphane_sf', 'sosyal', 'kod_kulubu'] : ['sosyal', 'pazar_sf', 'kutuphane_sf', 'kucuk_isletme', 'liman']);
      } else {
        const nightOwl = (p.conscientiousness as number) < 0.55 && !student;
        loc = nightOwl && u < 0.35 ? pickOf(['sosyal', 'liman', 'kriz']) : makeLocationId('konut');
      }
      if (!has(loc as string)) loc = work;
      const st = Object.freeze({ ...e.state, currentLocationId: loc });
      this.agentStates.set(id, st);
      out.push({ ...e, state: st });
    }
    return out;
  }

  /** Mahallelerin güncel durumu (verilmediyse boş) */
  getDistricts(): readonly District[] {
    return this.districts;
  }

  getStatus(): SimulationRunnerStatus {
    const clock = this.sceneEngine.getClock();
    const metrics = this.societyEngine.getMetrics();
    const livingAgents = [...this.agentStates.values()].filter(s => s.isAlive).length;
    const memoryCount = this.countMemories();
    const relCount = this.relationshipEngine.getAllRelationships().length;
    // P25: sayaçtan (olay akışı sınırlı; eski seçimler akıştan düşünce sayı yanlış küçülüyordu)
    const elections = this.electionsTotal;

    return Object.freeze({
      clock,
      totalPhases: this.phaseCount,
      totalAgents: this.agentProfiles.size,
      livingAgents,
      founderCount: this.founderIds.size,
      birthsTotal: this.birthsTotal,
      deathsTotal: this.deathsTotal,
      activeTownName: 'ŞAFAK',
      societyMetrics: { stability: metrics.stability, prosperity: metrics.prosperity, unrest: metrics.unrest, corruption: metrics.corruption },
      memoryCount,
      relationshipCount: relCount,
      electionCount: elections,
      activeOrganizationCount: this.secretOrgs.length,
    });
  }

  getLastFrame(): SceneFrame | undefined { return this.lastFrame; }
  getLastOutcome(): SceneOutcome | undefined { return this.lastOutcome; }
  getClock(): PhaseClock { return this.sceneEngine.getClock(); }
  getAgentProfile(id: AgentId): AgentProfile | undefined { return this.agentProfiles.get(id); }
  getAgentState(id: AgentId): AgentState | undefined { return this.agentStates.get(id); }
  getAllAgentIds(): readonly AgentId[] { return [...this.agentProfiles.keys()]; }
  getAllAgentProfiles(): ReadonlyMap<AgentId, AgentProfile> { return this.agentProfiles; }
  getAllAgentStates(): ReadonlyMap<AgentId, AgentState> { return this.agentStates; }
  getAllRelationships(): readonly Relationship[] { return this.relationshipEngine.getAllRelationships(); }
  getObserverEvents(): readonly ObserverEvent[] { return this.events.getAll(); }
  getEventsSince(phaseIndex: number): readonly ObserverEvent[] { return this.events.getSince(phaseIndex); }
  getSocietyMetrics() { return this.societyEngine.getMetrics(); }
  getSecretOrgs(): readonly SecretOrgState[] { return this.secretOrgs; }
  getGuildStates() { return this.guildEngine.getAllGuilds(); }

  // ----------------------------------------------------------
  // Private helpers
  // ----------------------------------------------------------

  private emitEvent(
    kind: ObserverEventKind,
    phaseIndex: number,
    summary: string,
    extra?: Omit<ObserverEvent, 'eventId' | 'kind' | 'phaseIndex' | 'summary'>,
  ): void {
    const event = this.events.emit(kind, phaseIndex, summary, extra);
    if (this.historicalEngine) {
      this.historicalEngine.ingestEvent(event, id => this.agentProfiles.get(id), this.config.phasesPerYear);
    }
  }

  private checkOrgActivity(frame: SceneFrame, clock: PhaseClock): void {
    if (!['Investigation', 'PrivateMeeting', 'Negotiation', 'Conflict'].includes(frame.sceneType)) return;
    for (const org of this.secretOrgs) {
      const operativeIds = [...org.operativeRoles.keys()];
      const inScene = operativeIds.filter(id => frame.participantIds.includes(id));
      if (inScene.length === 0) continue;

      const orgKey = String(org.orgId);
      const lastPhase = this.lastOrgEventPhase.get(orgKey) ?? -100;
      if (clock.phaseIndex - lastPhase < 50) continue;

      const lower = orgKey.toLowerCase();
      const kind: ObserverEventKind | null =
        lower.includes('veil') || lower.includes('perde') ? 'veil-operation' :
        lower.includes('beacon') || lower.includes('fener') ? 'beacon-investigation' :
        null;
      if (!kind) continue;

      const name = this.agentProfiles.get(inScene[0]!)?.name ?? '';
      this.emitEvent(kind, clock.phaseIndex,
        `${org.name.replace(/\s*\(.*\)\s*$/, '')} ajanı${name ? ` (${name})` : ''} bir ${sceneLabelTr(frame.sceneType)} sahnesinde etkin`,
        { orgId: org.orgId, agentIds: inScene, locationId: frame.location },
      );
      this.lastOrgEventPhase.set(orgKey, clock.phaseIndex);
    }
  }

  private buildAgentEntries(): AgentEntry[] {
    const entries: AgentEntry[] = [];
    for (const [id, profile] of this.agentProfiles) {
      const state = this.agentStates.get(id);
      // Çocuklar (ADULT_AGE altı) sahneye çağrılmaz: bebek meclis toplantısında söz alamaz
      const age = this.lifecycleEngine.getAge(id);
      if (state?.isAlive && (age === undefined || age >= ADULT_AGE)) entries.push({ profile, state });
    }
    return entries;
  }

  private buildSecretOrgLookup() {
    const map = new Map<AgentId, { role: import('../domain/organization.js').OperativeRole; orgId: import('../domain/types.js').OrgId }>();
    for (const org of this.secretOrgs) {
      for (const [agentId, role] of org.operativeRoles) {
        map.set(agentId, { role, orgId: org.orgId });
      }
    }
    return (id: AgentId) => map.get(id) ?? null;
  }

  private enrichOutcome(
    base: SceneOutcome,
    frame: SceneFrame,
    rng: () => number,
  ): SceneOutcome {
    const m = this.societyEngine.getMetrics() as unknown as Record<string, number>;
    const societyEffects = softenEffects(
      [...deriveSocietyEffects(frame.sceneType), ...deriveActionSocietyEffects(base.orderedActions), ...feedbackEffects(m)],
      m,
    );
    const relationshipShifts = deriveRelationshipShifts(base.orderedActions, rng);
    const memoryEvents = deriveMemoryEvents(frame.participantIds, frame.sceneType, frame.location, base.endedAt, base.orderedActions);

    return createSceneOutcome({
      sceneId: base.sceneId,
      sceneType: base.sceneType,
      location: base.location,
      participantIds: base.participantIds,
      orderedActions: base.orderedActions,
      proposedDeltas: createProposedDeltas({ societyEffects, relationshipShifts, memoryEvents }),
      validity: base.validity,
      startedAt: base.startedAt,
      endedAt: base.endedAt,
    });
  }

  private runLifecycleChecks(clock: PhaseClock): void {
    if (!this.config.deathsEnabled) return;
    const rng = createSeededRng(clock.phaseIndex * 7919 + this.seedOffset);

    for (const [agentId, state] of this.agentStates) {
      if (!state.isAlive) continue;

      const profile = this.agentProfiles.get(agentId);
      if (!profile) continue;

      const death = this.lifecycleEngine.checkDeath(agentId, state, profile, clock, rng);
      if (death) {
        this.agentStates.set(agentId, Object.freeze({ ...state, isAlive: false }));
        this.deathsTotal++;
        this.emitEvent('death-occurred', clock.phaseIndex,
          `${profile.name} hayatını kaybetti (${death.cause === 'old_age' ? 'yaşlılık' : 'sağlık'})`,
          { agentIds: [agentId] },
        );
      }
    }

    if (this.config.birthsEnabled) {
      const living = [...this.agentStates.values()].filter(s => s.isAlive).length;
      // Anne/baba: yaşayan yetişkinlerden biri (soyadı çocuğa geçer); doğum yeri kasabanın hastanesi
      const adults = [...this.agentStates.values()].filter(st => {
        const age = this.lifecycleEngine.getAge(st.agentId);
        return st.isAlive && age !== undefined && age >= 20 && age <= 45;
      });
      const parent = adults.length > 0 ? adults[Math.floor(rng() * adults.length)]! : undefined;
      const parentName = parent ? this.agentProfiles.get(parent.agentId)?.name : undefined;
      const surname = parentName?.split(/\s+/).slice(1).join(' ') || BABY_SURNAMES[Math.floor(rng() * BABY_SURNAMES.length)]!;
      const birthPlace = BIRTH_PLACES.find(l => this.locations.includes(makeLocationId(l))) ?? (this.locations[0] as string);
      const birth = this.lifecycleEngine.checkBirth({
        currentPopulation: living,
        townId: 'safak',
        locationId: birthPlace,
        parentId: parent?.agentId ?? null,
        name: `${BABY_NAMES[Math.floor(rng() * BABY_NAMES.length)]!} ${surname}`,
        clock,
        rng,
      });
      if (birth) {
        this.agentProfiles.set(birth.agentId, birth.profile);
        this.agentStates.set(birth.agentId, birth.state);
        this.birthsTotal++;
        this.emitEvent('birth-occurred', clock.phaseIndex,
          `Yeni bir vatandaş doğdu: ${birth.profile.name}`,
          { agentIds: [birth.agentId] },
        );
      }
    }
  }

  private checkElectionTriggers(clock: PhaseClock): void {
    if (clock.phaseIndex < this.electionCooldownUntilPhase) return;

    // Track crisis unrest window
    const metrics = this.societyEngine.getMetrics();
    if (metrics.unrest > 0.8 && this.crisisStartPhase === undefined) {
      this.crisisStartPhase = clock.phaseIndex;
    } else if (metrics.unrest <= 0.8) {
      this.crisisStartPhase = undefined;
    }

    const syntheticSlice = createTownSlice({
      townId: makeTownId('safak'),
      name: 'ŞAFAK',
      mayorId: this.currentMayorId,
      mayorPhasesServed: this.mayorPhasesServed,
      crisisUnrestStartPhase: this.crisisStartPhase,
    });

    const triggers = this.electionEngine.checkTriggers({
      townSlice: syntheticSlice,
      agentStates: this.agentStates,
      clock,
      config: this.config,
    });

    if (triggers.length > 0) {
      const trigger = triggers[0]!;
      this.electionsTotal++;
      this.emitEvent('election-triggered', clock.phaseIndex,
        `Seçim başladı: ${ELECTION_REASON_TR[trigger.reason] ?? trigger.reason} (${townNameTr(trigger.townId)})`,
        { townId: trigger.townId },
      );
      this.mayorPhasesServed = 0;
      this.electionCooldownUntilPhase = clock.phaseIndex + this.config.mayorTermPhases;
    } else if (this.currentMayorId !== null) {
      this.mayorPhasesServed++;
    }
  }

  private countMemories(): number {
    let total = 0;
    for (const agentId of this.agentProfiles.keys()) {
      total += this.memoryEngine.recall(agentId).length;
    }
    return total;
  }
}

// ============================================================
// Default locations (universal 9-location set)
// ============================================================

export const DEFAULT_LOCATIONS: readonly LocationId[] = [
  makeLocationId('town-hall'),
  makeLocationId('cafe'),
  makeLocationId('market'),
  makeLocationId('school'),
  makeLocationId('hospital'),
  makeLocationId('workshop'),
  makeLocationId('park'),
  makeLocationId('newspaper-office'),
  makeLocationId('laboratory'),
];
