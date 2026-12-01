import { AgentId, ElectionId, makeElectionId } from './types.js';
import { PhaseClock } from './phase-clock.js';

// ============================================================
// Election
// ============================================================

export type ElectionStatus =
  | 'Pending'
  | 'Campaigning'
  | 'Voting'
  | 'Concluded'
  | 'Contested';

export interface Election {
  readonly electionId: ElectionId;
  readonly title: string;
  readonly description: string;
  readonly candidateIds: readonly AgentId[];
  readonly eligibleVoterIds: readonly AgentId[];
  readonly status: ElectionStatus;
  readonly winnerId?: AgentId;
  readonly scheduledPhase: PhaseClock;
  readonly concludedAt?: PhaseClock;
}

export function createElection(params: {
  electionId?: ElectionId;
  title: string;
  description?: string;
  candidateIds: readonly AgentId[];
  eligibleVoterIds: readonly AgentId[];
  status?: ElectionStatus;
  winnerId?: AgentId;
  scheduledPhase: PhaseClock;
  concludedAt?: PhaseClock;
}): Election {
  if (!params.title) throw new Error('Election title is required');
  if (!params.candidateIds || params.candidateIds.length === 0) {
    throw new Error('Election must have at least one candidate');
  }

  return Object.freeze({
    electionId: params.electionId ?? makeElectionId(`election-${Date.now()}`),
    title: params.title,
    description: params.description ?? '',
    candidateIds: Object.freeze([...params.candidateIds]),
    eligibleVoterIds: Object.freeze([...params.eligibleVoterIds]),
    status: params.status ?? 'Pending',
    ...(params.winnerId !== undefined ? { winnerId: params.winnerId } : {}),
    scheduledPhase: params.scheduledPhase,
    ...(params.concludedAt !== undefined ? { concludedAt: params.concludedAt } : {}),
  });
}

// ============================================================
// CouncilVote
// ============================================================

export type VoteChoice = 'Aye' | 'Nay' | 'Abstain';

export interface CouncilVote {
  readonly voterId: AgentId;
  readonly electionId: ElectionId;
  readonly candidateId: AgentId;
  readonly voteChoice: VoteChoice;
  readonly isPublic: boolean;
  readonly reasoning?: string;
  readonly castAt: PhaseClock;
}

export function createCouncilVote(params: {
  voterId: AgentId;
  electionId: ElectionId;
  candidateId: AgentId;
  voteChoice: VoteChoice;
  isPublic?: boolean;
  reasoning?: string;
  castAt: PhaseClock;
}): CouncilVote {
  if (!params.voterId) throw new Error('CouncilVote voterId is required');
  if (!params.electionId) throw new Error('CouncilVote electionId is required');
  if (!params.candidateId) throw new Error('CouncilVote candidateId is required');

  return Object.freeze({
    voterId: params.voterId,
    electionId: params.electionId,
    candidateId: params.candidateId,
    voteChoice: params.voteChoice,
    isPublic: params.isPublic ?? true,
    ...(params.reasoning !== undefined ? { reasoning: params.reasoning } : {}),
    castAt: params.castAt,
  });
}
