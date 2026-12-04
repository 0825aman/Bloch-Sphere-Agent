import type { LLMProviderOption, PublicSettings } from '../types/agent'

const FALLBACK_CATALOG: LLMProviderOption[] = [
  {
    provider: 'groq',
    label: 'Groq Cloud',
    description: 'Fast cloud LPU inference for open-weight tool-calling models',
    default_model: 'qwen/qwen3.8-27b',
    configured: false,
    models: [
      { id: 'qwen/qwen3.8-27b', label: 'Qwen 3.8 27B (Default)' },
      { id: 'openai/gpt-oss-20b', label: 'GPT-OSS 20B (High Free Quota)' },
      { id: 'qwen/qwen3-32b', label: 'Qwen 3 32B' },
      { id: 'llama-3.3-70b-versatile', label: 'Llama 3.3 70B Versatile' },
      { id: 'llama-3.1-8b-instant', label: 'Llama 3.1 8B Instant' },
    ],
  },
  {
    provider: 'openrouter',
    label: 'OpenRouter',
    description: 'Multi-model router supporting OpenAI, Anthropic, DeepSeek, Qwen & Llama',
    default_model: 'qwen/qwen-2.5-72b-instruct',
    configured: false,
    models: [
      { id: 'qwen/qwen-2.5-72b-instruct', label: 'Qwen 2.5 72B Instruct' },
      { id: 'meta-llama/llama-3.3-70b-instruct:free', label: 'Llama 3.3 70B (Free)' },
      { id: 'deepseek/deepseek-chat-v3-0324:free', label: 'DeepSeek V3 (Free)' },
      { id: 'openai/gpt-4o-mini', label: 'OpenAI GPT-4o Mini' },
    ],
  },
  {
    provider: 'watsonx',
    label: 'IBM watsonx.ai',
    description: 'Enterprise IBM Granite & Mistral foundation models',
    default_model: 'ibm/granite-4-h-small',
    configured: false,
    models: [
      { id: 'ibm/granite-4-h-small', label: 'IBM Granite 4 H Small' },
      { id: 'ibm/granite-3-8b-instruct', label: 'IBM Granite 3 8B Instruct' },
      { id: 'mistralai/mistral-large', label: 'Mistral Large' },
      { id: 'meta-llama/llama-3-3-70b-instruct', label: 'Llama 3.3 70B Instruct' },
    ],
  },
  {
    provider: 'ollama',
    label: 'Ollama (Local Dev)',
    description: 'Local self-hosted models via Ollama HTTP runtime',
    default_model: 'qwen2.5:7b',
    configured: false,
    models: [
      { id: 'qwen2.5:7b', label: 'Qwen 2.5 7B' },
      { id: 'llama3.1:8b', label: 'Llama 3.1 8B' },
      { id: 'mistral:7b', label: 'Mistral 7B' },
    ],
  },
]

/**
 * Returns backend-provided LLM catalog options when present, or derives a matching
 * fallback from configured_providers when tests supply partial PublicSettings fixtures.
 */
export function resolveProviderOptions(settings: PublicSettings): LLMProviderOption[] {
  if (settings.available_llms && settings.available_llms.length > 0) {
    return settings.available_llms
  }
  const configuredSet = new Set(settings.configured_providers ?? [])
  configuredSet.add(settings.llm_provider)

  return FALLBACK_CATALOG.map((item) => {
    const hasActive =
      item.provider === settings.llm_provider &&
      settings.llm_model &&
      !item.models.some((m) => m.id === settings.llm_model)
    return {
      ...item,
      configured: configuredSet.has(item.provider),
      models: hasActive
        ? [{ id: settings.llm_model, label: settings.llm_model }, ...item.models]
        : item.models,
    }
  })
}
