/**
 * BlochSphereRenderer — Three.js Bloch sphere visualization.
 *
 * Physics correctness:
 *   Quantum frame: +Z=|0⟩, -Z=|1⟩, +X=|+⟩, +Y=|+i⟩
 *   Three.js Y-up:  quantum(x,y,z) → three(x, z, -y)
 *
 * Animation model:
 *   Each gate has a canonical rotation axis AND rotation angle in quantum frame.
 *   The arrow animates using applyAxisAngle(axis, angle * ease) — the TRUE
 *   physical rotation, not the shortest geodesic arc.
 *
 * Trail: persists until the NEXT gate is applied (not on a timer).
 * Axis: shown during and after animation for AXIS_LINGER_MS.
 * Resize: ResizeObserver keeps canvas in sync with panel drag.
 */

import { useEffect, useRef } from 'react'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import type { BlochVector } from '../../types/simulation'
import { qToThree } from '../../utils/blochCoordinates'
import { useUIStore } from '../../store/uiStore'

interface Props {
  blochVector: BlochVector
  magnitude?: number
  /** Raw gate type key — only changes when a gate is actually applied. */
  gateType?: string
  className?: string
}

// ── Gate physical rotation: axis (quantum frame) + angle (radians) ────────────
// axis is normalised inside the effect.
// angle: the gate's full rotation angle around that axis.
const GATE_PHYSICS: Record<string, {
  axis: { x: number; y: number; z: number }
  angle: number
}> = {
  X:    { axis: { x: 1, y: 0, z: 0 }, angle: Math.PI },         // 180° around X
  Y:    { axis: { x: 0, y: 1, z: 0 }, angle: Math.PI },         // 180° around Y
  Z:    { axis: { x: 0, y: 0, z: 1 }, angle: Math.PI },         // 180° around Z
  H:    { axis: { x: 1, y: 0, z: 1 }, angle: Math.PI },         // 180° around (X+Z)/√2
  S:    { axis: { x: 0, y: 0, z: 1 }, angle: Math.PI / 2 },     // 90° around Z
  Sdg:  { axis: { x: 0, y: 0, z: 1 }, angle: -Math.PI / 2 },   // -90° around Z
  T:    { axis: { x: 0, y: 0, z: 1 }, angle: Math.PI / 4 },     // 45° around Z
  Tdg:  { axis: { x: 0, y: 0, z: 1 }, angle: -Math.PI / 4 },   // -45° around Z
  SX:   { axis: { x: 1, y: 0, z: 0 }, angle: Math.PI / 2 },     // 90° around X
  SXdg: { axis: { x: 1, y: 0, z: 0 }, angle: -Math.PI / 2 },   // -90° around X
  // Rotation gates: angle comes from the theta parameter stored in gateAngleRef
  RX:   { axis: { x: 1, y: 0, z: 0 }, angle: Math.PI / 2 },    // placeholder; overridden at runtime
  RY:   { axis: { x: 0, y: 1, z: 0 }, angle: Math.PI / 2 },
  RZ:   { axis: { x: 0, y: 0, z: 1 }, angle: Math.PI / 2 },
}

const ANIM_DURATION  = 50       // frames (~833ms at 60fps)
const MAX_TRAIL      = 150
const AXIS_LINGER_MS = 2500     // ms axis stays visible after animation ends

export default function BlochSphereRenderer({
  blochVector,
  magnitude = 1,
  gateType = '',
  className = '',
}: Props) {
  const mountRef = useRef<HTMLDivElement>(null)

  const rendererRef   = useRef<THREE.WebGLRenderer | null>(null)
  const cameraRef     = useRef<THREE.PerspectiveCamera | null>(null)
  const controlsRef   = useRef<OrbitControls | null>(null)
  const sceneRef      = useRef<THREE.Scene | null>(null)
  const stateArrowRef = useRef<THREE.ArrowHelper | null>(null)
  const rotAxisRef    = useRef<THREE.Line | null>(null)
  const trailRef      = useRef<THREE.Line | null>(null)
  const themeTargetsRef = useRef<{
    sphereFill: THREE.MeshBasicMaterial
    sphereWire: THREE.MeshBasicMaterial
    eqRing: THREE.MeshBasicMaterial
    gridRings: THREE.MeshBasicMaterial[]
    labels: {
      sprite: THREE.Sprite
      text: string
      lightColor: string
      darkColor: string
    }[]
  } | null>(null)
  const resolvedTheme = useUIStore((s) => s.resolvedTheme)
  const rafRef        = useRef<number>(0)
  const axisLingerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  // Animation state — mutated inside the RAF loop, never triggers React renders
  const animRef = useRef({
    isAnimating:  false,
    animProgress: 0,
    animAngle:    0,
    animAxis:     new THREE.Vector3(0, 1, 0),
    startVec:     new THREE.Vector3(0, 1, 0),   // Three.js coords at start
    currentVec:   new THREE.Vector3(0, 1, 0),   // Three.js coords (live)
    trailCount:   0,
  })

  // ─── Scene setup (runs once on mount) ───────────────────────────────────────
  useEffect(() => {
    const mount = mountRef.current
    if (!mount) return

    // ── Renderer ─────────────────────────────────────────────────────────────
    const renderer = new THREE.WebGLRenderer({
      antialias: true,
      alpha: true,
      powerPreference: 'high-performance',
    })
    renderer.setClearColor(0x000000, 0)
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    renderer.setSize(mount.clientWidth || 400, mount.clientHeight || 400)
    mount.appendChild(renderer.domElement)
    rendererRef.current = renderer

    // ── Camera ────────────────────────────────────────────────────────────────
    const camera = new THREE.PerspectiveCamera(
      45,
      (mount.clientWidth || 400) / (mount.clientHeight || 400),
      0.1, 100,
    )
    camera.position.set(2.9, 2.1, 3.1)
    cameraRef.current = camera

    // ── Scene ─────────────────────────────────────────────────────────────────
    const scene = new THREE.Scene()
    sceneRef.current = scene

    // ── OrbitControls ─────────────────────────────────────────────────────────
    const controls = new OrbitControls(camera, renderer.domElement)
    controls.enableDamping = true
    controls.dampingFactor = 0.06
    controls.enablePan     = false
    controls.minDistance   = 2.0
    controls.maxDistance   = 8.0
    controlsRef.current = controls

    // ── Translucent sphere + wireframe ────────────────────────────────────────
    const sphereGroup = new THREE.Group()
    scene.add(sphereGroup)
    const sphereFill = new THREE.MeshBasicMaterial({
      color: 0x0f62fe,
      transparent: true,
      opacity: 0.08,
      depthWrite: false,
    })
    const sphereWire = new THREE.MeshBasicMaterial({
      color: 0x0f62fe,
      wireframe: true,
      transparent: true,
      opacity: 0.14,
    })
    sphereGroup.add(new THREE.Mesh(new THREE.SphereGeometry(1, 48, 48), sphereFill))
    sphereGroup.add(new THREE.Mesh(new THREE.SphereGeometry(1.001, 24, 24), sphereWire))

    // Equatorial rings
    const addRing = (rotX: number, rotY: number, color: number, opacity = 0.35) => {
      const mat = new THREE.MeshBasicMaterial({ color, side: THREE.DoubleSide, transparent: true, opacity })
      const ring = new THREE.Mesh(new THREE.RingGeometry(0.998, 1.003, 64), mat)
      ring.rotation.x = rotX
      ring.rotation.y = rotY
      sphereGroup.add(ring)
      return mat
    }
    const eqRing = addRing(Math.PI / 2, 0, 0x0f62fe) // equatorial (XY)
    const xzRing = addRing(0, 0, 0x6f6f6f, 0.28)     // XZ plane
    const yzRing = addRing(0, Math.PI / 2, 0x6f6f6f, 0.28) // YZ plane

    // ── Cardinal axis arrows ──────────────────────────────────────────────────
    const addAxis = (qDir: { x: number; y: number; z: number }, color: number) => {
      const t = qToThree(qDir)
      const dir = new THREE.Vector3(t.x, t.y, t.z).normalize()
      const o   = new THREE.Vector3(0, 0, 0)
      scene.add(new THREE.ArrowHelper(dir,              o, 1.32, color, 0.09, 0.055))
      scene.add(new THREE.ArrowHelper(dir.clone().negate(), o, 1.32, color, 0.055, 0.03))
    }
    addAxis({ x: 1, y: 0, z: 0 }, 0xda1e28)   // ±X  red
    addAxis({ x: 0, y: 1, z: 0 }, 0x24a148)   // ±Y  green
    addAxis({ x: 0, y: 0, z: 1 }, 0x0f62fe)   // ±Z  blue

    // ── Axis labels ───────────────────────────────────────────────────────────
    const labelEntries: {
      sprite: THREE.Sprite
      text: string
      lightColor: string
      darkColor: string
    }[] = []
    const makeLabel = (
      text: string,
      qPos: { x: number; y: number; z: number },
      lightColor: string,
      darkColor: string,
    ) => {
      const sp = new THREE.Sprite(new THREE.SpriteMaterial({ depthTest: false }))
      const tp = qToThree(qPos)
      sp.position.set(tp.x, tp.y, tp.z)
      sp.scale.set(0.76, 0.38, 1)
      scene.add(sp)
      labelEntries.push({ sprite: sp, text, lightColor, darkColor })
    }
    makeLabel('|0\u27e9',  { x: 0,     y: 0,     z:  1.52 }, '#0043ce', '#93c5fd')
    makeLabel('|1\u27e9',  { x: 0,     y: 0,     z: -1.52 }, '#0043ce', '#93c5fd')
    makeLabel('|+\u27e9',  { x:  1.56, y: 0,     z:  0    }, '#da1e28', '#fca5a5')
    makeLabel('|-\u27e9',  { x: -1.56, y: 0,     z:  0    }, '#da1e28', '#fca5a5')
    makeLabel('|+i\u27e9', { x: 0,     y:  1.56, z:  0    }, '#198038', '#86efac')
    makeLabel('|-i\u27e9', { x: 0,     y: -1.56, z:  0    }, '#198038', '#86efac')

    themeTargetsRef.current = {
      sphereFill,
      sphereWire,
      eqRing,
      gridRings: [xzRing, yzRing],
      labels: labelEntries,
    }

    // ── State vector arrow (yellow) ───────────────────────────────────────────
    const initDir = new THREE.Vector3(0, 1, 0)   // |0⟩ → Three.js (0,1,0)
    const stateArrow = new THREE.ArrowHelper(initDir, new THREE.Vector3(), 1.0, 0xfacc15, 0.14, 0.08)
    scene.add(stateArrow)
    stateArrowRef.current = stateArrow

    // ── Rotation axis (cyan dashed, initially hidden) ─────────────────────────
    // Geometry is rebuilt on every gate application; initial points are placeholders.
    const axisGeo  = new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(0, -1.5, 0),
      new THREE.Vector3(0,  1.5, 0),
    ])
    const axisMat  = new THREE.LineDashedMaterial({
      color:     0x22d3ee,
      dashSize:  0.08,
      gapSize:   0.05,
      linewidth: 2,          // only works in WebGL2 / some GPUs; fallback is fine
    })
    const axisLine = new THREE.Line(axisGeo, axisMat)
    axisLine.computeLineDistances()
    axisLine.visible = false
    scene.add(axisLine)
    rotAxisRef.current = axisLine

    // ── Rotation trail (yellow-orange, initially hidden) ──────────────────────
    const trailPositions = new Float32Array(MAX_TRAIL * 3)
    const trailGeo  = new THREE.BufferGeometry()
    trailGeo.setAttribute('position', new THREE.BufferAttribute(trailPositions, 3))
    trailGeo.setDrawRange(0, 0)
    const trailLine = new THREE.Line(
      trailGeo,
      new THREE.LineBasicMaterial({ color: 0xfde047, transparent: true, opacity: 0.75 }),
    )
    trailLine.visible = false
    scene.add(trailLine)
    trailRef.current = trailLine

    // ── Animation / render loop ───────────────────────────────────────────────
    const animate = () => {
      rafRef.current = requestAnimationFrame(animate)
      const anim = animRef.current
      const sa   = stateArrowRef.current!

      if (anim.isAnimating) {
        anim.animProgress += 1 / ANIM_DURATION
        const done = anim.animProgress >= 1
        if (done) {
          anim.animProgress = 1
          anim.isAnimating  = false
          // Linger: keep axis visible for AXIS_LINGER_MS after animation ends
          if (axisLingerRef.current) clearTimeout(axisLingerRef.current)
          axisLingerRef.current = setTimeout(() => {
            if (rotAxisRef.current) rotAxisRef.current.visible = false
          }, AXIS_LINGER_MS)
        }

        // Cubic ease-in-out
        const t    = anim.animProgress
        const ease = t < 0.5 ? 4*t*t*t : 1 - Math.pow(-2*t + 2, 3) / 2

        // Rotate start vector around the gate axis by (gate_angle * ease)
        anim.currentVec = anim.startVec
          .clone()
          .applyAxisAngle(anim.animAxis, anim.animAngle * ease)

        // Normalise only for direction; magnitude separately scales the arrow
        const dir = anim.currentVec.clone().normalize()
        sa.setDirection(dir)
        sa.setLength(magnitude, 0.14 * magnitude, 0.08 * magnitude)

        // Append to trail (world-space positions, so orbit doesn't affect it)
        const trail = trailRef.current!
        if (anim.trailCount < MAX_TRAIL) {
          const pos = trail.geometry.attributes.position.array as Float32Array
          const cv  = dir
          pos[anim.trailCount * 3]     = cv.x
          pos[anim.trailCount * 3 + 1] = cv.y
          pos[anim.trailCount * 3 + 2] = cv.z
          anim.trailCount++
          trail.geometry.attributes.position.needsUpdate = true
          trail.geometry.setDrawRange(0, anim.trailCount)
        }
      }

      controls.update()
      renderer.render(scene, camera)
    }
    animate()

    // ── ResizeObserver ────────────────────────────────────────────────────────
    const ro = new ResizeObserver((entries) => {
      for (const e of entries) {
        const { width: w, height: h } = e.contentRect
        if (w > 0 && h > 0) {
          renderer.setSize(w, h)
          camera.aspect = w / h
          camera.updateProjectionMatrix()
        }
      }
    })
    ro.observe(mount)

    return () => {
      ro.disconnect()
      cancelAnimationFrame(rafRef.current)
      if (axisLingerRef.current) clearTimeout(axisLingerRef.current)
      themeTargetsRef.current = null
      renderer.dispose()
      if (mount.contains(renderer.domElement)) mount.removeChild(renderer.domElement)
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  // ─── Sync sphere palette & sprite labels when Light/Dark theme changes ──────
  useEffect(() => {
    const targets = themeTargetsRef.current
    if (!targets) return
    const isDark = resolvedTheme === 'dark'

    targets.sphereFill.color.setHex(isDark ? 0x4589ff : 0x0f62fe)
    targets.sphereFill.opacity = isDark ? 0.09 : 0.06
    targets.sphereWire.color.setHex(isDark ? 0x4589ff : 0x0f62fe)
    targets.sphereWire.opacity = isDark ? 0.14 : 0.12
    targets.eqRing.color.setHex(isDark ? 0x4589ff : 0x0f62fe)
    targets.gridRings.forEach((m) => m.color.setHex(isDark ? 0x6f6f6f : 0x8d8d8d))

    if (stateArrowRef.current) {
      stateArrowRef.current.setColor(isDark ? 0xfacc15 : 0xd97706)
    }
    if (rotAxisRef.current) {
      ;(rotAxisRef.current.material as THREE.LineDashedMaterial).color.setHex(
        isDark ? 0x4589ff : 0x0f62fe,
      )
    }
    if (trailRef.current) {
      ;(trailRef.current.material as THREE.LineBasicMaterial).color.setHex(
        isDark ? 0xfde047 : 0xb45309,
      )
    }

    for (const entry of targets.labels) {
      const c = document.createElement('canvas')
      c.width = 256
      c.height = 128
      const ctx = c.getContext('2d')!
      ctx.fillStyle = isDark ? entry.darkColor : entry.lightColor
      ctx.font = 'bold 34px "IBM Plex Sans", "Segoe UI", Arial'
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      ctx.fillText(entry.text, 128, 64)
      const mat = entry.sprite.material as THREE.SpriteMaterial
      mat.map?.dispose()
      mat.map = new THREE.CanvasTexture(c)
      mat.needsUpdate = true
    }
  }, [resolvedTheme])

  // ─── Trigger animation whenever the backend sends a new Bloch vector ─────────
  // gateType is intentionally NOT in dependencies — it is read via a ref
  // so that gate selection from the dropdown doesn't wipe the trail.
  const gateTypeRef = useRef(gateType)
  useEffect(() => { gateTypeRef.current = gateType })

  useEffect(() => {
    const anim       = animRef.current
    const stateArrow = stateArrowRef.current
    const rotAxis    = rotAxisRef.current
    const trail      = trailRef.current
    if (!stateArrow || !rotAxis || !trail) return

    // ── Convert new target Bloch vector to Three.js coords ───────────────────
    const tgt       = qToThree(blochVector)
    const targetVec = new THREE.Vector3(tgt.x, tgt.y, tgt.z)
      .multiplyScalar(Math.max(magnitude, 0.001))
    const targetDir = targetVec.clone().normalize()

    // ── Determine gate rotation axis and angle ────────────────────────────────
    const gt      = gateTypeRef.current
    const physics = GATE_PHYSICS[gt]

    if (physics) {
      // Convert quantum-frame axis to Three.js coords and normalise
      const ta = qToThree(physics.axis)
      const threeAxis = new THREE.Vector3(ta.x, ta.y, ta.z).normalize()

      // --- SET ROTATION AXIS LINE ---
      // The axis line extends from -1.5 to +1.5 along the gate's rotation axis
      const p1 = threeAxis.clone().multiplyScalar(-1.5)
      const p2 = threeAxis.clone().multiplyScalar( 1.5)
      rotAxis.geometry.setFromPoints([p1, p2])
      rotAxis.computeLineDistances()
      rotAxis.visible = true
      if (axisLingerRef.current) clearTimeout(axisLingerRef.current)

      // Store axis for the animation loop
      anim.animAxis.copy(threeAxis)

      // --- ANIMATION ANGLE ---
      // Use the gate's true rotation angle, not the arc between start and end.
      // This correctly shows the physical rotation (e.g. H rotates 180° around
      // the X+Z diagonal, even though the state only moves 90° of arc).
      anim.animAngle = physics.angle

    } else {
      // No known physics (e.g. reset or unknown gate): shortest geodesic arc
      const current = anim.currentVec.clone().normalize()
      const cross   = current.clone().cross(targetDir)
      if (cross.length() > 1e-5) {
        anim.animAxis.copy(cross.normalize())
        const p1 = anim.animAxis.clone().multiplyScalar(-1.5)
        const p2 = anim.animAxis.clone().multiplyScalar( 1.5)
        rotAxis.geometry.setFromPoints([p1, p2])
        rotAxis.computeLineDistances()
        rotAxis.visible = true
        if (axisLingerRef.current) clearTimeout(axisLingerRef.current)
      }
      const dot = Math.max(-1, Math.min(1, current.dot(targetDir)))
      anim.animAngle = Math.acos(dot)
    }

    // ── Edge-case: already at target ─────────────────────────────────────────
    const currentDir = anim.currentVec.clone().normalize()
    const dot        = Math.max(-1, Math.min(1, currentDir.dot(targetDir)))
    if (Math.abs(dot - 1) < 1e-6 && !physics) {
      // No visible movement — just snap arrow, keep axis visible
      stateArrow.setDirection(targetDir)
      stateArrow.setLength(magnitude, 0.14 * magnitude, 0.08 * magnitude)
      anim.currentVec.copy(targetDir)
      return
    }

    // ── Start animation ───────────────────────────────────────────────────────
    // startVec is the CURRENT position (not normalised — includes magnitude)
    anim.startVec.copy(anim.currentVec.clone().normalize())
    anim.animProgress = 0
    anim.isAnimating  = true

    // Clear trail and restart
    anim.trailCount = 0
    trail.visible   = true
    trail.geometry.setDrawRange(0, 0)

    // After animation the currentVec must land exactly on targetDir
    // We pre-set it so the final frame snaps correctly
    // (the loop will overwrite during animation; this is a safety net)
    anim.currentVec.copy(targetDir)

  }, [blochVector, magnitude]) // ← gateType intentionally omitted

  return (
    <div
      ref={mountRef}
      className={`w-full h-full ${className}`}
      style={{ cursor: 'grab' }}
    />
  )
}
