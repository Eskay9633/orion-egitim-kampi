import { makeAgentId, makeLocationId, AgentId, LocationId } from '../domain/types.js';
import {
  AgentProfile,
  AgentState,
  PersonalityTraits,
  createAgentProfile,
  createAgentState,
  createPersonalityTraits,
  createMoodState,
  createGoal,
  Goal,
} from '../domain/agent.js';
import { PhaseClock } from '../domain/phase-clock.js';

// ============================================================
// Trait-to-personality mapping
// ============================================================

// Maps descriptive trait keywords to Big-5 + Dark Triad adjustments
const TRAIT_ADJUSTMENTS: Record<string, Partial<PersonalityTraits>> = {
  // Positive social
  karizmatik:       { extraversion: 0.85, agreeableness: 0.7 },
  sempatik:         { agreeableness: 0.8 },
  empatik:          { agreeableness: 0.85, neuroticism: 0.4 },
  sıcak:            { agreeableness: 0.8, extraversion: 0.7 },
  // Analytic / disciplined
  analitik:         { conscientiousness: 0.8, openness: 0.75 },
  sistematik:       { conscientiousness: 0.85 },
  titiz:            { conscientiousness: 0.85 },
  metodolojik:      { conscientiousness: 0.8 },
  disiplinli:       { conscientiousness: 0.85, extraversion: 0.4 },
  // Bold / aggressive
  cesur:            { extraversion: 0.8, psychopathy: 0.2 },
  agresif:          { psychopathy: 0.3, machiavellianism: 0.35 },
  kararlı:          { conscientiousness: 0.8, psychopathy: 0.15 },
  sert:             { psychopathy: 0.25, agreeableness: 0.2 },
  // Cautious / anxious
  endişeli:         { neuroticism: 0.75 },
  temkinli:         { neuroticism: 0.55, conscientiousness: 0.7 },
  ihtiyatlı:        { conscientiousness: 0.7, neuroticism: 0.5 },
  // Machiavellian
  hesaplı:          { machiavellianism: 0.7, conscientiousness: 0.65 },
  stratejik:        { machiavellianism: 0.6, openness: 0.65 },
  fırsatçı:         { machiavellianism: 0.65, psychopathy: 0.2 },
  gizlici:          { machiavellianism: 0.65, extraversion: 0.2 },
  // Open / creative
  meraklı:          { openness: 0.85 },
  yaratıcı:         { openness: 0.85, extraversion: 0.6 },
  yenilikçi:        { openness: 0.9, extraversion: 0.65 },
  // Reliable
  güvenilir:        { conscientiousness: 0.8, agreeableness: 0.7 },
  sadık:            { agreeableness: 0.75, conscientiousness: 0.75 },
  // Social
  pragmatik:        { conscientiousness: 0.7, machiavellianism: 0.45 },
  bağımsız:         { openness: 0.7, extraversion: 0.3 },
  geleneksel:       { conscientiousness: 0.7, openness: 0.25 },
  // Narcissism
  narsist:          { narcissism: 0.8, machiavellianism: 0.5 },
  hırslı:           { conscientiousness: 0.75, narcissism: 0.55 },
};

/** Build a PersonalityTraits object from a list of descriptive trait strings. */
export function buildPersonalityFromTraits(traits: readonly string[]): PersonalityTraits {
  const acc: Record<string, number> = {
    openness: 0.5,
    conscientiousness: 0.5,
    extraversion: 0.5,
    agreeableness: 0.5,
    neuroticism: 0.35,
    machiavellianism: 0.1,
    narcissism: 0.1,
    psychopathy: 0.05,
  };

  for (const trait of traits) {
    const key = trait.toLowerCase().trim();
    const adj = TRAIT_ADJUSTMENTS[key];
    if (adj) {
      for (const [dim, val] of Object.entries(adj)) {
        acc[dim] = ((acc[dim] ?? 0.5) + val) / 2;
      }
    }
  }

  return createPersonalityTraits({
    openness: acc.openness,
    conscientiousness: acc.conscientiousness,
    extraversion: acc.extraversion,
    agreeableness: acc.agreeableness,
    neuroticism: acc.neuroticism,
    machiavellianism: acc.machiavellianism,
    narcissism: acc.narcissism,
    psychopathy: acc.psychopathy,
  });
}

/** Derive a speech style label from personality traits. */
export function deriveSpeechStyle(traits: readonly string[]): string {
  if (traits.some(t => ['karizmatik', 'cesur', 'agresif'].includes(t))) return 'assertive';
  if (traits.some(t => ['analitik', 'sistematik', 'metodolojik'].includes(t))) return 'precise';
  if (traits.some(t => ['empatik', 'sıcak', 'sempatik'].includes(t))) return 'empathetic';
  if (traits.some(t => ['gizlici', 'hesaplı', 'ihtiyatlı'].includes(t))) return 'guarded';
  if (traits.some(t => ['meraklı', 'yenilikçi', 'yaratıcı'].includes(t))) return 'inquisitive';
  if (traits.some(t => ['güvenilir', 'disiplinli', 'sadık'].includes(t))) return 'measured';
  return 'neutral';
}

// ============================================================
// AgentEntry builder
// ============================================================

export interface RawAgentData {
  readonly agentId: string;
  readonly name: string;
  readonly occupation: string;
  readonly location: string;
  readonly traits: readonly string[];
  readonly publicGoalDesc: string;
  readonly privateGoalDesc: string;
  readonly backstory: string;
  /** Whether this agent is a critical founder who may never be lifecycle-killed */
  readonly isProtectedFounder?: boolean;
  /** successorCandidates from world data */
  readonly successorCandidateIds?: readonly string[];
  /** mentorId from world data */
  readonly mentorId?: string | null;
  /** Initial age in simulation years; used for lifecycle death-rate checks */
  readonly age?: number;
}

export interface AgentEntry {
  readonly profile: AgentProfile;
  readonly state: AgentState;
  /** Initial age passed from world data for lifecycle engine initialization */
  readonly initialAge?: number;
}

export function buildAgentEntry(raw: RawAgentData, clock: PhaseClock): AgentEntry {
  const agentId: AgentId = makeAgentId(raw.agentId);
  const locationId: LocationId = makeLocationId(raw.location);

  const personality = buildPersonalityFromTraits(raw.traits);
  const speechStyle = deriveSpeechStyle(raw.traits);

  const publicGoals: Goal[] = raw.publicGoalDesc
    ? [createGoal({ goalId: `${raw.agentId}-pub-1`, description: raw.publicGoalDesc, priority: 'high' })]
    : [];
  const privateGoals: Goal[] = raw.privateGoalDesc
    ? [createGoal({ goalId: `${raw.agentId}-priv-1`, description: raw.privateGoalDesc, priority: 'high' })]
    : [];

  const profile = createAgentProfile({
    agentId,
    name: raw.name,
    occupation: raw.occupation,
    backstory: raw.backstory,
    personalityTraits: personality,
    publicGoals,
    privateGoals,
    speechStyle,
  });

  const state = createAgentState({
    agentId,
    currentLocationId: locationId,
    mood: createMoodState(0, 0, 0),
    activeGoals: publicGoals,
    lastUpdatedAt: clock,
    isAlive: true,
    isJailed: false,
  });

  return { profile, state, initialAge: raw.age };
}
