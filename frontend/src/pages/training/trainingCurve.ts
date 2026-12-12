type Series = Array<number | null>;

type TrainingCurve = {
  epochs: number[];
  train_loss: Series;
  val_loss: Series;
  val_metrics: Record<string, Series>;
};

export function emptyTrainingCurve(): TrainingCurve {
  return { epochs: [], train_loss: [], val_loss: [], val_metrics: {} };
}

export function parseEpochMetricLogLine(line: string): {
  epoch: number;
  trainLoss?: number;
  valLoss?: number;
  valMetricName?: string;
  valMetricValue?: number;
} | null {
  const cleanedLine = line.replace(/\r/g, "").replace(/\x1B\[[0-?]*[ -/]*[@-~]/g, "");
  const trainMatch = cleanedLine.match(/Epoch\s+(\d+)(?:\s*\/\s*\d+)?\s+Train\s+Loss:\s*([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)/i);
  if (trainMatch) {
    const epoch = Number(trainMatch[1]);
    const trainLoss = Number(trainMatch[2]);
    if (Number.isFinite(epoch) && Number.isFinite(trainLoss)) {
      return { epoch, trainLoss };
    }
    return null;
  }
  const valLossMatch = cleanedLine.match(/Epoch\s+(\d+)(?:\s*\/\s*\d+)?\s+Val\s+Loss:\s*([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)/i);
  if (valLossMatch) {
    const epoch = Number(valLossMatch[1]);
    const valLoss = Number(valLossMatch[2]);
    if (Number.isFinite(epoch) && Number.isFinite(valLoss)) {
      return { epoch, valLoss };
    }
    return null;
  }
  const valMetricMatch = cleanedLine.match(
    /Epoch\s+(\d+)(?:\s*\/\s*\d+)?\s+Val\s+([A-Za-z0-9_\-]+):\s*([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)/i
  );
  if (!valMetricMatch) return null;
  const epoch = Number(valMetricMatch[1]);
  const valMetricName = String(valMetricMatch[2] || "").toLowerCase();
  const valMetricValue = Number(valMetricMatch[3]);
  if (!Number.isFinite(epoch) || !valMetricName || !Number.isFinite(valMetricValue)) return null;
  return { epoch, valMetricName, valMetricValue };
}

export function isTrainingMetricsPayload(data: unknown): data is TrainingCurve {
  if (!data || typeof data !== "object") return false;
  const d = data as Record<string, unknown>;
  if (!Array.isArray(d.epochs) || !Array.isArray(d.train_loss) || !Array.isArray(d.val_loss)) return false;
  if (!d.val_metrics || typeof d.val_metrics !== "object" || Array.isArray(d.val_metrics)) return false;
  return d.epochs.every(Number.isFinite) && Object.values(d.val_metrics).every(Array.isArray);
}

// Keep every series on a single epoch axis. A delayed snapshot fills gaps
// without replacing the latest log point. A new log overrides its own point.
export function mergeTrainingCurve(previous: TrainingCurve, incoming: TrainingCurve, fromLog = false): TrainingCurve {
  const oldIndex = new Map(previous.epochs.map((epoch, i) => [epoch, i]));
  const newIndex = new Map(incoming.epochs.map((epoch, i) => [epoch, i]));
  const epochs = [...new Set([...oldIndex.keys(), ...newIndex.keys()])].sort((a, b) => a - b);

  function merge(oldValues: Series = [], newValues: Series = []) {
    return epochs.map(epoch => {
      const oldValue = oldValues[oldIndex.get(epoch) ?? -1];
      const newValue = newValues[newIndex.get(epoch) ?? -1];
      if (Number.isFinite(newValue) && (fromLog || !Number.isFinite(oldValue))) return newValue;
      return Number.isFinite(oldValue) ? oldValue : null;
    });
  }

  const names = new Set([...Object.keys(previous.val_metrics), ...Object.keys(incoming.val_metrics)]);
  return {
    epochs,
    train_loss: merge(previous.train_loss, incoming.train_loss),
    val_loss: merge(previous.val_loss, incoming.val_loss),
    val_metrics: Object.fromEntries([...names].map(name =>
      [name, merge(previous.val_metrics[name], incoming.val_metrics[name])]
    ))
  };
}

export function withLogPoint(previous: TrainingCurve, point: NonNullable<ReturnType<typeof parseEpochMetricLogLine>>) {
  return mergeTrainingCurve(previous, {
    epochs: [point.epoch],
    train_loss: [point.trainLoss ?? null],
    val_loss: [point.valLoss ?? null],
    val_metrics: point.valMetricName ? { [point.valMetricName]: [point.valMetricValue ?? null] } : {}
  }, true);
}
