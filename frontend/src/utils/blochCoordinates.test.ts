import { describe, it, expect } from 'vitest'
import { getStateLabel } from '../utils/stateLabels'
import { qToThree, threeToQ, blochAngles, cleanZero } from '../utils/blochCoordinates'

describe('blochCoordinates', () => {
  it('qToThree maps |0⟩ (+Z in quantum) to Three.js Y-up', () => {
    const t = qToThree({ x: 0, y: 0, z: 1 })
    expect(t.x).toBeCloseTo(0)
    expect(t.y).toBeCloseTo(1)
    expect(t.z).toBeCloseTo(0)
  })

  it('qToThree maps |+i⟩ (+Y in quantum) to Three.js -Z', () => {
    const t = qToThree({ x: 0, y: 1, z: 0 })
    expect(t.x).toBeCloseTo(0)
    expect(t.y).toBeCloseTo(0)
    expect(t.z).toBeCloseTo(-1)
  })

  it('threeToQ is the inverse of qToThree', () => {
    const q = { x: 0.5, y: 0.3, z: 0.8 }
    const roundtrip = threeToQ(qToThree(q))
    expect(roundtrip.x).toBeCloseTo(q.x)
    expect(roundtrip.y).toBeCloseTo(q.y)
    expect(roundtrip.z).toBeCloseTo(q.z)
  })

  it('blochAngles for |0⟩ returns theta=0, phi=0', () => {
    const { thetaDeg, phiDeg } = blochAngles({ x: 0, y: 0, z: 1 })
    expect(thetaDeg).toBeCloseTo(0, 1)
    expect(phiDeg).toBeCloseTo(0, 1)
  })

  it('blochAngles for |1⟩ returns theta=180', () => {
    const { thetaDeg } = blochAngles({ x: 0, y: 0, z: -1 })
    expect(thetaDeg).toBeCloseTo(180, 1)
  })

  it('cleanZero removes near-zero values', () => {
    expect(cleanZero(1e-5)).toBe(0)
    expect(cleanZero(0.5)).toBe(0.5)
    expect(cleanZero(-1e-5)).toBe(0)
  })
})

describe('stateLabels', () => {
  it('recognises |0⟩', () => expect(getStateLabel({ x: 0, y: 0, z: 1 })).toBe('|0⟩ (+Z)'))
  it('recognises |1⟩', () => expect(getStateLabel({ x: 0, y: 0, z: -1 })).toBe('|1⟩ (-Z)'))
  it('recognises |+⟩', () => expect(getStateLabel({ x: 1, y: 0, z: 0 })).toBe('|+⟩ (+X)'))
  it('recognises |-⟩', () => expect(getStateLabel({ x: -1, y: 0, z: 0 })).toBe('|-⟩ (-X)'))
  it('recognises |+i⟩', () => expect(getStateLabel({ x: 0, y: 1, z: 0 })).toBe('|+i⟩ (+Y)'))
  it('recognises |-i⟩', () => expect(getStateLabel({ x: 0, y: -1, z: 0 })).toBe('|-i⟩ (-Y)'))
  it('labels superposition', () => expect(getStateLabel({ x: 0.6, y: 0.3, z: 0.5 })).toBe('Superposition'))
})
