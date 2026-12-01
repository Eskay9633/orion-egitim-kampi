import {
  PhaseClock,
  createPhaseClock,
  advancePhase,
  advanceDay,
} from '../../domain/phase-clock.js';
import {
  SceneFrame,
  AgentDecision,
  SceneOutcome,
  NormalizedAction,
  OutcomeValidity,
  createSceneOutcome,
  createProposedDeltas,
} from '../../domain/scene.js';
import { AgentId } from '../../domain/types.js';

// ============================================================
// Serialization
// ============================================================

export interface SerializedSceneState {
  readonly clock: PhaseClock;
}

// ============================================================
// SceneSession — working state during scene, discarded after resolution
// ============================================================

export interface SceneSession {
  readonly frame: SceneFrame;
  readonly decisions: readonly AgentDecision[];
  readonly startedAt: PhaseClock;
}

function createSceneSession(
  frame: SceneFrame,
  startedAt: PhaseClock
): SceneSession {
  return Object.freeze({
    frame,
    decisions: Object.freeze([] as readonly AgentDecision[]),
    startedAt,
  });
}

// ============================================================
// SceneEngine — owns PhaseClock, resolves scenes to SceneOutcome
// ============================================================

/**
 * SceneEngine is the sole writer of SceneOutcome.
 * It owns the PhaseClock and is the only entity that advances it.
 */
export class SceneEngine {
  private clock: PhaseClock;

  constructor(initialClock?: PhaseClock) {
    this.clock = initialClock ?? createPhaseClock();
  }

  // ----------------------------------------------------------
  // Clock access and advancement
  // ----------------------------------------------------------

  getClock(): PhaseClock {
    return this.clock;
  }

  /**
   * Advance by one phase. The ONLY way to advance time by one phase.
   */
  stepPhase(): PhaseClock {
    this.clock = advancePhase(this.clock);
    return this.clock;
  }

  /**
   * Advance by exactly four phases (one full day).
   */
  stepDay(): PhaseClock {
    this.clock = advanceDay(this.clock);
    return this.clock;
  }

  // ----------------------------------------------------------
  // Scene lifecycle
  // ----------------------------------------------------------

  /**
   * Opens a new scene session from a SceneFrame.
   * The frame is frozen at hand-off; the session records the current clock.
   */
  openScene(frame: SceneFrame): SceneSession {
    return createSceneSession(frame, this.clock);
  }

  /**
   * Validates and appends a decision to the session, returning a new immutable session.
   *
   * Validation rules:
   * - decision.sceneId must match frame.sceneId
   * - decision.agentId must be in frame.participantIds (normalizes if not, rather than rejecting)
   */
  recordDecision(
    session: SceneSession,
    decision: AgentDecision
  ): SceneSession {
    // sceneId must match
    if (decision.sceneId !== session.frame.sceneId) {
      throw new Error(
        `Decision sceneId '${decision.sceneId}' does not match session sceneId '${session.frame.sceneId}'`
      );
    }

    // agentId must be in participantIds — otherwise normalize (mark) but still accept
    const isParticipant = (session.frame.participantIds as readonly AgentId[]).includes(decision.agentId);
    if (!isParticipant) {
      // We still record it but it will be marked as normalized during resolution
    }

    const updatedDecisions: readonly AgentDecision[] = Object.freeze([
      ...session.decisions,
      decision,
    ]);

    return Object.freeze({
      frame: session.frame,
      decisions: updatedDecisions,
      startedAt: session.startedAt,
    });
  }

  // ----------------------------------------------------------
  // Serialization (P6)
  // ----------------------------------------------------------

  serialize(): SerializedSceneState {
    return { clock: this.clock };
  }

  rehydrate(state: SerializedSceneState): void {
    this.clock = state.clock;
  }

  /**
   * Resolves the session into an immutable SceneOutcome.
   * SceneEngine is the sole writer of SceneOutcome.
   */
  resolveScene(session: SceneSession): SceneOutcome {
    const { frame, decisions, startedAt } = session;
    const endedAt = this.clock;

    // Build normalized action records
    const normalizedActions: NormalizedAction[] = decisions.map((decision) => {
      const isParticipant = (frame.participantIds as readonly AgentId[]).includes(
        decision.agentId
      );
      if (!isParticipant) {
        return Object.freeze({
          originalDecisionId: decision.decisionId,
          wasNormalized: true,
          reason: `Agent '${decision.agentId}' is not in participantIds`,
        });
      }
      return Object.freeze({
        originalDecisionId: decision.decisionId,
        wasNormalized: false,
      });
    });

    const allActionsValid = normalizedActions.every((na) => !na.wasNormalized);

    const validity: OutcomeValidity = Object.freeze({
      allActionsValid,
      normalizedActions: Object.freeze(normalizedActions),
    });

    const proposedDeltas = createProposedDeltas();

    return createSceneOutcome({
      sceneId: frame.sceneId,
      sceneType: frame.sceneType,
      location: frame.location,
      participantIds: frame.participantIds,
      orderedActions: decisions,
      proposedDeltas,
      validity,
      startedAt,
      endedAt,
    });
  }
}
