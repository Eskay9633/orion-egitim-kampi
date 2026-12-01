import { AgentId, LocationId, MoodValue, makeMoodValue } from './types.js';
import { PhaseClock } from './phase-clock.js';

// ============================================================
// PersonalityTraits
// ============================================================

export interface PersonalityTraits {
  readonly openness: number;        // 0-1
  readonly conscientiousness: number; // 0-1
  readonly extraversion: number;    // 0-1
  readonly agreeableness: number;   // 0-1
  readonly neuroticism: number;     // 0-1
  readonly machiavellianism: number; // 0-1 (dark triad)
  readonly narcissism: number;      // 0-1
  readonly psychopathy: number;     // 0-1
}

export function createPersonalityTraits(traits: Partial<PersonalityTraits> = {}): PersonalityTraits {
  const defaults: PersonalityTraits = {
    openness: 0.5,
    conscientiousness: 0.5,
    extraversion: 0.5,
    agreeableness: 0.5,
    neuroticism: 0.5,
    machiavellianism: 0.1,
    narcissism: 0.1,
    psychopathy: 0.05,
  };
  return Object.freeze({ ...defaults, ...traits });
}

// ============================================================
// MoodState
// ============================================================

export interface MoodState {
  readonly valence: MoodValue;    // positive/negative affect [-1,1]
  readonly arousal: MoodValue;    // energy level [-1,1]
  readonly dominance: MoodValue;  // sense of control [-1,1]
}

export function createMoodState(
  valence: number = 0,
  arousal: number = 0,
  dominance: number = 0
): MoodState {
  return Object.freeze({
    valence: makeMoodValue(valence),
    arousal: makeMoodValue(arousal),
    dominance: makeMoodValue(dominance),
  });
}

// ============================================================
// Goal
// ============================================================

export type GoalPriority = 'critical' | 'high' | 'medium' | 'low';
export type GoalStatus = 'active' | 'achieved' | 'abandoned' | 'blocked';

export interface Goal {
  readonly goalId: string;
  readonly description: string;
  readonly priority: GoalPriority;
  readonly status: GoalStatus;
  readonly targetAgentId?: AgentId;
}

export function createGoal(params: {
  goalId: string;
  description: string;
  priority: GoalPriority;
  status?: GoalStatus;
  targetAgentId?: AgentId;
}): Goal {
  if (!params.goalId) throw new Error('Goal goalId is required');
  if (!params.description) throw new Error('Goal description is required');
  return Object.freeze({
    goalId: params.goalId,
    description: params.description,
    priority: params.priority,
    status: params.status ?? 'active',
    ...(params.targetAgentId !== undefined ? { targetAgentId: params.targetAgentId } : {}),
  });
}

// ============================================================
// AgentProfile (static characteristics)
// ============================================================

export interface AgentProfile {
  readonly agentId: AgentId;
  readonly name: string;
  readonly occupation: string;
  readonly backstory: string;
  readonly personalityTraits: PersonalityTraits;
  readonly publicGoals: readonly Goal[];
  readonly privateGoals: readonly Goal[];
  readonly speechStyle: string;
}

export function createAgentProfile(params: {
  agentId: AgentId;
  name: string;
  occupation: string;
  backstory: string;
  personalityTraits?: Partial<PersonalityTraits>;
  publicGoals?: readonly Goal[];
  privateGoals?: readonly Goal[];
  speechStyle?: string;
}): AgentProfile {
  if (!params.agentId) throw new Error('AgentProfile agentId is required');
  if (!params.name) throw new Error('AgentProfile name is required');
  return Object.freeze({
    agentId: params.agentId,
    name: params.name,
    occupation: params.occupation ?? '',
    backstory: params.backstory ?? '',
    personalityTraits: createPersonalityTraits(params.personalityTraits),
    publicGoals: Object.freeze([...(params.publicGoals ?? [])]),
    privateGoals: Object.freeze([...(params.privateGoals ?? [])]),
    speechStyle: params.speechStyle ?? 'neutral',
  });
}

// ============================================================
// AgentState (dynamic runtime state)
// ============================================================

export interface AgentState {
  readonly agentId: AgentId;
  readonly currentLocationId: LocationId;
  readonly mood: MoodState;
  readonly activeGoals: readonly Goal[];
  readonly lastUpdatedAt: PhaseClock;
  readonly isAlive: boolean;
  readonly isJailed: boolean;
}

export function createAgentState(params: {
  agentId: AgentId;
  currentLocationId: LocationId;
  mood?: MoodState;
  activeGoals?: readonly Goal[];
  lastUpdatedAt: PhaseClock;
  isAlive?: boolean;
  isJailed?: boolean;
}): AgentState {
  if (!params.agentId) throw new Error('AgentState agentId is required');
  return Object.freeze({
    agentId: params.agentId,
    currentLocationId: params.currentLocationId,
    mood: params.mood ?? createMoodState(),
    activeGoals: Object.freeze([...(params.activeGoals ?? [])]),
    lastUpdatedAt: params.lastUpdatedAt,
    isAlive: params.isAlive ?? true,
    isJailed: params.isJailed ?? false,
  });
}
