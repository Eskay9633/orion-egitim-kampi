import { AgentId, ActionType, makeDecisionId } from '../../domain/types.js';
import { AgentProfile, AgentState } from '../../domain/agent.js';
import { PhaseClock } from '../../domain/phase-clock.js';
import { SceneFrame, AgentDecision, createAgentDecision } from '../../domain/scene.js';
import { MemoryEngine } from '../memory/memory-engine.js';
import { RelationshipEngine } from '../relationship/relationship-engine.js';
import { SocietyEngine } from '../society/society-engine.js';
import { AgentContext } from './agent-context.js';
import { ContextAssembler } from './context-assembler.js';
import { DeterministicFallbackEngine } from './deterministic-fallback.js';
import { validateDecision } from './decision-validator.js';
import { WebLLMAdapter, WebLLMAdapterRequest } from '../../adapter/webllm-adapter.js';

// ============================================================
// Prompt builder (adapter-side input contract §9)
// ============================================================

const ACTION_TYPES: readonly ActionType[] = [
  'Speak', 'Whisper', 'Accuse', 'Defend', 'Propose', 'Agree',
  'Disagree', 'Threaten', 'Bribe', 'Reveal', 'Deceive',
  'Observe', 'Leave', 'Join',
];

function buildDecisionPrompt(context: AgentContext): string {
  const { profile, state, frame } = context;
  const goals = profile.publicGoals.slice(0, 2).map((g) => g.description).join('; ');
  const moodTag = state.mood.valence > 0.3 ? 'positive' : state.mood.valence < -0.3 ? 'negative' : 'neutral';
  return [
    `You are ${profile.name}, a ${profile.occupation}.`,
    `Mood: ${moodTag}. Goals: ${goals || 'none stated'}.`,
    `Scene: ${frame.situation}`,
    `Choose ONE action from: ${ACTION_TYPES.join(', ')}.`,
    `Reply with ONLY valid JSON: {"actionType":"<type>","content":"<what you say or do>","targets":["<agentId>"]}`,
  ].join('\n');
}

function parseModelProposal(
  output: string,
  agentId: AgentId,
  frame: SceneFrame,
  clock: PhaseClock,
): AgentDecision | null {
  try {
    const parsed = JSON.parse(output.trim()) as Record<string, unknown>;
    const actionType = parsed['actionType'] as string;
    if (!ACTION_TYPES.includes(actionType as ActionType)) return null;
    const content = typeof parsed['content'] === 'string' ? parsed['content'] : '';
    const rawTargets = Array.isArray(parsed['targets']) ? (parsed['targets'] as string[]) : [];
    return createAgentDecision({
      decisionId: makeDecisionId(`model-${agentId}-${clock.phaseIndex}`),
      sceneId: frame.sceneId,
      agentId,
      turnIndex: 0,
      actionType: actionType as ActionType,
      content,
      targets: rawTargets.map((t) => t as AgentId),
      intent: 'neutral',
      internalNote: '',
      createdAt: clock,
    });
  } catch {
    return null;
  }
}

// ============================================================
// AgentDecisionEngine
// ============================================================

export class AgentDecisionEngine {
  private readonly assembler: ContextAssembler;
  private readonly fallback: DeterministicFallbackEngine;

  constructor(
    memoryEngine: MemoryEngine,
    relationshipEngine: RelationshipEngine,
    societyEngine: SocietyEngine,
  ) {
    this.assembler = new ContextAssembler(memoryEngine, relationshipEngine, societyEngine);
    this.fallback = new DeterministicFallbackEngine();
  }

  /**
   * Generates an AgentDecision for exactly ONE agent.
   * May never decide for another agent.
   */
  decide(
    agentId: AgentId,
    profile: AgentProfile,
    state: AgentState,
    frame: SceneFrame,
    clock: PhaseClock,
    seed: number,
    priorTurns: readonly AgentDecision[] = [],
  ): AgentDecision {
    if (profile.agentId !== agentId) {
      throw new Error(
        `AgentDecisionEngine self-scope violation: profile.agentId '${profile.agentId}' does not match agentId '${agentId}'`,
      );
    }

    const context = this.assembler.assemble(agentId, profile, state, frame, clock, priorTurns);
    const raw = this.fallback.generate(context, seed);
    const { decision } = validateDecision(raw, context);
    return decision;
  }

  /**
   * Async variant — routes through the WebLLMAdapter when READY, falls
   * back to deterministic generation when the model is unavailable.
   * The existing sync decide() is unchanged for P3 compatibility.
   */
  async decideAsync(
    agentId: AgentId,
    profile: AgentProfile,
    state: AgentState,
    frame: SceneFrame,
    clock: PhaseClock,
    seed: number,
    adapter: WebLLMAdapter,
    priorTurns: readonly AgentDecision[] = [],
  ): Promise<AgentDecision> {
    if (profile.agentId !== agentId) {
      throw new Error(
        `AgentDecisionEngine self-scope violation: profile.agentId '${profile.agentId}' does not match agentId '${agentId}'`,
      );
    }

    const context = this.assembler.assemble(agentId, profile, state, frame, clock, priorTurns);

    if (adapter.isReady()) {
      const request: WebLLMAdapterRequest = {
        requestId: `decide-${agentId}-${seed}`,
        caller: 'agent-decision',
        purpose: 'decide',
        prompt: buildDecisionPrompt(context),
        contextRefs: { agentId, sceneId: frame.sceneId },
        settings: { temperature: 0.8, maxTokens: 200 },
      };
      const response = await adapter.complete(request);
      if (response.source === 'model' && response.status === 'ok' && response.output) {
        const proposal = parseModelProposal(response.output, agentId, frame, clock);
        if (proposal) {
          const { decision } = validateDecision(proposal, context);
          return decision;
        }
      }
    }

    // Deterministic fallback (identical to sync decide() path)
    const raw = this.fallback.generate(context, seed);
    const { decision } = validateDecision(raw, context);
    return decision;
  }

  /**
   * Assembles context only, without generating a decision.
   * Useful for inspection and testing.
   */
  assembleContext(
    agentId: AgentId,
    profile: AgentProfile,
    state: AgentState,
    frame: SceneFrame,
    clock: PhaseClock,
    priorTurns: readonly AgentDecision[] = [],
  ): AgentContext {
    return this.assembler.assemble(agentId, profile, state, frame, clock, priorTurns);
  }
}
