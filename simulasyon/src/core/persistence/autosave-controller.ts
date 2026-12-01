import { SceneOutcome } from '../domain/scene.js';
import { PersistenceManager, EngineBundle } from './persistence-manager.js';
import { SimulationSnapshot } from './simulation-snapshot.js';

/**
 * AutosaveController — boundary-event-driven autosave trigger.
 *
 * Autosave fires ONLY at named simulation boundaries. It never uses
 * real-world timers (no setInterval, no setTimeout). The simulation
 * loop calls the appropriate notification method after each boundary.
 *
 * Boundary methods that are SAFE to call (outside of any active scene):
 * - afterSceneOutcome()    — called after SceneOutcome is resolved and immutable
 * - afterElectionResult()  — called after an election concludes
 * - afterPhaseTransition() — called after the clock advances a full phase
 * - afterMajorStateChange() — called after a significant societal shift
 *
 * Methods that MUST NEVER be called mid-decision or mid-outcome creation:
 * These guards cannot be enforced mechanically — the simulation loop must
 * call these methods at the correct boundary points only.
 *
 * pause()/resume() suppress snapshot emission during planned non-boundary
 * windows (e.g., restore, initialization). The isRestoring guard on the
 * PersistenceManager also prevents double-saves during restore.
 */
export class AutosaveController {
  private active = true;

  constructor(
    private readonly pm: PersistenceManager,
    private readonly engines: EngineBundle,
  ) {}

  /**
   * Call after a SceneOutcome is fully resolved and immutable.
   * Never call while a SceneOutcome is still being constructed.
   */
  afterSceneOutcome(_outcome: SceneOutcome): SimulationSnapshot | null {
    if (!this.active) return null;
    return this.pm.snapshot('post-scene', this.engines);
  }

  /**
   * Call after an election result is finalized and immutable.
   */
  afterElectionResult(): SimulationSnapshot | null {
    if (!this.active) return null;
    return this.pm.snapshot('post-election', this.engines);
  }

  /**
   * Call after the PhaseClock has advanced and all state engines have
   * applied any phase-transition effects.
   */
  afterPhaseTransition(): SimulationSnapshot | null {
    if (!this.active) return null;
    return this.pm.snapshot('phase-transition', this.engines);
  }

  /**
   * Call after a major town-state change (band crossing, office change).
   */
  afterMajorStateChange(): SimulationSnapshot | null {
    if (!this.active) return null;
    return this.pm.snapshot('major-state-change', this.engines);
  }

  /**
   * Suppress snapshot emission. Use during restore or initialization.
   * Must always be paired with resume().
   */
  pause(): void {
    this.active = false;
  }

  /**
   * Resume normal snapshot emission after pause().
   */
  resume(): void {
    this.active = true;
  }

  isActive(): boolean {
    return this.active;
  }
}
