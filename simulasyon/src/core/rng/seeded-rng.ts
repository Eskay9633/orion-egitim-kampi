// ============================================================
// Seeded PRNG — mulberry32 algorithm
// ============================================================

/**
 * Creates a seeded pseudo-random number generator using the mulberry32 algorithm.
 * Returns values in [0, 1).
 *
 * No Date.now() — purely deterministic given the seed.
 */
export function createSeededRng(seed: number): () => number {
  let s = seed >>> 0;
  return function (): number {
    s = (s + 0x6D2B79F5) >>> 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 0x100000000;
  };
}
