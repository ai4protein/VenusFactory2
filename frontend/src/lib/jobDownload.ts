import { resultRows, tableCsv, type TableResult } from './biologicalInputs';
import { readResponseError } from './responseError';

export type JobFile = 'csv' | 'json' | 'zip';
const filenames = { csv: 'predictions.csv', json: 'results.json', zip: 'model-results.zip' };

function invalidResult() {
  return new Error(globalThis.location?.pathname.startsWith('/zh/')
    ? '未收到完整的作业结果，请重试下载。'
    : 'The job result was missing or incomplete. Please retry the download.');
}

export async function jobFileBlob(response: Response, format: JobFile, expectedRows: number): Promise<Blob> {
  if (!response.ok) throw new Error(await readResponseError(response));
  const blob = await response.blob();
  if (format === 'zip') {
    // Check the first local file header without expanding an archive in memory.
    const header = new Uint8Array(await blob.slice(0, 4).arrayBuffer());
    if (blob.size < 30 || header[0] !== 80 || header[1] !== 75 || header[2] !== 3 || header[3] !== 4) {
      throw invalidResult();
    }
    return blob;
  }

  let data: TableResult;
  try {
    data = JSON.parse(await blob.text());
  } catch {
    throw invalidResult();
  }
  if (!data || typeof data !== 'object' || Array.isArray(data) || 'error' in data || 'detail' in data) {
    throw invalidResult();
  }
  if (expectedRows || format === 'csv') {
    const rows = resultRows(data);
    // Older multi-output jobs count only the first table in their summary.
    if (!Array.isArray(rows) || rows.length < Math.max(1, expectedRows) ||
        rows.some(row => !row || typeof row !== 'object' || Array.isArray(row))) throw invalidResult();
    if (format === 'csv') return new Blob([tableCsv(rows)], { type: 'text/csv;charset=utf-8' });
  }
  return blob;
}

export async function downloadJobFile(path: string, format: JobFile, expectedRows: number) {
  const response = await fetch(path, { credentials: 'same-origin', cache: 'no-store', mode: 'same-origin' });
  const blob = await jobFileBlob(response, format, expectedRows);
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filenames[format];
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
