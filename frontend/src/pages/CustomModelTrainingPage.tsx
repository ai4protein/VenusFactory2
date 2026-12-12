import { ModelLabHeader, ModelLabActions } from "../components/ModelLabPanels";
import { useDocumentMeta } from "../lib/useDocumentMeta";
import { DatasetPreview } from "./training/DatasetPreview";
import { TrainingSetup } from "./training/TrainingSetup";
import { TrainingSettings } from "./training/TrainingSettings";
import { TrainingMonitor } from "./training/TrainingMonitor";
import { useTrainingCopy } from "./training/trainingMessages";
import { useTrainingForm } from "./training/useTrainingForm";
import { useTrainingJob } from "./training/useTrainingJob";
import "../training-workspace.css";

type CustomModelTrainingPageProps = {
  readonly?: boolean;
  workspaceEnabled?: boolean;
};

export function CustomModelTrainingPage({ readonly = false, workspaceEnabled = false }: CustomModelTrainingPageProps) {
  const { lang, t } = useTrainingCopy();
  useDocumentMeta({ title: t.docTitle, description: t.docDescription });
  const form = useTrainingForm(readonly);
  const job = useTrainingJob(form);
  const disabled = readonly || job.running || form.uploadingFiles > 0;

  return (
    <div className={`custom-model-page model-lab-page training-page ${readonly ? "readonly-mode" : ""}`}>
      <ModelLabHeader
        lang={lang} title={t.headerTitle} subtitle={t.headerSubtitle}
        running={job.running} cancelling={job.cancelling} statusText={job.statusText}
        readonlyMessage={readonly ? t.readonlyBanner : undefined}
      />

      <section className="custom-model-grid">
        <aside className="chat-panel left custom-model-controls">
          <fieldset className="readonly-fieldset" disabled={disabled}>
            <TrainingSetup setup={form.setup} workspaceEnabled={workspaceEnabled} disabled={disabled} />
          </fieldset>
        </aside>

        <section className="custom-bottom-split">
          <aside className="chat-panel left custom-bottom-left custom-model-controls">
            <fieldset className="readonly-fieldset" disabled={disabled}>
              <DatasetPreview datasetPreview={form.datasetPreview} />
              <TrainingSettings settings={form.settings}>
                <ModelLabActions
                  lang={lang} disabled={job.running || !form.setup.meta || !form.formReady}
                  startLabel={t.startTraining} onPreview={job.onPreviewCommand} onStart={job.onStart}
                />
              </TrainingSettings>
            </fieldset>
          </aside>
          <TrainingMonitor
            job={job} metrics={form.trainingArgs.metrics} numEpochs={form.trainingArgs.num_epochs}
            readonly={readonly} error={form.error} commandPreview={form.commandPreview}
          />
        </section>
      </section>
    </div>
  );
}
