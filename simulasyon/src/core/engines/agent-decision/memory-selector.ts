import { AgentId } from '../../domain/types.js';
import { Memory } from '../../domain/memory.js';
import { PhaseClock } from '../../domain/phase-clock.js';
import { SceneFrame } from '../../domain/scene.js';

export interface MemorySelectorOptions {
  readonly maxMemories?: number;
  readonly includeDecayed?: boolean;
}

function recencyScore(memory: Memory, clock: PhaseClock): number {
  const phasesElapsed = Math.max(0, clock.phaseIndex - memory.createdAt.phaseIndex);
  return Math.exp(-phasesElapsed * 0.1);
}

function emotionalScore(memory: Memory): number {
  return Math.abs(memory.emotionalValence);
}

function participantScore(memory: Memory, participantIds: readonly AgentId[]): number {
  const involvedCount = memory.relatedAgentIds.filter((id) => participantIds.includes(id)).length;
  return Math.min(1, involvedCount * 0.4);
}

export function selectMemories(
  memories: readonly Memory[],
  frame: SceneFrame,
  clock: PhaseClock,
  options: MemorySelectorOptions = {},
): readonly Memory[] {
  const { maxMemories = 10, includeDecayed = false } = options;

  const candidates = includeDecayed ? memories : memories.filter((m) => !m.isDecayed);

  const scored = candidates.map((memory) => {
    const score =
      recencyScore(memory, clock) * 0.4 +
      emotionalScore(memory) * 0.3 +
      participantScore(memory, frame.participantIds) * 0.2 +
      memory.importance * 0.1;
    return { memory, score };
  });

  scored.sort((a, b) => b.score - a.score);

  return Object.freeze(scored.slice(0, maxMemories).map((s) => s.memory));
}
