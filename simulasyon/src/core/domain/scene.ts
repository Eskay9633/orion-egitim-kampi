import {
  AgentId,
  SceneId,
  LocationId,
  DecisionId,
  ElectionId,
  SceneType,
  ActionType,
  IntentType,
  ProposedByType,
  makeDecisionId,
} from './types.js';
import { PhaseClock } from './phase-clock.js';

// ============================================================
// Helper: deep freeze utility
// ============================================================

function deepFreeze<T>(obj: T): T {
  if (obj === null || typeof obj !== 'object') return obj;
  // Freeze all own property values first
  Object.getOwnPropertyNames(obj).forEach((name) => {
    const value = (obj as Record<string, unknown>)[name];
    if (value !== null && typeof value === 'object') {
      deepFreeze(value);
    }
  });
  return Object.freeze(obj);
}

// ============================================================
// SceneFrame — context carrier, NO outcome fields
// ============================================================

/**
 * SceneFrame carries context (situation, constraints) but never outcome data.
 * It must NOT contain: orderedActions, proposedDeltas, validity, startedAt, endedAt.
 */
export interface SceneFrame {
  readonly sceneId: SceneId;
  readonly sceneType: SceneType;
  readonly location: LocationId;
  readonly participantIds: readonly AgentId[];
  /** Context + stakes. NOT a required outcome. */
  readonly situation: string;
  /** World/integrity bounds. NO required result. */
  readonly constraints: readonly string[];
  readonly proposedBy: ProposedByType;
  readonly createdAt: PhaseClock;
}

export function createSceneFrame(params: {
  sceneId: SceneId;
  sceneType: SceneType;
  location: LocationId;
  participantIds: readonly AgentId[];
  situation: string;
  constraints?: readonly string[];
  proposedBy?: ProposedByType;
  createdAt: PhaseClock;
}): SceneFrame {
  if (!params.sceneId) throw new Error('SceneFrame sceneId is required');
  if (!params.participantIds || params.participantIds.length === 0) {
    throw new Error('SceneFrame participantIds must not be empty');
  }
  if (!params.situation) throw new Error('SceneFrame situation is required');

  const frame: SceneFrame = {
    sceneId: params.sceneId,
    sceneType: params.sceneType,
    location: params.location,
    participantIds: Object.freeze([...params.participantIds]),
    situation: params.situation,
    constraints: Object.freeze([...(params.constraints ?? [])]),
    proposedBy: params.proposedBy ?? 'orchestrator',
    createdAt: params.createdAt,
  };

  // Freeze the frame at hand-off
  return deepFreeze(frame);
}

// ============================================================
// AgentDecision — scoped to exactly ONE agent
// ============================================================

export interface AgentDecision {
  readonly decisionId: DecisionId;
  readonly sceneId: SceneId;
  /** Exactly ONE agent — the decider. Never an array. */
  readonly agentId: AgentId;
  readonly turnIndex: number;
  readonly actionType: ActionType;
  readonly content: string;
  /** Who/what the action is directed AT (not the decider). */
  readonly targets: readonly AgentId[];
  readonly intent: IntentType;
  /** Private rationale — not shared publicly. */
  readonly internalNote: string;
  readonly createdAt: PhaseClock;
}

export function createAgentDecision(params: {
  decisionId?: DecisionId;
  sceneId: SceneId;
  agentId: AgentId;
  turnIndex: number;
  actionType: ActionType;
  content: string;
  targets?: readonly AgentId[];
  intent?: IntentType;
  internalNote?: string;
  createdAt: PhaseClock;
}): AgentDecision {
  if (!params.agentId) throw new Error('AgentDecision agentId is required — must be exactly one agent');
  if (!params.sceneId) throw new Error('AgentDecision sceneId is required');

  const decision: AgentDecision = {
    decisionId: params.decisionId ?? makeDecisionId(`decision-${Date.now()}-${Math.random()}`),
    sceneId: params.sceneId,
    agentId: params.agentId,
    turnIndex: params.turnIndex,
    actionType: params.actionType,
    content: params.content,
    targets: Object.freeze([...(params.targets ?? [])]),
    intent: params.intent ?? 'neutral',
    internalNote: params.internalNote ?? '',
    createdAt: params.createdAt,
  };

  return deepFreeze(decision);
}

// ============================================================
// ProposedDeltas
// ============================================================

export interface MemoryEvent {
  readonly agentId: AgentId;
  readonly description: string;
  readonly importance: number;
  /** Optional: matches MemoryType in memory.ts */
  readonly memoryType?: string;
  readonly emotionalValence?: number;
  /** If true, MemoryEngine should also create a Rumor record */
  readonly isRumor?: boolean;
  readonly rumorOriginatorId?: AgentId;
}

export interface RelationshipShift {
  readonly fromAgentId: AgentId;
  readonly toAgentId: AgentId;
  readonly trustDelta: number;
  readonly affinityDelta: number;
}

export interface SocietyEffect {
  readonly effectType: string;
  readonly description: string;
  readonly magnitude: number;
}

export interface ElectionSignal {
  readonly signalType: string;
  readonly agentId: AgentId;
  readonly description: string;
  /** Which election this signal applies to */
  readonly electionId?: ElectionId;
  /** The candidate being voted for (for 'vote' signals) */
  readonly candidateId?: AgentId;
}

export interface ProposedDeltas {
  readonly memoryEvents: readonly MemoryEvent[];
  readonly relationshipShifts: readonly RelationshipShift[];
  readonly societyEffects: readonly SocietyEffect[];
  readonly electionSignals: readonly ElectionSignal[];
}

export function createProposedDeltas(params?: Partial<ProposedDeltas>): ProposedDeltas {
  return {
    memoryEvents: Object.freeze([...(params?.memoryEvents ?? [])]),
    relationshipShifts: Object.freeze([...(params?.relationshipShifts ?? [])]),
    societyEffects: Object.freeze([...(params?.societyEffects ?? [])]),
    electionSignals: Object.freeze([...(params?.electionSignals ?? [])]),
  };
}

// ============================================================
// OutcomeValidity
// ============================================================

export interface NormalizedAction {
  readonly originalDecisionId: DecisionId;
  readonly wasNormalized: boolean;
  readonly reason?: string;
}

export interface OutcomeValidity {
  readonly allActionsValid: boolean;
  readonly normalizedActions: readonly NormalizedAction[];
}

// ============================================================
// SceneOutcome — absolutely immutable, canonical record
// ============================================================

export interface SceneOutcome {
  readonly sceneId: SceneId;
  readonly sceneType: SceneType;
  readonly location: LocationId;
  readonly participantIds: readonly AgentId[];
  readonly orderedActions: readonly AgentDecision[];
  readonly proposedDeltas: ProposedDeltas;
  readonly validity: OutcomeValidity;
  readonly startedAt: PhaseClock;
  readonly endedAt: PhaseClock;
}

export function createSceneOutcome(params: {
  sceneId: SceneId;
  sceneType: SceneType;
  location: LocationId;
  participantIds: readonly AgentId[];
  orderedActions: readonly AgentDecision[];
  proposedDeltas?: ProposedDeltas;
  validity?: OutcomeValidity;
  startedAt: PhaseClock;
  endedAt: PhaseClock;
}): SceneOutcome {
  if (!params.sceneId) throw new Error('SceneOutcome sceneId is required');
  if (!params.participantIds || params.participantIds.length === 0) {
    throw new Error('SceneOutcome participantIds must not be empty');
  }

  // Validate all decisions reference the correct sceneId
  for (const decision of params.orderedActions) {
    if (decision.sceneId !== params.sceneId) {
      throw new Error(
        `AgentDecision ${decision.decisionId} has sceneId '${decision.sceneId}' ` +
        `but expected '${params.sceneId}'`
      );
    }
  }

  const outcome: SceneOutcome = {
    sceneId: params.sceneId,
    sceneType: params.sceneType,
    location: params.location,
    participantIds: [...params.participantIds],
    orderedActions: [...params.orderedActions],
    proposedDeltas: params.proposedDeltas ?? createProposedDeltas(),
    validity: params.validity ?? {
      allActionsValid: true,
      normalizedActions: [],
    },
    startedAt: params.startedAt,
    endedAt: params.endedAt,
  };

  // Deep freeze — SceneOutcome must be absolutely immutable after creation
  return deepFreeze(outcome) as SceneOutcome;
}
