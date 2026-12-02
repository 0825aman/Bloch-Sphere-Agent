/**
 * Coordinate mapping utilities extracted from index 1.html.
 *
 * The quantum Bloch sphere uses a right-handed coordinate system:
 *   +Z = |0⟩ (north pole)
 *   -Z = |1⟩ (south pole)
 *   +X = |+⟩
 *   +Y = |+i⟩
 *
 * Three.js uses Y-up, so we remap:
 *   quantum (x, y, z)  →  three.js (x, z, -y)
 */

export interface Vec3 {
  x: number
  y: number
  z: number
}

/**
 * Convert a quantum Bloch vector (x, y, z) to Three.js world coordinates.
 * Quantum Z becomes Three.js Y (up axis).
 * Quantum Y becomes Three.js -Z (depth axis, negated).
 */
export function qToThree(q: Vec3): Vec3 {
  return { x: q.x, y: q.z, z: -q.y }
}

/**
 * Convert Three.js world coordinates back to quantum Bloch vector space.
 */
export function threeToQ(t: Vec3): Vec3 {
  return { x: t.x, y: -t.z, z: t.y }
}

/**
 * Compute polar angle θ (degrees) and azimuthal angle φ (degrees)
 * from a normalised Bloch vector in quantum coordinates.
 */
export function blochAngles(q: Vec3): { thetaDeg: number; phiDeg: number } {
  const z = Math.max(-1, Math.min(1, q.z))
  const thetaDeg = (Math.acos(z) * 180) / Math.PI
  let phiDeg = (Math.atan2(q.y, q.x) * 180) / Math.PI
  // Treat near-pole states as φ = 0
  if (Math.abs(q.x) < 1e-3 && Math.abs(q.y) < 1e-3) phiDeg = 0
  return { thetaDeg, phiDeg }
}

/** Zero-out near-zero components for clean display. */
export function cleanZero(n: number, eps = 1e-4): number {
  return Math.abs(n) < eps ? 0 : n
}
