import type { AgentPickerStatus } from "../../components/AgentExecutionPicker";
import { useEffect, useMemo, useRef, useState } from "react";
import type { AgentExecutionSelection, ChatSnapshot } from "../../lib/api";
import { isFreeResearchModel } from "../../lib/researchUi";
import {
  getExpertModelId, isGraphEngineModel, isKimiEngineModel, pickExpertModelId,
  SCIENCE_AGENT_MODEL_ID, useModelRegistry, type ChatMode, type ModelSpec,
} from "../../lib/useModelRegistry";
import type { ChatMessages } from "./chatMessages";
import { chatModelRequest, type OpenAIStyleModel } from "./chatModelRequest";

const CUSTOM_MODELS_STORAGE_KEY = "vf2_custom_openai_style_models";

type ModelView = {
  chatMode: ChatMode;
  isLocalMode: boolean;
  lang: "zh" | "en";
  t: ChatMessages;
};

export function useChatModels({ chatMode, isLocalMode, lang, t }: ModelView) {
  const [selectedModel, setSelectedModel] = useState<string>("");
  const pendingSessionModel = useRef<string | null>(null);
  const [agentExecution, setAgentExecution] = useState<AgentExecutionSelection | null>(null);
  const registry = useModelRegistry();
  const [customModels, setCustomModels] = useState<OpenAIStyleModel[]>(() => {
    try {
      const parsed = JSON.parse(localStorage.getItem(CUSTOM_MODELS_STORAGE_KEY) || "[]");
      return Array.isArray(parsed) ? parsed.filter(item => item && item.id && item.modelName && item.baseUrl) : [];
    } catch { return []; }
  });
  const [agentPicker, setAgentPicker] = useState<AgentPickerStatus>("loading");

  useEffect(() => {
    try {
      localStorage.setItem(CUSTOM_MODELS_STORAGE_KEY, JSON.stringify(customModels));
    } catch { /* The current tab can still use its in-memory settings. */ }
  }, [customModels]);

  // Cleanup pass: if any customModel id collides with a built-in registry id,
  // drop it — those are stale entries from the older race-condition bug where
  // rememberModelFromSession ran before the registry loaded.
  useEffect(() => {
    if (!registry.data || !Array.isArray(registry.data.models)) return;
    const builtinIds = new Set(registry.data.models.map((m) => m.id));
    setCustomModels((prev) => {
      const cleaned = prev.filter((m) => !builtinIds.has(m.id));
      return cleaned.length === prev.length ? prev : cleaned;
    });
  }, [registry.data]);

  function rememberModelFromSession(modelName: string) {
    const normalized = (modelName || "").trim();
    if (!normalized) return;
    // Skip if the registry hasn't loaded yet: otherwise every built-in model id
    // would be misclassified as "custom" (race with bootstrapSession), which
    // makes the next send payload carry custom_model_id and get 403'd in online mode.
    if (!registry.data || !Array.isArray(registry.data.models)) return;
    const registryIds = new Set(registry.data.models.map((m) => m.id));
    if (registryIds.has(normalized)) return;
    setCustomModels((prev) => {
      if (prev.some((item) => item.modelName === normalized || item.label === normalized)) return prev;
      return [
        ...prev,
        {
          id: normalized,
          label: normalized,
          modelName: normalized,
          apiKey: "",
          baseUrl: "https://api.openai.com/v1",
        },
      ];
    });
  }

  // The page checks the session revision and mode before restoring an Agent row.
  function restoreSessionModel(s: ChatSnapshot, localMode = isLocalMode) {
    const hasHistory = (s.history?.length ?? 0) > 0;
    setAgentExecution(s.execution ? { harness: s.execution.harness, model_id: s.execution.model_id } : null);
    const savedModel = hasHistory ? String(s.kimi_context?.model || s.model_name || "") : "";
    const preferredModel = savedModel === SCIENCE_AGENT_MODEL_ID ? "" : savedModel;
    // Session and registry requests finish independently. Defer resolution
    // rather than freezing the old fallback before metadata is available.
    if (!registry.data) {
      pendingSessionModel.current = preferredModel;
      setSelectedModel("");
      return;
    }
    const normalizedModel = registry.data.models.find(m => m.id === preferredModel || `${m.provider}/${m.id}` === preferredModel)?.id || preferredModel;
    const modelId = normalizedModel || getExpertModelId(registry.data);
    if (!localMode) {
      setSelectedModel(SCIENCE_AGENT_MODEL_ID);
    } else {
      const graphId = isKimiEngineModel({ id: modelId, engine: s.engine })
        ? pickExpertModelId(registry.data?.models || [], null, {
            expertModel: getExpertModelId(registry.data),
          })
        : modelId;
      setSelectedModel(graphId);
      rememberModelFromSession(s.model_name);
    }
  }

  const registryModels: ModelSpec[] = registry.data?.models || [];
  const keyStatus: Record<string, boolean> = registry.data?.key_status || {};
  const expertRegistryModels = useMemo(
    () => registryModels.filter((m) => isGraphEngineModel(m)),
    [registryModels]
  );
  const modelOptions = useMemo(() => expertRegistryModels.map((m) => {
    const hasKey = keyStatus[m.provider] === true;
    const requiresAdapter = m.requires_adapter === true;
    const needsAdapter = requiresAdapter && !registry.data?.active_gateway;
    const disabled = !hasKey || !isFreeResearchModel(m) || needsAdapter || m.disabled === true;
    const title = m.disabled
      ? (m.disabled_reason || t.titleGatewayRequired)
      : needsAdapter
      ? t.titleGatewayRequired
      : !hasKey
      ? t.titleMissingKey(m.provider)
      : t.titleModelInfo(m.label, m.provider);
    return {
      value: m.id,
      label: hasKey ? m.label : `${m.label}${t.noKeySuffix}`,
      disabled,
      title,
    };
  }), [expertRegistryModels, keyStatus, registry.data, t]);

  const selectedModelSpec = registryModels.find((m) => m.id === selectedModel);
  const selectedProvider = selectedModelSpec?.provider || "";
  const selectedProviderHasKey = selectedProvider ? keyStatus[selectedProvider] === true : true;
  // Keep the local fallback picker available before a harness selection exists.
  const showLocalModelControls = isLocalMode && chatMode === "science_agent" && !agentExecution;

  // Keep selected model aligned with chat mode once registry is available.
  useEffect(() => {
    if (registry.loading || !registry.data) return;
    if (isLocalMode && pendingSessionModel.current !== null) {
      const saved = pendingSessionModel.current;
      pendingSessionModel.current = null;
      const preferred = registryModels.find(m => m.id === saved || `${m.provider}/${m.id}` === saved)?.id;
      setSelectedModel(pickExpertModelId(registryModels, preferred, {expertModel: getExpertModelId(registry.data)}));
      return;
    }
    // Online locks: Agent → kimi sentinel, Expert → model-config.yaml pin.
    if (!isLocalMode) {
      const locked =
        chatMode === "science_agent" ? SCIENCE_AGENT_MODEL_ID : getExpertModelId(registry.data);
      if (selectedModel !== locked) setSelectedModel(locked);
      return;
    }
    // Local Agent/Expert: keep a concrete graph (or Expert custom) model.
    const isCustomId =
      chatMode === "science_expert" && customModels.some((m) => m.id === selectedModel);
    const isExpertRegistryId = expertRegistryModels.some((m) => m.id === selectedModel);
    if (!isExpertRegistryId && !isCustomId) {
      setSelectedModel(
        pickExpertModelId(registryModels, selectedModel, {
          expertModel: getExpertModelId(registry.data),
        })
      );
    }
  }, [
    registry.loading,
    registry.data,
    chatMode,
    selectedModel,
    registryModels,
    expertRegistryModels,
    customModels,
    isLocalMode,
  ]);

  useEffect(() => {
    if (isLocalMode) return;
    if (customModels.some((m) => m.id === selectedModel)) {
      setSelectedModel(
        chatMode === "science_agent"
          ? SCIENCE_AGENT_MODEL_ID
          : getExpertModelId(registry.data)
      );
    }
  }, [isLocalMode, selectedModel, customModels, chatMode]);

  const nativeUnavailable = registryModels.find(m => isKimiEngineModel(m))?.disabled;
  const agentBlockedReason = agentPicker === "unbound"
    ? (lang === "zh" ? "此对话未保存模型配置。请新建对话。" : "No saved model settings. Start a new chat.")
    : agentPicker === "paused"
    ? (lang === "zh" ? "模型服务限流，稍后自动检查可用性。" : "Rate limited. Availability will refresh shortly.")
    : agentPicker === "retired"
    ? (lang === "zh" ? "原模型或执行器暂不可用。" : "The original model or harness is unavailable.")
    : agentPicker === "error"
    ? (lang === "zh" ? "无法加载模型列表，请重试。" : "Could not load models. Try again.")
    : agentPicker === "loading"
    ? (lang === "zh" ? "正在加载模型列表…" : "Loading models…")
    : agentPicker !== "ready"
    ? (lang === "zh" ? "请选择可用的执行器和模型。" : "Choose an available executor and model.")
    : !isLocalMode ? ""
    : !agentExecution && nativeUnavailable
    ? (lang === "zh" ? "Kimi 暂不可用，请选择其他执行器。" : "Kimi is unavailable. Choose another executor.")
    : !agentExecution && (!selectedModelSpec || !isFreeResearchModel(selectedModelSpec))
    ? (lang === "zh" ? "请选择免费模型。" : "Select a free model.")
    : !agentExecution && !selectedProviderHasKey
    ? (lang === "zh" ? "请配置 API Key。" : "Add an API key for this model.") : "";

  function getModelRequest() {
    return chatModelRequest({
      chatMode, agentExecution, selectedModel, isLocalMode,
      selectedCustomModel: customModels.find(item => item.id === selectedModel),
      expertModelId: getExpertModelId(registry.data),
    });
  }

  return {
    agentExecution, setAgentExecution, setAgentPicker, agentBlockedReason,
    getModelRequest, restoreSessionModel, showLocalModelControls,
    localPicker: { modelOptions, selectedModel, selectedProvider, selectedProviderHasKey, setSelectedModel },
  };
}
