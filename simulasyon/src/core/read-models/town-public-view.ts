import { AgentId, Phase } from '../domain/types.js';
import { SocietyMetrics } from '../domain/town-state.js';
import { PhaseClock } from '../domain/phase-clock.js';

export interface TownPublicView {
  readonly day: number;
  readonly phase: Phase;
  readonly phaseIndex: number;
  readonly stability: number;
  readonly prosperity: number;
  readonly unrest: number;
  // corruption deliberately excluded — hidden metric
  readonly mayorId: AgentId | undefined;
}

export function projectTownView(
  clock: PhaseClock,
  metrics: SocietyMetrics,
  mayorId?: AgentId,
): TownPublicView {
  return Object.freeze({
    day: clock.day,
    phase: clock.phase,
    phaseIndex: clock.phaseIndex,
    stability: metrics.stability,
    prosperity: metrics.prosperity,
    unrest: metrics.unrest,
    mayorId,
  });
}
