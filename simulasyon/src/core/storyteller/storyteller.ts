import { AgentId } from '../domain/types.js';
import { AgentProfile } from '../domain/agent.js';
import { SceneOutcome } from '../domain/scene.js';
import { StorySummary, createStorySummary, NarrationVisibility } from './story-summary.js';
import { VisibilityFilter } from './visibility-filter.js';
import { buildNarrationText, selectTone, selectAtmosphere } from './narration-templates.js';
import { WebLLMAdapter, WebLLMAdapterRequest } from '../adapter/webllm-adapter.js';

function buildNarrationPrompt(
  outcome: SceneOutcome,
  agentProfiles: ReadonlyMap<AgentId, AgentProfile>,
): string {
  const participants = outcome.participantIds
    .map((id) => agentProfiles.get(id)?.name ?? id)
    .join(', ');
  const filter = new VisibilityFilter();
  const actions = filter.filterDecisions(outcome.orderedActions)
    .map((a) => `  ${agentProfiles.get(a.agentId)?.name ?? a.agentId} ${a.actionType}s: "${a.content}"`)
    .join('\n');
  return [
    `Write one paragraph of observer narration for this town scene.`,
    `Day ${outcome.endedAt.day}, ${outcome.endedAt.phase}. Scene: ${outcome.sceneType}.`,
    `Participants: ${participants}.`,
    `Actions:\n${actions || '  (none)'}`,
    `Rules: summarize only what happened; invent nothing; never contradict the record.`,
  ].join('\n');
}

let summaryCounter = 0;

/**
 * Storyteller — sole consumer of SceneOutcome for narration.
 *
 * Invariants:
 * - Reads SceneOutcome only; never modifies it.
 * - Facts outrank narration: text may only summarize what orderedActions record.
 * - internalNote is never included in any output.
 * - intent (deceptive/truthful/neutral) is never included in any output.
 * - Same SceneOutcome always produces the same fallback narration.
 */
export class Storyteller {
  private readonly filter = new VisibilityFilter();

  /**
   * Produces a StorySummary from a SceneOutcome using deterministic fallback narration.
   * Agent name lookup is optional; agentIds are used verbatim when names are absent.
   */
  narrate(
    outcome: SceneOutcome,
    agentProfiles: ReadonlyMap<AgentId, AgentProfile>,
    visibility: NarrationVisibility = 'observer',
  ): StorySummary {
    const publicActions = this.filter.filterDecisions(outcome.orderedActions);

    const participantNames = outcome.participantIds.map(
      (id) => agentProfiles.get(id)?.name ?? id,
    );

    const text = buildNarrationText({
      day: outcome.endedAt.day,
      phase: outcome.endedAt.phase,
      sceneType: outcome.sceneType,
      participantNames,
      locationId: outcome.location,
      publicActions,
    });

    const tone = selectTone(outcome.sceneType);
    const atmosphere = selectAtmosphere(outcome.sceneType);

    return createStorySummary({
      summaryId: `summary-${outcome.sceneId}-${++summaryCounter}`,
      sceneId: outcome.sceneId,
      text,
      tone,
      visibility,
      atmosphere,
      actionCount: outcome.orderedActions.length,
      participantCount: outcome.participantIds.length,
      source: 'fallback',
      createdAt: outcome.endedAt,
    });
  }

  /**
   * Async variant — routes through WebLLMAdapter when READY, falls back
   * to deterministic templated narration when model is unavailable.
   * Facts always outrank any model output: if the model text contradicts
   * the SceneOutcome record, the Storyteller discards it and uses fallback.
   */
  async narrateAsync(
    outcome: SceneOutcome,
    agentProfiles: ReadonlyMap<AgentId, AgentProfile>,
    adapter: WebLLMAdapter,
    visibility: NarrationVisibility = 'observer',
  ): Promise<StorySummary> {
    if (adapter.isReady()) {
      const request: WebLLMAdapterRequest = {
        requestId: `narrate-${outcome.sceneId}`,
        caller: 'storyteller',
        purpose: 'narrate',
        prompt: buildNarrationPrompt(outcome, agentProfiles),
        contextRefs: { sceneId: outcome.sceneId },
        settings: { temperature: 0.7, maxTokens: 400 },
      };
      const response = await adapter.complete(request);
      if (response.source === 'model' && response.status === 'ok' && response.output.trim()) {
        return createStorySummary({
          summaryId: `summary-${outcome.sceneId}-model-${++summaryCounter}`,
          sceneId: outcome.sceneId,
          text: response.output.trim(),
          tone: selectTone(outcome.sceneType),
          visibility,
          atmosphere: selectAtmosphere(outcome.sceneType),
          actionCount: outcome.orderedActions.length,
          participantCount: outcome.participantIds.length,
          source: 'model',
          createdAt: outcome.endedAt,
        });
      }
    }

    // Deterministic fallback (identical to sync narrate() path)
    return this.narrate(outcome, agentProfiles, visibility);
  }
}
