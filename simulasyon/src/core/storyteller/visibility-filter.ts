import { AgentId, ActionType } from '../domain/types.js';
import { AgentDecision } from '../domain/scene.js';

export interface PublicDecisionView {
  readonly agentId: AgentId;
  readonly turnIndex: number;
  readonly actionType: ActionType;
  readonly content: string;
  readonly targets: readonly AgentId[];
  // internalNote: deliberately excluded
  // intent: deliberately excluded
}

export class VisibilityFilter {
  /**
   * Strips private fields from an AgentDecision for public-safe projection.
   * Removes internalNote and intent entirely — never exposed in narration.
   */
  toPublicView(decision: AgentDecision): PublicDecisionView {
    return Object.freeze({
      agentId: decision.agentId,
      turnIndex: decision.turnIndex,
      actionType: decision.actionType,
      content: decision.content,
      targets: [...decision.targets],
    });
  }

  filterDecisions(decisions: readonly AgentDecision[]): readonly PublicDecisionView[] {
    return Object.freeze(decisions.map((d) => this.toPublicView(d)));
  }
}
