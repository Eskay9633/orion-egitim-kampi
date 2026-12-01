import { makeSnapshotId } from '../domain/types.js';
import { SceneEngine } from '../engines/scene/scene-engine.js';
import { MemoryEngine } from '../engines/memory/memory-engine.js';
import { RelationshipEngine } from '../engines/relationship/relationship-engine.js';
import { SocietyEngine } from '../engines/society/society-engine.js';
import { ElectionEngine } from '../engines/election/election-engine.js';
import { TownOrchestrator } from '../engines/orchestrator/town-orchestrator.js';
import {
  SNAPSHOT_SCHEMA_VERSION,
  BoundaryEvent,
  OwnerSlices,
  RecoveryStatus,
  SimulationSnapshot,
  checksumSlices,
  validateSnapshot,
} from './simulation-snapshot.js';

export const DEFAULT_RING_SIZE = 5;

/**
 * All owned engines, each holding its own serializable state.
 * PersistenceManager never touches engine state directly —
 * it calls serialize()/rehydrate() via each owner's contract.
 */
export interface EngineBundle {
  readonly scene: SceneEngine;
  readonly memory: MemoryEngine;
  readonly relationship: RelationshipEngine;
  readonly society: SocietyEngine;
  readonly election: ElectionEngine;
  readonly orchestrator: TownOrchestrator;
}

let snapshotSeq = 0;

function collectSlices(engines: EngineBundle): OwnerSlices {
  return {
    scene: engines.scene.serialize(),
    memory: engines.memory.serialize(),
    relationship: engines.relationship.serialize(),
    society: engines.society.serialize(),
    election: engines.election.serialize(),
    orchestrator: engines.orchestrator.serialize(),
  };
}

function applySlices(slices: OwnerSlices, engines: EngineBundle): void {
  engines.scene.rehydrate(slices.scene);
  engines.memory.rehydrate(slices.memory);
  engines.relationship.rehydrate(slices.relationship);
  engines.society.rehydrate(slices.society);
  engines.election.rehydrate(slices.election);
  engines.orchestrator.rehydrate(slices.orchestrator);
}

/**
 * PersistenceManager — owns the snapshot lifecycle only.
 *
 * Invariants:
 * - Never stores simulation state directly — calls each engine's serialize/rehydrate.
 * - Snapshots are taken only at valid state boundaries (caller's responsibility).
 * - Corrupted snapshots are never loaded silently — validation occurs before restore.
 * - Ring retains the last maxRingSize valid snapshots.
 * - isRestoring guard prevents saves during restore.
 */
export class PersistenceManager {
  private readonly ring: SimulationSnapshot[] = [];
  private readonly maxRingSize: number;
  private isRestoring = false;
  private recoveryStatus: RecoveryStatus = { kind: 'fresh' };

  constructor(maxRingSize = DEFAULT_RING_SIZE) {
    this.maxRingSize = maxRingSize;
  }

  /**
   * Capture a boundary snapshot from all owning engines.
   * Must only be called at valid state boundaries — never mid-decision,
   * never mid-outcome creation, never during partial restore.
   */
  snapshot(boundary: BoundaryEvent, engines: EngineBundle): SimulationSnapshot {
    if (this.isRestoring) {
      throw new Error('PersistenceManager: cannot take snapshot during restore');
    }

    const clock = engines.scene.getClock();
    const slices = collectSlices(engines);
    const checksum = checksumSlices(slices);

    const snap: SimulationSnapshot = Object.freeze({
      snapshotId: makeSnapshotId(`snap-${++snapshotSeq}`),
      schemaVersion: SNAPSHOT_SCHEMA_VERSION,
      phaseClock: clock,
      boundary,
      slices: Object.freeze(slices),
      checksum,
      createdAt: clock,
    });

    this.ring.push(snap);
    while (this.ring.length > this.maxRingSize) {
      this.ring.shift();
    }

    return snap;
  }

  /**
   * Restore all engines from the latest valid snapshot.
   * Falls back through the ring on corruption.
   * Returns recovery status for display (never blocks).
   */
  restore(engines: EngineBundle): RecoveryStatus {
    this.isRestoring = true;
    try {
      const latestIndex = this.ring.length - 1;
      for (let i = latestIndex; i >= 0; i--) {
        const snap = this.ring[i]!;
        const validation = validateSnapshot(snap);
        if (!validation.valid) continue;

        applySlices(snap.slices, engines);

        if (i === latestIndex) {
          this.recoveryStatus = {
            kind: 'restored',
            snapshotId: snap.snapshotId,
            boundary: snap.boundary,
            clock: snap.phaseClock,
          };
        } else {
          this.recoveryStatus = {
            kind: 'recovered',
            snapshotId: snap.snapshotId,
            boundary: snap.boundary,
            clock: snap.phaseClock,
            reason: 'Latest snapshot was corrupted; fell back to earlier snapshot.',
          };
        }
        return this.recoveryStatus;
      }

      this.recoveryStatus = { kind: 'no-valid-snapshot' };
      return this.recoveryStatus;
    } finally {
      this.isRestoring = false;
    }
  }

  getRecoveryStatus(): RecoveryStatus {
    return this.recoveryStatus;
  }

  getRingSize(): number {
    return this.ring.length;
  }

  getSnapshots(): readonly SimulationSnapshot[] {
    return [...this.ring];
  }

  getLatestSnapshot(): SimulationSnapshot | undefined {
    return this.ring[this.ring.length - 1];
  }

  isCurrentlyRestoring(): boolean {
    return this.isRestoring;
  }
}
