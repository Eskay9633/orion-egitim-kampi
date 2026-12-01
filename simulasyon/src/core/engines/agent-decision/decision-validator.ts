import { ActionType } from '../../domain/types.js';
import { AgentDecision, createAgentDecision } from '../../domain/scene.js';
import { AgentContext } from './agent-context.js';

export interface ValidationResult {
  readonly isValid: boolean;
  readonly decision: AgentDecision;
  readonly wasNormalized: boolean;
  readonly reason?: string;
}

const VALID_ACTION_TYPES = new Set<ActionType>([
  'Speak', 'Whisper', 'Accuse', 'Defend', 'Propose', 'Agree',
  'Disagree', 'Threaten', 'Bribe', 'Reveal', 'Deceive',
  'Observe', 'Leave', 'Join',
]);

function makeObserveFallback(decision: AgentDecision, context: AgentContext, reason: string): ValidationResult {
  const normalized = createAgentDecision({
    sceneId: context.frame.sceneId,
    agentId: context.agentId,
    turnIndex: decision.turnIndex,
    actionType: 'Observe',
    content: '',
    targets: [],
    intent: 'neutral',
    internalNote: `[normalized] ${reason}`,
    createdAt: context.clock,
  });
  return { isValid: false, decision: normalized, wasNormalized: true, reason };
}

export function validateDecision(
  decision: AgentDecision,
  context: AgentContext,
): ValidationResult {
  // Self-scope: decision must be authored for the acting agent only
  if (decision.agentId !== context.agentId) {
    return makeObserveFallback(decision, context, `self-scope violation: decision agentId '${decision.agentId}' does not match context agentId '${context.agentId}'`);
  }

  // Capability check: actionType must be a known valid type
  if (!VALID_ACTION_TYPES.has(decision.actionType)) {
    return makeObserveFallback(decision, context, `invalid action type: '${decision.actionType}'`);
  }

  // Schema: sceneId must match the frame
  if (decision.sceneId !== context.frame.sceneId) {
    return makeObserveFallback(decision, context, `sceneId mismatch: '${decision.sceneId}' vs frame '${context.frame.sceneId}'`);
  }

  // Muhatap: yalnız sahnedeki diğer katılımcılar hedef alınabilir (model sahne dışını ya da
  // kendini hedef gösterirse o hedefler düşürülür; eylem korunur)
  const allowed = new Set(context.frame.participantIds.filter((id) => id !== context.agentId));
  const badTargets = decision.targets.filter((t) => !allowed.has(t));
  if (badTargets.length > 0) {
    const cleaned = createAgentDecision({
      ...decision,
      targets: decision.targets.filter((t) => allowed.has(t)),
    });
    return { isValid: true, decision: cleaned, wasNormalized: true, reason: `sahne dışı muhatap düşürüldü: ${badTargets.join(', ')}` };
  }

  return { isValid: true, decision, wasNormalized: false };
}
