import { Phase, PHASES } from './types.js';

// ============================================================
// PhaseClock — immutable value object
// ============================================================

export interface PhaseClock {
  readonly day: number;
  readonly phase: Phase;
  /** Monotonically increasing; never decreases. Starts at 0. */
  readonly phaseIndex: number;
}

/**
 * Creates the initial PhaseClock. day=1, phase=Morning, phaseIndex=0.
 * The returned object is frozen.
 */
export function createPhaseClock(): PhaseClock {
  return Object.freeze({ day: 1, phase: 'Morning' as Phase, phaseIndex: 0 });
}

/**
 * Returns a new PhaseClock advanced by one phase.
 * Morning → Afternoon → Evening → Night → (next day) Morning
 * phaseIndex always increments by 1.
 */
export function advancePhase(clock: PhaseClock): PhaseClock {
  const currentIndex = PHASES.indexOf(clock.phase);
  const nextPhaseIndex = (currentIndex + 1) % PHASES.length;
  const nextPhase = PHASES[nextPhaseIndex];
  const rolledOver = nextPhaseIndex === 0;
  return Object.freeze({
    day: rolledOver ? clock.day + 1 : clock.day,
    phase: nextPhase,
    phaseIndex: clock.phaseIndex + 1,
  });
}

/**
 * Returns a new PhaseClock advanced by exactly four phases (one full day).
 */
export function advanceDay(clock: PhaseClock): PhaseClock {
  let c = clock;
  for (let i = 0; i < 4; i++) {
    c = advancePhase(c);
  }
  return c;
}

/**
 * Returns true for daytime phases (Morning, Afternoon).
 */
export function isDayPhase(phase: Phase): boolean {
  return phase === 'Morning' || phase === 'Afternoon';
}

/**
 * Returns true for nighttime phases (Evening, Night).
 */
export function isNightPhase(phase: Phase): boolean {
  return phase === 'Evening' || phase === 'Night';
}

/**
 * Returns true if clockA is strictly before clockB (by phaseIndex).
 */
export function isBefore(clockA: PhaseClock, clockB: PhaseClock): boolean {
  return clockA.phaseIndex < clockB.phaseIndex;
}

/**
 * Returns true if clockA and clockB represent the same point in time.
 */
export function isSamePhase(clockA: PhaseClock, clockB: PhaseClock): boolean {
  return clockA.phaseIndex === clockB.phaseIndex;
}
