import test from 'node:test';
import assert from 'node:assert/strict';
import {
  DEFAULT_OPTIONS, checkpointModel, datasetInputs, patchOptions, structureRequirements, taskDefaults
} from '../src/pages/training/trainingOptions.ts';
import {
  emptyTrainingCurve, isTrainingMetricsPayload, mergeTrainingCurve, parseEpochMetricLogLine, withLogPoint
} from '../src/pages/training/trainingCurve.ts';

test('switching the data source excludes inactive uploads and dataset identifiers from custom inputs', () => {
  const source = {
    datasetSelection: 'Custom', customDataSourceMode: 'upload', datasetConfig: 'preset',
    datasetCustom: 'dataset/name', trainFile: 'train.csv', validFile: 'valid.csv', testFile: 'test.csv'
  };
  assert.deepEqual(datasetInputs(source), {
    dataset_selection: 'Custom', dataset_config: 'preset', dataset_custom: '',
    train_file: 'train.csv', valid_file: 'valid.csv', test_file: 'test.csv'
  });
  const custom = datasetInputs({ ...source, customDataSourceMode: 'hf_local' });
  assert.deepEqual([custom.dataset_custom, custom.train_file, custom.valid_file, custom.test_file],
    ['dataset/name', '', '', '']);
  const preset = datasetInputs({ ...source, datasetSelection: 'Pre-defined' });
  assert.deepEqual([preset.dataset_custom, preset.train_file, preset.valid_file, preset.test_file], ['', '', '', '']);
});

test('checkpoint selection resolves the active training allowlist instead of the full model catalog', () => {
  const online = { 'ESM2-8M': 'models/8M' };
  const local = { ...online, 'ESM2-650M': 'models/650M' };
  assert.equal(checkpointModel(local, 'models/650M'), 'ESM2-650M');
  assert.equal(checkpointModel(online, 'models/650M'), '');
  assert.equal(checkpointModel(online, 'models/8M'), 'ESM2-8M');
});

test('task defaults reset scoring and class count without losing optimizer options', () => {
  const custom = patchOptions(DEFAULT_OPTIONS, { num_epochs: 3, lora_r: 4 });
  const next = patchOptions(custom, taskDefaults('residue_regression'));
  assert.equal(next.num_epochs, 3);
  assert.equal(next.lora_r, 4);
  assert.equal(next.num_labels, 1);
  assert.deepEqual(next.metrics, ['mse', 'spearman_corr']);
  assert.equal(next.monitored_strategy, 'min');
  assert.deepEqual(patchOptions(next, taskDefaults('single_label_classification')), custom);
});

test('structure inputs and sequence columns are required only in the matching training modes', () => {
  const adapter = patchOptions(DEFAULT_OPTIONS, { training_method: 'ses-adapter' });
  const withColumn = patchOptions(adapter, { structure_seq: ['ss8_seq'] });
  assert.equal(structureRequirements('ProSST-2048', DEFAULT_OPTIONS, new Set(), true).issue, 'errStructurePdb');
  assert.equal(structureRequirements('ESM', adapter, new Set(), true).issue, 'errSesNeedsCols');
  assert.equal(structureRequirements('ESM', withColumn, new Set(), true).issue, 'errSesDatasetCols');
  assert.equal(structureRequirements('ESM', withColumn, new Set(['ss8_seq']), true).issue, null);
  assert.equal(structureRequirements('ESM', withColumn, new Set(), false).issue, null);
  const residue = patchOptions(withColumn, taskDefaults('residue_regression'));
  assert.equal(structureRequirements('ESM', residue, new Set(), true).issue, 'errSesResidue');
});

test('out-of-order logs and delayed snapshots stay aligned across losses and every metric', () => {
  const first = withLogPoint(emptyTrainingCurve(), parseEpochMetricLogLine('Epoch 2/5 Val F1: 0.7'));
  const later = withLogPoint(first, parseEpochMetricLogLine('\x1b[31mEpoch 1 Train Loss: 5.0e-2\x1b[0m'));
  const snapshot = {
    epochs: [0, 1, 2], train_loss: [0.4, 0.3, 0.2], val_loss: [null, 0.3, 0.2],
    val_metrics: { f1: [0.4, null, 0.5], mcc: [null, -0.3, 0] }
  };
  const merged = mergeTrainingCurve(later, snapshot);
  assert.deepEqual(merged, {
    epochs: [0, 1, 2], train_loss: [0.4, 0.05, 0.2], val_loss: [null, 0.3, 0.2],
    val_metrics: { f1: [0.4, null, 0.7], mcc: [null, -0.3, 0] }
  });
  assert.deepEqual(mergeTrainingCurve(merged, snapshot), merged);
  assert.deepEqual(first.val_metrics.f1, [0.7]);
  const corrected = withLogPoint(merged, parseEpochMetricLogLine('Epoch 2 Val Loss: 0.08'));
  assert.deepEqual(corrected.val_loss, [null, 0.3, 0.08]);
  assert.deepEqual(merged.val_loss, [null, 0.3, 0.2]);
});

test('non-metric log lines and malformed snapshots cannot create bogus epochs', () => {
  assert.equal(parseEpochMetricLogLine('Epoch 3/5 Val MCC: NaN'), null);
  assert.equal(parseEpochMetricLogLine('Training started'), null);
  assert.equal(isTrainingMetricsPayload(emptyTrainingCurve()), true);
  assert.equal(isTrainingMetricsPayload({ ...emptyTrainingCurve(), epochs: ['bad'] }), false);
  assert.equal(isTrainingMetricsPayload({ ...emptyTrainingCurve(), val_metrics: { f1: 1 } }), false);
});
