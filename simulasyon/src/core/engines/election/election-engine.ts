import { AgentId, ElectionId, TownId } from '../../domain/types.js';
import { PhaseClock } from '../../domain/phase-clock.js';
import { Election, createElection, CouncilVote, createCouncilVote } from '../../domain/election.js';
import { SceneOutcome } from '../../domain/scene.js';
import { AgentState } from '../../domain/agent.js';
import { TownSlice, WorldConfig } from '../../domain/world-state.js';

// ============================================================
// Serialization shape
// ============================================================

export interface SerializedElectionState {
  readonly elections: Record<string, Election>;
  readonly votes: Record<string, readonly CouncilVote[]>;
}

// ============================================================
// Tally result
// ============================================================

export interface TallyResult {
  readonly election: Election;
  readonly voteCounts: ReadonlyMap<AgentId, number>;
  readonly winnerId: AgentId | undefined;
  readonly isTied: boolean;
}

// ============================================================
// Election trigger events
// ============================================================

export type ElectionTriggerReason = 'term_limit' | 'vacancy' | 'crisis';

export interface ElectionTriggerEvent {
  readonly reason: ElectionTriggerReason;
  readonly townId: TownId;
  /** The incumbent mayor at the time of the trigger (null if seat was already vacant) */
  readonly incumbentId: AgentId | null;
}

// ============================================================
// ElectionEngine
// ============================================================

/**
 * ElectionEngine — sole writer of Election and CouncilVote records.
 *
 * Invariants:
 * - The engine NEVER casts votes, biases tallies, or pre-decides winners.
 * - Votes are only accepted via recordBallot() or observe(SceneOutcome).
 * - Tally is a pure, deterministic calculation over recorded votes.
 * - A tie produces winnerId=undefined; the simulation must run a follow-up.
 * - Voter eligibility is enforced: ineligible voters are rejected.
 * - Double-voting is rejected: one ballot per voter per election.
 */
export class ElectionEngine {
  private readonly elections = new Map<ElectionId, Election>();
  private readonly votes = new Map<ElectionId, CouncilVote[]>();

  // ----------------------------------------------------------
  // Election lifecycle
  // ----------------------------------------------------------

  createElection(params: Parameters<typeof createElection>[0]): Election {
    const election = createElection(params);
    this.elections.set(election.electionId, election);
    this.votes.set(election.electionId, []);
    return election;
  }

  /**
   * React to a resolved SceneOutcome by collecting candidacy declarations
   * and votes from proposedDeltas.electionSignals.
   * SceneOutcome is never modified.
   */
  observe(outcome: SceneOutcome, clock: PhaseClock): void {
    for (const signal of outcome.proposedDeltas.electionSignals) {
      if (!signal.electionId) continue;

      if (signal.signalType === 'vote' && signal.candidateId) {
        const election = this.elections.get(signal.electionId);
        if (!election) continue;

        // Only record votes for eligible voters and valid candidates
        if (!election.eligibleVoterIds.includes(signal.agentId)) continue;
        if (!election.candidateIds.includes(signal.candidateId)) continue;

        const alreadyVoted = (this.votes.get(signal.electionId) ?? []).some(
          (v) => v.voterId === signal.agentId
        );
        if (alreadyVoted) continue;

        const vote = createCouncilVote({
          voterId: signal.agentId,
          electionId: signal.electionId,
          candidateId: signal.candidateId,
          voteChoice: 'Aye',
          castAt: clock,
        });
        this.votes.get(signal.electionId)!.push(vote);
      }

      if (signal.signalType === 'candidacy') {
        const election = this.elections.get(signal.electionId);
        if (!election) continue;
        if (election.candidateIds.includes(signal.agentId)) continue;

        const updated = createElection({
          electionId: election.electionId,
          title: election.title,
          description: election.description,
          candidateIds: [...election.candidateIds, signal.agentId],
          eligibleVoterIds: election.eligibleVoterIds,
          status: election.status,
          scheduledPhase: election.scheduledPhase,
        });
        this.elections.set(signal.electionId, updated);
      }
    }
  }

  /**
   * Record a vote directly (e.g., from a recorded AgentDecision outside observe).
   * Enforces eligibility and prevents double-voting.
   */
  recordBallot(vote: CouncilVote): void {
    const election = this.elections.get(vote.electionId);
    if (!election) {
      throw new Error(`No election found with id '${vote.electionId}'`);
    }

    if (!election.eligibleVoterIds.includes(vote.voterId)) {
      throw new Error(
        `Agent '${vote.voterId}' is not eligible to vote in election '${vote.electionId}'`
      );
    }

    const existing = this.votes.get(vote.electionId) ?? [];
    if (existing.some((v) => v.voterId === vote.voterId)) {
      throw new Error(
        `Agent '${vote.voterId}' has already voted in election '${vote.electionId}'`
      );
    }

    existing.push(vote);
    if (!this.votes.has(vote.electionId)) {
      this.votes.set(vote.electionId, existing);
    }
  }

  /**
   * Tallies recorded votes and concludes the election.
   * Pure calculation: whoever has the most Aye votes wins.
   * On a tie, winnerId is undefined — no rigging.
   */
  tally(electionId: ElectionId, clock: PhaseClock): TallyResult {
    const election = this.elections.get(electionId);
    if (!election) {
      throw new Error(`No election found with id '${electionId}'`);
    }

    const votesForElection = this.votes.get(electionId) ?? [];

    // Count Aye votes per candidate (pure calculation)
    const voteCounts = new Map<AgentId, number>();
    for (const candidateId of election.candidateIds) {
      voteCounts.set(candidateId, 0);
    }
    for (const vote of votesForElection) {
      if (vote.voteChoice === 'Aye' && voteCounts.has(vote.candidateId)) {
        voteCounts.set(vote.candidateId, (voteCounts.get(vote.candidateId) ?? 0) + 1);
      }
    }

    // Determine winner: highest Aye count, undefined on tie
    let winnerId: AgentId | undefined;
    let maxVotes = 0;
    let isTied = false;

    for (const [candidateId, count] of voteCounts) {
      if (count > maxVotes) {
        maxVotes = count;
        winnerId = candidateId;
        isTied = false;
      } else if (count === maxVotes && maxVotes > 0) {
        isTied = true;
        winnerId = undefined;
      }
    }

    const concluded = createElection({
      electionId: election.electionId,
      title: election.title,
      description: election.description,
      candidateIds: election.candidateIds,
      eligibleVoterIds: election.eligibleVoterIds,
      status: 'Concluded',
      winnerId,
      scheduledPhase: election.scheduledPhase,
      concludedAt: clock,
    });
    this.elections.set(electionId, concluded);

    return {
      election: concluded,
      voteCounts: voteCounts as ReadonlyMap<AgentId, number>,
      winnerId,
      isTied,
    };
  }

  // ----------------------------------------------------------
  // Election triggers
  // ----------------------------------------------------------

  /**
   * Evaluate whether any election should be triggered for a town this phase.
   * Returns an array of ElectionTriggerEvents (typically 0 or 1, but multiple
   * triggers may fire simultaneously if e.g. term-limit and vacancy coincide).
   *
   * Caller is responsible for acting on these events (e.g. calling createElection).
   *
   * Checks (in order):
   *   1. Vacancy — mayor is dead or seat is empty
   *   2. Term limit — mayorPhasesServed >= config.mayorTermPhases
   *   3. Crisis — crisisUnrestStartPhase set for >= config.crisisUnrestThresholdPhases
   */
  checkTriggers(params: {
    townSlice: TownSlice;
    agentStates: ReadonlyMap<AgentId, AgentState>;
    clock: PhaseClock;
    config: WorldConfig;
  }): ElectionTriggerEvent[] {
    const { townSlice, agentStates, clock, config } = params;
    const triggers: ElectionTriggerEvent[] = [];

    const mayorId = townSlice.mayorId;
    const mayorState = mayorId != null ? agentStates.get(mayorId) : undefined;
    const mayorAlive = mayorState?.isAlive ?? false;

    // 1. Vacancy: no mayor or mayor is dead
    if (mayorId === null || !mayorAlive) {
      triggers.push({ reason: 'vacancy', townId: townSlice.townId, incumbentId: mayorId });
    }

    // 2. Term limit: mayor served enough phases (only if a living mayor exists)
    if (mayorId !== null && mayorAlive && townSlice.mayorPhasesServed >= config.mayorTermPhases) {
      triggers.push({ reason: 'term_limit', townId: townSlice.townId, incumbentId: mayorId });
    }

    // 3. Crisis: consecutive high-unrest phases exceed threshold
    if (
      townSlice.crisisUnrestStartPhase !== undefined &&
      clock.phaseIndex - townSlice.crisisUnrestStartPhase >= config.crisisUnrestThresholdPhases
    ) {
      triggers.push({ reason: 'crisis', townId: townSlice.townId, incumbentId: mayorId });
    }

    return triggers;
  }

  // ----------------------------------------------------------
  // Reads
  // ----------------------------------------------------------

  getElection(electionId: ElectionId): Election | undefined {
    return this.elections.get(electionId);
  }

  getVotes(electionId: ElectionId): readonly CouncilVote[] {
    return Object.freeze([...(this.votes.get(electionId) ?? [])]);
  }

  getAllElections(): readonly Election[] {
    return Object.freeze([...this.elections.values()]);
  }

  // ----------------------------------------------------------
  // Persistence
  // ----------------------------------------------------------

  serialize(): SerializedElectionState {
    const elections: Record<string, Election> = {};
    for (const [id, e] of this.elections) elections[id] = e;

    const votes: Record<string, readonly CouncilVote[]> = {};
    for (const [id, vs] of this.votes) votes[id] = [...vs];

    return { elections, votes };
  }

  rehydrate(state: SerializedElectionState): void {
    this.elections.clear();
    this.votes.clear();
    for (const [id, e] of Object.entries(state.elections)) {
      this.elections.set(id as ElectionId, e);
    }
    for (const [id, vs] of Object.entries(state.votes)) {
      this.votes.set(id as ElectionId, [...vs]);
    }
  }
}
