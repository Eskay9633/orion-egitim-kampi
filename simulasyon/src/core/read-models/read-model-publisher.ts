import { AgentId } from '../domain/types.js';
import { AgentProfile, AgentState } from '../domain/agent.js';
import { Relationship } from '../domain/relationship.js';
import { Election } from '../domain/election.js';
import { SceneOutcome } from '../domain/scene.js';
import { SocietyMetrics } from '../domain/town-state.js';
import { PhaseClock } from '../domain/phase-clock.js';
import { AgentPublicView, projectAgentPublicView } from './agent-public-view.js';
import { TownPublicView, projectTownView } from './town-public-view.js';
import { ElectionSummary, projectElectionSummaries } from './election-summary.js';
import { RelationshipPublicView, projectPublicRelationships } from './relationship-view.js';
import { Storyteller } from '../storyteller/storyteller.js';
import { StorySummary } from '../storyteller/story-summary.js';

export interface PublishedSnapshot {
  readonly agents: readonly AgentPublicView[];
  readonly town: TownPublicView;
  readonly elections: readonly ElectionSummary[];
  readonly relationships: readonly RelationshipPublicView[];
}

/**
 * ReadModelPublisher — projects internal engine state into public-safe read models.
 *
 * No private data crosses this boundary:
 * - privateGoals are excluded from agent views
 * - exact mood values are excluded (only MoodSummary)
 * - corruption is excluded from town view
 * - trust/affinity values are excluded from relationship views
 * - only isPublic=true relationships are included
 */
export class ReadModelPublisher {
  private readonly storyteller = new Storyteller();

  publishSnapshot(params: {
    agentProfiles: ReadonlyMap<AgentId, AgentProfile>;
    agentStates: ReadonlyMap<AgentId, AgentState>;
    relationships: readonly Relationship[];
    elections: readonly Election[];
    clock: PhaseClock;
    metrics: SocietyMetrics;
    mayorId?: AgentId;
  }): PublishedSnapshot {
    const agents: AgentPublicView[] = [];
    for (const [id, profile] of params.agentProfiles) {
      const state = params.agentStates.get(id);
      if (state) {
        agents.push(projectAgentPublicView(profile, state));
      }
    }

    return Object.freeze({
      agents: Object.freeze(agents),
      town: projectTownView(params.clock, params.metrics, params.mayorId),
      elections: projectElectionSummaries(params.elections),
      relationships: projectPublicRelationships(params.relationships),
    });
  }

  narrateOutcome(
    outcome: SceneOutcome,
    agentProfiles: ReadonlyMap<AgentId, AgentProfile>,
  ): StorySummary {
    return this.storyteller.narrate(outcome, agentProfiles);
  }
}
