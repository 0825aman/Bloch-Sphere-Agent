export interface ProjectItem {
  project_id: string
  name: string
  description?: string | null
  circuit_count: number
  simulation_count: number
  chat_message_count: number
  created_at: string
  updated_at: string
}

export interface CircuitSummaryItem {
  circuit_id: string
  project_id: string
  name: string
  version: number
  num_qubits: number
  gate_count: number
  simulation_count: number
  chat_message_count: number
  history_count: number
  updated_at: string
}

export interface ProjectConversationItem {
  id: string
  circuit_id: string
  circuit_name: string
  role: 'user' | 'assistant'
  content: string | null
  created_at: string
}

export interface ProjectDetail {
  project: ProjectItem
  circuits: CircuitSummaryItem[]
  conversations: ProjectConversationItem[]
}
