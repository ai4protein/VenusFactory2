import { useEffect, useState } from "react";
import type { DatasetPreviewResult } from "../../lib/customModelApi";
import { useTrainingCopy } from "./trainingMessages";

export function DatasetPreview({ datasetPreview }: { datasetPreview: DatasetPreviewResult | null }) {
  const { lang, t } = useTrainingCopy();
  const [datasetRowsExpanded, setDatasetRowsExpanded] = useState(false);
  useEffect(() => {
    setDatasetRowsExpanded(Boolean(datasetPreview));
  }, [datasetPreview]);

  return (
    <section className="custom-section-card custom-section-wide custom-dataset-preview-card">
      <div className="custom-dataset-preview-header">
        <h3 className="custom-panel-title custom-dataset-preview-title">{t.datasetPreview}</h3>
        {datasetPreview && (
          <div className="custom-dataset-preview-controls">
            <span className="custom-dataset-preview-stats-compact" aria-label={`Train ${datasetPreview.stats.train}, Validation ${datasetPreview.stats.validation}, Test ${datasetPreview.stats.test}`}>
              {lang === "zh" ? "训练" : "Train"} {datasetPreview.stats.train} · {lang === "zh" ? "验证" : "Validation"} {datasetPreview.stats.validation} · {lang === "zh" ? "测试" : "Test"} {datasetPreview.stats.test}
            </span>
            {datasetPreview.preview.columns.length > 0 && datasetPreview.preview.rows.length > 0 && (
              <button
                type="button"
                className="custom-preview-toggle-btn"
                onClick={() => setDatasetRowsExpanded((prev) => !prev)}
                aria-expanded={datasetRowsExpanded}
              >
                {datasetRowsExpanded ? "▾" : "▸"} {t.sampleRows} ({datasetPreview.preview.rows.length})
              </button>
            )}
          </div>
        )}
      </div>
      {datasetPreview ? (
        <>
          {datasetPreview.preview.columns.length > 0 && datasetPreview.preview.rows.length > 0 ? (
            <div className={`custom-preview-body ${datasetRowsExpanded ? "expanded" : "collapsed"}`}>
              {datasetRowsExpanded ? (
                <div className="custom-table-wrap">
                  <table className="custom-preview-table">
                    <thead>
                      <tr>
                        {datasetPreview.preview.columns.map((col) => (
                          <th key={col}>{col}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {datasetPreview.preview.rows.map((row, idx) => (
                        <tr key={idx}>
                          {datasetPreview.preview.columns.map((col) => (
                            <td key={`${idx}-${col}`}>{String(row[col] ?? "-")}</td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : null}
            </div>
          ) : (
            <p>{t.noSampleRows}</p>
          )}
        </>
      ) : (
        <p>{t.noPreviewYet}</p>
      )}
    </section>
  );
}
