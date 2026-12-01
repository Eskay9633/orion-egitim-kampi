import { AgentId, MemoryId, RumorId, SceneId, makeMemoryId, makeRumorId } from './types.js';
import { PhaseClock } from './phase-clock.js';

// ============================================================
// Memory
// ============================================================

export type MemoryType =
  | 'Observation'
  | 'Conversation'
  | 'Rumor'
  | 'SelfReflection'
  | 'EmotionalEvent'
  | 'PoliticalEvent';

export interface Memory {
  readonly memoryId: MemoryId;
  readonly agentId: AgentId;
  readonly memoryType: MemoryType;
  readonly description: string;
  /** Importance in range [0, 1] */
  readonly importance: number;
  /** Emotional salience in range [-1, 1] */
  readonly emotionalValence: number;
  readonly relatedAgentIds: readonly AgentId[];
  readonly relatedSceneId?: SceneId;
  readonly createdAt: PhaseClock;
  readonly isDecayed: boolean;
}

export function createMemory(params: {
  memoryId?: MemoryId;
  agentId: AgentId;
  memoryType: MemoryType;
  description: string;
  importance?: number;
  emotionalValence?: number;
  relatedAgentIds?: readonly AgentId[];
  relatedSceneId?: SceneId;
  createdAt: PhaseClock;
  isDecayed?: boolean;
}): Memory {
  if (!params.agentId) throw new Error('Memory agentId is required');
  if (!params.description) throw new Error('Memory description is required');

  return Object.freeze({
    memoryId: params.memoryId ?? makeMemoryId(`mem-${Date.now()}-${Math.random()}`),
    agentId: params.agentId,
    memoryType: params.memoryType,
    description: params.description,
    importance: params.importance ?? 0.5,
    emotionalValence: params.emotionalValence ?? 0,
    relatedAgentIds: Object.freeze([...(params.relatedAgentIds ?? [])]),
    ...(params.relatedSceneId !== undefined ? { relatedSceneId: params.relatedSceneId } : {}),
    createdAt: params.createdAt,
    isDecayed: params.isDecayed ?? false,
  });
}

// ============================================================
// Rumor
// ============================================================

export interface Rumor {
  readonly rumorId: RumorId;
  readonly originatorId: AgentId;
  readonly content: string;
  readonly targetAgentId?: AgentId;
  /** How many agents have heard this rumor */
  readonly spreadCount: number;
  readonly isVerified: boolean;
  readonly isMalicious: boolean;
  readonly createdAt: PhaseClock;
}

export function createRumor(params: {
  rumorId?: RumorId;
  originatorId: AgentId;
  content: string;
  targetAgentId?: AgentId;
  spreadCount?: number;
  isVerified?: boolean;
  isMalicious?: boolean;
  createdAt: PhaseClock;
}): Rumor {
  if (!params.originatorId) throw new Error('Rumor originatorId is required');
  if (!params.content) throw new Error('Rumor content is required');

  return Object.freeze({
    rumorId: params.rumorId ?? makeRumorId(`rumor-${Date.now()}-${Math.random()}`),
    originatorId: params.originatorId,
    content: params.content,
    ...(params.targetAgentId !== undefined ? { targetAgentId: params.targetAgentId } : {}),
    spreadCount: params.spreadCount ?? 0,
    isVerified: params.isVerified ?? false,
    isMalicious: params.isMalicious ?? false,
    createdAt: params.createdAt,
  });
}
