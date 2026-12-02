// LeftPanelContents — inner contents rendered inside ResizablePanels' left slot
// Styling (background, border) is provided by ResizablePanels' container div

import GateLibrary from '../circuit/GateLibrary'
import QubitManager from '../circuit/QubitManager'

export default function LeftPanelContents() {
  return (
    <div className="flex flex-col h-full border-r border-ql-border bg-ql-surface overflow-y-auto">
      <QubitManager />
      <div className="h-px bg-ql-border shrink-0" />
      <GateLibrary />
    </div>
  )
}
