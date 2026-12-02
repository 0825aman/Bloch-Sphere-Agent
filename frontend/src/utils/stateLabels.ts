/**
 * Named quantum state recognition extracted from index 1.html.
 *
 * Maps a normalised Bloch vector to a human-readable state label.
 * Uses an epsilon tolerance to match vectors near the cardinal poles/axes.
 */

import { Vec3, cleanZero } from './blochCoordinates'

const EPS = 0.03

export function getStateLabel(raw: Vec3): string {
  const x = cleanZero(raw.x)
  const y = cleanZero(raw.y)
  const z = cleanZero(raw.z)

  if (Math.hypot(x, y, z - 1) < EPS)  return '|0⟩ (+Z)'
  if (Math.hypot(x, y, z + 1) < EPS)  return '|1⟩ (-Z)'
  if (Math.hypot(x - 1, y, z) < EPS)  return '|+⟩ (+X)'
  if (Math.hypot(x + 1, y, z) < EPS)  return '|-⟩ (-X)'
  if (Math.hypot(x, y - 1, z) < EPS)  return '|+i⟩ (+Y)'
  if (Math.hypot(x, y + 1, z) < EPS)  return '|-i⟩ (-Y)'
  return 'Superposition'
}
