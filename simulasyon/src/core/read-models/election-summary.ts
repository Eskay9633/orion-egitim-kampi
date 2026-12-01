import { AgentId, ElectionId } from '../domain/types.js';
import { Election, ElectionStatus } from '../domain/election.js';
import { PhaseClock } from '../domain/phase-clock.js';

export interface ElectionSummary {
  readonly electionId: ElectionId;
  readonly title: string;
  readonly status: ElectionStatus;
  readonly candidateIds: readonly AgentId[];
  readonly eligibleVoterCount: number;
  readonly winnerId: AgentId | undefined;
  readonly scheduledPhase: PhaseClock;
  readonly concludedAt: PhaseClock | undefined;
}

export function projectElectionSummary(election: Election): ElectionSummary {
  return Object.freeze({
    electionId: election.electionId,
    title: election.title,
    status: election.status,
    candidateIds: election.candidateIds,
    eligibleVoterCount: election.eligibleVoterIds.length,
    winnerId: election.winnerId,
    scheduledPhase: election.scheduledPhase,
    concludedAt: election.concludedAt,
  });
}

export function projectElectionSummaries(elections: readonly Election[]): readonly ElectionSummary[] {
  return Object.freeze(elections.map(projectElectionSummary));
}
