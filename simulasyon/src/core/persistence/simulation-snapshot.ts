import { SnapshotId } from '../domain/types.js';
import { PhaseClock } from '../domain/phase-clock.js';
import { SerializedSceneState } from '../engines/scene/scene-engine.js';
import { SerializedMemoryState } from '../engines/memory/memory-engine.js';
import { SerializedRelationshipState } from '../engines/relationship/relationship-engine.js';
import { SerializedSocietyState } from '../engines/society/society-engine.js';
import { SerializedElectionState } from '../engines/election/election-engine.js';
import { SerializedOrchestratorState } from '../engines/orchestrator/town-orchestrator.js';

export const SNAPSHOT_SCHEMA_VERSION = '1.0.0';

export type BoundaryEvent =
  | 'post-scene'
  | 'post-election'
  | 'phase-transition'
  | 'major-state-change';

export type RecoveryStatus =
  | { readonly kind: 'fresh' }
  | {
      readonly kind: 'restored';
      readonly snapshotId: SnapshotId;
      readonly boundary: BoundaryEvent;
      readonly clock: PhaseClock;
    }
  | {
      readonly kind: 'recovered';
      readonly snapshotId: SnapshotId;
      readonly boundary: BoundaryEvent;
      readonly clock: PhaseClock;
      readonly reason: string;
    }
  | { readonly kind: 'no-valid-snapshot' };

export interface OwnerSlices {
  readonly scene: SerializedSceneState;
  readonly memory: SerializedMemoryState;
  readonly relationship: SerializedRelationshipState;
  readonly society: SerializedSocietyState;
  readonly election: SerializedElectionState;
  readonly orchestrator: SerializedOrchestratorState;
}

export interface SimulationSnapshot {
  readonly snapshotId: SnapshotId;
  readonly schemaVersion: string;
  readonly phaseClock: PhaseClock;
  readonly boundary: BoundaryEvent;
  readonly slices: OwnerSlices;
  readonly checksum: string;
  readonly createdAt: PhaseClock;
}

/** FNV-1a 32-bit hash — pure JS, no dependencies. */
export function computeChecksum(data: string): string {
  let hash = 2166136261;
  for (let i = 0; i < data.length; i++) {
    hash ^= data.charCodeAt(i);
    hash = Math.imul(hash, 16777619) >>> 0;
  }
  return hash.toString(16).padStart(8, '0');
}

export function checksumSlices(slices: OwnerSlices): string {
  return computeChecksum(JSON.stringify(slices));
}

export interface SnapshotValidationResult {
  readonly valid: boolean;
  readonly reason?: string;
}

export function validateSnapshot(snap: SimulationSnapshot): SnapshotValidationResult {
  if (snap.schemaVersion !== SNAPSHOT_SCHEMA_VERSION) {
    return { valid: false, reason: `Schema version mismatch: expected ${SNAPSHOT_SCHEMA_VERSION}, got ${snap.schemaVersion}` };
  }
  const expected = checksumSlices(snap.slices);
  if (snap.checksum !== expected) {
    return { valid: false, reason: `Checksum mismatch: expected ${expected}, got ${snap.checksum}` };
  }
  return { valid: true };
}
