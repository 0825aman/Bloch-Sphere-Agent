// LeftPanel — container for GateLibrary and QubitManager
// Each section has its own collapse toggle.
// Panel itself is collapsible via TopNav "Gates" button.

import { useUIStore } from '../../store/uiStore'
import GateLibrary from '../circuit/GateLibrary'
import QubitManager from '../circuit/QubitManager'

export default function LeftPanel() {
  const isOpen = useUIStore((s) => s.isLeftPanelOpen)

  if (!isOpen) return null

  return (
    <aside className="flex flex-col w-60 shrink-0 border-r border-ql-border bg-ql-surface overflow-y-auto">
      <QubitManager />
      <div className="h-px bg-ql-border shrink-0" />
      <GateLibrary />
    </aside>
  )
}
