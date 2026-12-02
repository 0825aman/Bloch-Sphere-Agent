// gateColors — accessible Light & Dark theme color palette for gate types
// Maps GateTypeName → Tailwind utility classes supporting both themes

interface GateColor {
  bg: string
  border: string
  text: string
}

type ColorMap = Record<string, GateColor>

export const GATE_COLORS: ColorMap & { default: GateColor } = {
  // Pauli gates — red family
  X:   { bg: 'bg-red-500/15', border: 'border-red-600/50 dark:border-red-400/60', text: 'text-red-700 dark:text-red-300' },
  Y:   { bg: 'bg-red-500/15', border: 'border-red-600/50 dark:border-red-400/60', text: 'text-red-700 dark:text-red-300' },
  Z:   { bg: 'bg-red-500/15', border: 'border-red-600/50 dark:border-red-400/60', text: 'text-red-700 dark:text-red-300' },

  // Hadamard — IBM Carbon accent blue
  H:   { bg: 'bg-blue-500/15', border: 'border-blue-600/55 dark:border-blue-400/60', text: 'text-blue-700 dark:text-blue-300' },

  // Phase gates — purple family
  S:   { bg: 'bg-purple-500/15', border: 'border-purple-600/50 dark:border-purple-400/60', text: 'text-purple-700 dark:text-purple-300' },
  Sdg: { bg: 'bg-purple-500/15', border: 'border-purple-600/50 dark:border-purple-400/60', text: 'text-purple-700 dark:text-purple-300' },
  T:   { bg: 'bg-violet-500/15', border: 'border-violet-600/50 dark:border-violet-400/60', text: 'text-violet-700 dark:text-violet-300' },
  Tdg: { bg: 'bg-violet-500/15', border: 'border-violet-600/50 dark:border-violet-400/60', text: 'text-violet-700 dark:text-violet-300' },

  // Sqrt-X — teal
  SX:  { bg: 'bg-teal-500/15', border: 'border-teal-600/50 dark:border-teal-400/60', text: 'text-teal-700 dark:text-teal-300' },
  SXdg:{ bg: 'bg-teal-500/15', border: 'border-teal-600/50 dark:border-teal-400/60', text: 'text-teal-700 dark:text-teal-300' },

  // Rotation gates — emerald family
  RX:  { bg: 'bg-emerald-500/15', border: 'border-emerald-600/50 dark:border-emerald-400/60', text: 'text-emerald-700 dark:text-emerald-300' },
  RY:  { bg: 'bg-emerald-500/15', border: 'border-emerald-600/50 dark:border-emerald-400/60', text: 'text-emerald-700 dark:text-emerald-300' },
  RZ:  { bg: 'bg-emerald-500/15', border: 'border-emerald-600/50 dark:border-emerald-400/60', text: 'text-emerald-700 dark:text-emerald-300' },

  // Multi-qubit gates — amber/orange
  CNOT: { bg: 'bg-amber-500/15', border: 'border-amber-600/55 dark:border-amber-400/60', text: 'text-amber-800 dark:text-amber-300' },
  CZ:   { bg: 'bg-amber-500/15', border: 'border-amber-600/55 dark:border-amber-400/60', text: 'text-amber-800 dark:text-amber-300' },
  SWAP: { bg: 'bg-orange-500/15', border: 'border-orange-600/55 dark:border-orange-400/60', text: 'text-orange-800 dark:text-orange-300' },
  CCX:  { bg: 'bg-amber-500/15', border: 'border-amber-600/55 dark:border-amber-400/60', text: 'text-amber-800 dark:text-amber-300' },

  // Measurement — neutral raised
  Measure: { bg: 'bg-ql-surface-2', border: 'border-ql-border-2', text: 'text-ql-text' },

  // Identity / Barrier — muted
  I:       { bg: 'bg-ql-surface-2', border: 'border-ql-border', text: 'text-ql-text-muted' },
  Barrier: { bg: 'bg-ql-surface-2', border: 'border-ql-border', text: 'text-ql-text-muted' },

  // Default fallback
  default: { bg: 'bg-ql-surface-2', border: 'border-ql-border', text: 'text-ql-text' },
} as const
