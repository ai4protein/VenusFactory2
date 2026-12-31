/**
 * Evaluate one local domain per reviewed human record in the bundled panel.
 * Scores are log odds against HMMER's length-matched null model, in bits.
 * These are best-path scores, not search E-values or Pfam gathering thresholds.
 *
 * State order and units follow the public HMMER Plan7 interface. The recurrence
 * uses three columns of running state, updated in place. See the model card.
 */
import { panelFor, profiles, registry as original } from "./collection";

const NEXT = 8;
const WIDTH = NEXT + 20;
const f32 = Math.fround;
const invalid = -Infinity;

function check(condition: unknown): asserts condition {
  if (!condition) throw Error("Inconsistent structural profile library");
}

export async function openPanel(buffer: ArrayBuffer, id?: string) {
  const registry = id === undefined ? original : panelFor(id).registry;
  // Reject truncation, a stale release and injected input before interpreting offsets.
  check(registry.schema === 1 && registry.engine === "plan7-unilocal-viterbi");
  check(buffer.byteLength === registry.bytes && crypto.subtle);
  const bytes = new Uint8Array(await crypto.subtle.digest("SHA-256", buffer));
  const digest = Array.from(bytes, n => n.toString(16).padStart(2, "0")).join("");
  check(digest === registry.sha256);
  const view = new DataView(buffer);
  let end = 0;
  const matrices = new Map<string, Float32Array>();
  for (const model of registry.profiles) {
    check(model.offset === end && model.width >= 20 && model.width <= 360);
    const data = new Float32Array(WIDTH * model.width);
    for (let i = 0; i < data.length; i++, end += 4) data[i] = view.getFloat32(end, true);
    matrices.set(model.id, data);
  }
  const records = registry.examples.map(x => {
    check(x.offset === end && x.length > 0 && x.length <= 4200);
    const record = {
      flank: view.getFloat32(end, true),
      move: view.getFloat32(end + 4, true),
      background: view.getFloat32(end + 8, true),
      symbols: new Uint8Array(buffer, end + 12, x.length).slice(),
    };
    check(record.symbols.every(a => a < 20));
    end = Math.ceil((end + 12 + x.length) / 4) * 4;
    return record;
  });
  check(end === registry.bytes && matrices.size === registry.profiles.length);

  return (profileId: string): number[] => {
    const model = profiles.get(profileId);
    const costs = matrices.get(profileId);
    check(model && costs);
    const n = model.width;
    const m = new Float32Array(n + 1);
    const ins = new Float32Array(n + 1);
    const del = new Float32Array(n + 1);
    return records.map(({ flank, move, background, symbols }) => {
      m.fill(invalid);
      ins.fill(invalid);
      del.fill(invalid);
      let leading = 0;
      let trailing = invalid;
      for (let r = 0; r < symbols.length; r++) {
        const row = (NEXT + symbols[r]) * n;
        const entry = f32(leading + move);
        let prevM = invalid, prevI = invalid, prevD = invalid, best = invalid;
        // Each transition block is indexed by the state to the left.
        for (let col = 1, t = 0; col <= n; col++, t += NEXT) {
          const from = Math.max(prevM + costs[t], prevI + costs[t + 1],
            prevD + costs[t + 2], entry + costs[t + 3]);
          const match = f32(f32(from) + costs[row + col - 1]);
          const gap = Math.max(m[col - 1] + costs[t + 4], del[col - 1] + costs[t + 5]);
          // Inserts emit from the background. The final column has no insert.
          const skip = col === n ? invalid :
            Math.max(m[col] + costs[t + NEXT + 6], ins[col] + costs[t + NEXT + 7]);
          prevM = m[col];
          prevI = ins[col];
          prevD = del[col];
          m[col] = match;
          del[col] = gap;
          ins[col] = skip;
          best = Math.max(match, best);
        }
        leading = f32(leading + flank);
        trailing = f32(Math.max(best, trailing + flank));
      }
      const bits = (f32(trailing + move) - background) / Math.LN2;
      check(Number.isFinite(bits));
      return bits;
    });
  };
}
