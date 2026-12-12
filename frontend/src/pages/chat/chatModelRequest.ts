import type { AgentExecutionSelection } from "../../lib/api";
import { isKimiEngineModel, SCIENCE_AGENT_MODEL_ID, type ChatMode } from "../../lib/useModelRegistry";

export type OpenAIStyleModel = {
  id: string;
  label: string;
  modelName: string;
  apiKey: string;
  baseUrl: string;
};

type ModelSelection = {
  chatMode: ChatMode;
  agentExecution: AgentExecutionSelection | null;
  selectedModel: string;
  selectedCustomModel?: OpenAIStyleModel;
  expertModelId: string;
  isLocalMode: boolean;
};

/** A harness selection takes precedence over the legacy model/engine pair. */
export function chatModelRequest({
  chatMode, agentExecution, selectedModel, selectedCustomModel, expertModelId, isLocalMode,
}: ModelSelection) {
  const agent = chatMode === "science_agent";
  const execution = agent ? agentExecution ?? undefined : undefined;
  const custom = isLocalMode && !agent ? selectedCustomModel : undefined;
  // A stale local picker value must never override online routing.
  const streamModel = isLocalMode && selectedCustomModel
    ? selectedCustomModel.modelName
    : !isLocalMode
      ? agent
        ? SCIENCE_AGENT_MODEL_ID
        : expertModelId
      : agent && isKimiEngineModel({ id: selectedModel, engine: "kimi-code" })
        ? SCIENCE_AGENT_MODEL_ID
        : selectedModel;
  return {
    execution,
    model: execution ? undefined : streamModel,
    chat_mode: chatMode,
    engine: execution ? undefined : agent ? "kimi-code" : "graph",
    custom_model_config: custom ? {
      model_name: custom.modelName,
      api_key: custom.apiKey,
      base_url: custom.baseUrl,
    } : undefined,
    custom_model_id: custom?.id ?? "",
  };
}
