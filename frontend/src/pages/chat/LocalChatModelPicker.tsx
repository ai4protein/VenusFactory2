import type { ChatMessages } from "./chatMessages";
import type { useChatModels } from "./useChatModels";

type Props = ReturnType<typeof useChatModels>["localPicker"] & {
  t: ChatMessages;
  onSwitch: () => void;
};

/** Fallback shown only for a local Agent without an active harness selection. */
export function LocalChatModelPicker({
  modelOptions, selectedModel, selectedProvider, selectedProviderHasKey, setSelectedModel, onSwitch, t,
}: Props) {
  function handleModelChange(next: string) {
    if (selectedModel !== next) onSwitch();
    setSelectedModel(next);
  }

  return (
    <label className="composer-select-shell">
      <span className="composer-select-meta">
        <span className="composer-select-label">{t.modelLabel}</span>
        <span className="composer-select-hint">{t.modelViaKimi}</span>
      </span>
      <span className="composer-select-field">
        <select
          className="composer-model-select"
          value={selectedModel}
          onChange={(e) => handleModelChange(e.target.value)}
          aria-label={t.modelAria}
          title={
            selectedProvider
              ? selectedProviderHasKey
                ? t.titleProviderWithKey(selectedProvider)
                : t.titleProviderNoKey(selectedProvider)
              : undefined
          }
        >
          {modelOptions.map((m) => (
            <option key={m.value} value={m.value} disabled={m.disabled} title={m.title}>
              {m.label}
              {m.disabled ? t.gatewayRequiredSuffix : ""}
            </option>
          ))}
        </select>
        <span className="composer-select-chevron" aria-hidden="true">
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
            <polyline points="6 9 12 15 18 9" />
          </svg>
        </span>
      </span>
    </label>
  );
}
