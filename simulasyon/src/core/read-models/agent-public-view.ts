import { AgentId, LocationId, MoodValue } from '../domain/types.js';
import { AgentProfile, AgentState, Goal, MoodState } from '../domain/agent.js';

export type MoodSummary = 'content' | 'neutral' | 'anxious' | 'distressed';

export interface AgentPublicView {
  readonly agentId: AgentId;
  readonly name: string;
  readonly occupation: string;
  readonly backstory: string;
  readonly speechStyle: string;
  readonly publicGoals: readonly Goal[];
  // privateGoals deliberately excluded
  readonly moodSummary: MoodSummary;
  // exact valence/arousal/dominance deliberately excluded
  readonly currentLocationId: LocationId;
  readonly isAlive: boolean;
  readonly isJailed: boolean;
}

function deriveMoodSummary(mood: MoodState): MoodSummary {
  const v = mood.valence as number;
  if (v >= 0.3)  return 'content';
  if (v <= -0.6) return 'distressed';
  if (v <= -0.2) return 'anxious';
  return 'neutral';
}

export function projectAgentPublicView(
  profile: AgentProfile,
  state: AgentState,
): AgentPublicView {
  return Object.freeze({
    agentId: profile.agentId,
    name: profile.name,
    occupation: profile.occupation,
    backstory: profile.backstory,
    speechStyle: profile.speechStyle,
    publicGoals: profile.publicGoals,
    moodSummary: deriveMoodSummary(state.mood),
    currentLocationId: state.currentLocationId,
    isAlive: state.isAlive,
    isJailed: state.isJailed,
  });
}
