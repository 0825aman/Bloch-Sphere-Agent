import * as circuitApi from '../api/circuitApi'
import type { StarterCircuitTemplate } from '../data/platformResources'
import type { PlatformView } from '../store/uiStore'

export interface LaunchStarterDeps {
  loadCircuit: (circuitId: string) => Promise<void>
  setActiveCircuit: (circuitId: string | null) => void
  setActiveView: (view: PlatformView) => void
  projectId?: string
  onProjectRefresh?: () => Promise<void>
}

/**
 * Creates a backend circuit from a declarative template inside the active project
 * (when present), applies its gates through the validated mutation API, loads it
 * into store state, and switches the workspace to the Composer view.
 */
export async function launchStarterTemplate(
  template: StarterCircuitTemplate,
  deps: LaunchStarterDeps,
): Promise<string> {
  const created = deps.projectId
    ? await circuitApi.createCircuit(template.name, template.numQubits, deps.projectId)
    : await circuitApi.createCircuit(template.name, template.numQubits)
  let current = created

  for (const spec of template.gates) {
    const targetQubit = current.qubits[spec.target_index]
    const controlQubit =
      spec.control_index !== undefined ? current.qubits[spec.control_index] : undefined
    if (!targetQubit) continue
    current = await circuitApi.addGate(current.circuit_id, {
      gate_type: spec.gate_type,
      target_qubit_id: targetQubit.id,
      step: spec.step,
      control_qubit_id: controlQubit?.id,
      parameters: spec.parameters,
      circuit_version: current.version,
    })
  }

  await deps.loadCircuit(current.circuit_id)
  deps.setActiveCircuit(current.circuit_id)
  if (deps.onProjectRefresh) {
    await deps.onProjectRefresh().catch(() => {})
  }
  deps.setActiveView('composer')
  return current.circuit_id
}
