/** Local, read-only shortcuts. The only outputs are existing view IDs. */
export type ReviewMode = "agent" | "scientist" | "researcher";
export type ReviewView = "overview" | "activity" | "files";
export type ReviewPhase = "active" | "waiting" | "interrupted" | "complete";
export type ReviewContext = { phase: ReviewPhase; repeat: boolean; views: ReviewView[] };
export type ReviewVote = ReviewContext & { id: string; choice: ReviewView };
export type ReviewEvent = ReviewVote | { restore: number };
export const PROTOCOL = "review-navigation.v1";
export const MAX_EVENTS = 1200;
export const BATCH = 12;
const phases: ReviewPhase[] = ["active", "waiting", "interrupted", "complete"];
const sections: ReviewView[] = ["overview", "activity", "files"];
const modes: ReviewMode[] = ["agent", "scientist", "researcher"];
type Partition = "uniform" | "phase" | "repeat" | "availability" | "joint";
type Memory = "batch" | "lineage";
type Table = ReviewView[];
type Score = { before: number; after: number; gained: number; lost: number };
type Revision = { version: number; parent: number; table: Table; support: ReviewVote[] };
type Strategy = { partition: Partition; memory: Memory };
type Trial = Strategy & { changed: number; development: Score; validation: Score };
type Frozen = { trials: Trial[]; selected: number | null; table: Table };
type Decision = {
  parent: number; version: number; accepted: boolean; trials: Trial[]; selected: number | null;
  future: Score; baseline: number; reason: "accepted" | "no_candidate" | "lost" | "tie";
};
export type ReviewState = {
  mode: ReviewMode; version: number; table: Table; history: Decision[];
  pending: number; frozen: boolean; votes: number; versions: number[];
  rollbacks: { after: number; from: number; to: number; discarded: number }[];
};

function requireValid(condition: unknown): asserts condition {
  if (!condition) throw new Error("Invalid review navigation record");
}

function validContext(mode: ReviewMode, row: ReviewContext) {
  requireValid(phases.includes(row.phase) && typeof row.repeat === "boolean" &&
    Array.isArray(row.views) && (row.views.length === 2 || (mode === "scientist" && row.views.length === 3)) &&
    row.views.every((v, i) => v === sections[i]));
}

// Every mode has an independent table. Do not use free text, account data,
// output contents, scores, task parameters or timestamps as features.
function index(row: ReviewContext): number {
  return phases.indexOf(row.phase) * 4 + Number(row.repeat) * 2 + Number(row.views.length === 3);
}
function contexts(mode: ReviewMode): ReviewContext[] {
  return phases.flatMap(phase => [false, true].flatMap(repeat =>
    (mode === "scientist" ? [2, 3] : [2]).map(size => ({ phase, repeat, views: sections.slice(0, size) }))));
}
function lookup(table: Table, row: ReviewContext): ReviewView {
  const view = table[index(row)];
  return row.views.includes(view) ? view : "overview";
}
export function recommend(state: ReviewState, row: ReviewContext): ReviewView {
  validContext(state.mode, row);
  return lookup(state.table, row);
}
function compare(parent: Table, proposal: Table, rows: ReviewVote[]): Score {
  let before = 0, after = 0, gained = 0, lost = 0;
  for (const row of rows) {
    const oldHit = lookup(parent, row) === row.choice;
    const newHit = lookup(proposal, row) === row.choice;
    before += Number(oldHit);
    after += Number(newHit);
    gained += Number(!oldHit && newHit);
    lost += Number(oldHit && !newHit);
  }
  return { before, after, gained, lost };
}
function matches(kind: Partition, a: ReviewContext, b: ReviewContext) {
  switch (kind) {
    case "uniform": return true;
    case "phase": return a.phase === b.phase;
    case "repeat": return a.repeat === b.repeat;
    case "availability": return a.views.length === b.views.length;
    case "joint": return index(a) === index(b);
  }
}

function propose(mode: ReviewMode, parent: Revision, support: ReviewVote[], strategy: Strategy): Table {
  const table = parent.table.slice();
  const examples = strategy.memory === "batch" ? support : [...parent.support, ...support];
  for (const cell of contexts(mode)) {
    // Preserve inherited contexts absent from the new development sample.
    if (parent.support.some(v => index(v) === index(cell)) && !support.some(v => index(v) === index(cell))) continue;
    const group = examples.filter(v => matches(strategy.partition, cell, v) && cell.views.includes(v.choice));
    const votes = cell.views.map(view => group.filter(v => v.choice === view).length);
    const best = Math.max(...votes);
    if (best >= 2 && votes.indexOf(best) === votes.lastIndexOf(best)) {
      table[index(cell)] = cell.views[votes.indexOf(best)];
    }
  }
  return table;
}

// No future labels enter selection. Compare the update rule itself as well
// as its resulting table. Prefer fewer edits on otherwise identical scores.
function freeze(mode: ReviewMode, parent: Revision, support: ReviewVote[], validation: ReviewVote[]): Frozen {
  const trials: Trial[] = [];
  let selected: number | null = null;
  let table = parent.table;
  const partitions: Partition[] = ["uniform", "phase", "repeat", "joint"];
  if (mode === "scientist") partitions.push("availability");
  const memories: Memory[] = parent.support.length ? ["batch", "lineage"] : ["batch"];
  for (const partition of partitions) for (const memory of memories) {
    const proposal = propose(mode, parent, support, { partition, memory });
    const development = compare(parent.table, proposal, support);
    const checked = compare(parent.table, proposal, validation);
    const changed = proposal.filter((value, i) => parent.table[i] !== value).length;
    trials.push({ partition, memory, changed, development, validation: checked });
    if (development.after <= development.before || checked.lost || !checked.gained) continue;
    const current: Trial | undefined = selected === null ? undefined : trials[selected];
    if (!current || checked.gained > current.validation.gained ||
        (checked.gained === current.validation.gained && (development.after > current.development.after ||
          (development.after === current.development.after && changed < current.changed)))) {
      selected = trials.length - 1;
      table = proposal;
    }
  }
  return { trials, selected, table };
}

export function replay(mode: ReviewMode, events: readonly ReviewEvent[]): ReviewState {
  requireValid(modes.includes(mode) && Array.isArray(events) && events.length <= MAX_EVENTS);
  const seen = new Set<string>();
  const history: Decision[] = [];
  const rollbacks: ReviewState["rollbacks"] = [];
  const initial: Revision = { version: 0, parent: 0, table: Array(16).fill("overview"), support: [] };
  const versions: Revision[] = [initial];
  let active = initial;
  let pending: ReviewVote[] = [];
  let frozen: Frozen | undefined;
  for (const event of events) {
    requireValid(event && typeof event === "object" && !Array.isArray(event));
    if ("restore" in event) {
      requireValid(Object.keys(event).length === 1 && Number.isInteger(event.restore) &&
        event.restore !== active.version && versions[event.restore]);
      rollbacks.push({ after: history.length, from: active.version, to: event.restore, discarded: pending.length });
      active = versions[event.restore];
      // Never recycle an interrupted panel or reapply a stale candidate.
      pending = [];
      frozen = undefined;
      continue;
    }
    requireValid(Object.keys(event).sort().join() === "choice,id,phase,repeat,views" &&
      typeof event.id === "string" && /^[a-f0-9]{64}$/.test(event.id) && !seen.has(event.id));
    validContext(mode, event);
    requireValid(event.views.includes(event.choice));
    seen.add(event.id);
    pending.push(event);
    if (pending.length === 9) frozen = freeze(mode, active, pending.slice(0, 6), pending.slice(6));
    if (pending.length !== BATCH) continue;
    requireValid(frozen);
    const { trials, selected, table } = frozen;
    const blind = pending.slice(9);
    const future = compare(active.table, table, blind);
    const baseline = blind.filter(v => v.choice === "overview").length;
    const reason = selected === null ? "no_candidate" : future.lost ? "lost" : !future.gained ? "tie" : "accepted";
    const parent = active.version;
    if (reason === "accepted") {
      active = { version: versions.length, parent, table, support: [...active.support, ...pending.slice(0, 6)] };
      versions.push(active);
    }
    history.push({ parent, version: active.version, accepted: reason === "accepted", reason, trials, selected, future, baseline });
    pending = [];
    frozen = undefined;
  }
  return { mode, version: active.version, table: active.table.slice(), history, votes: seen.size,
    pending: pending.length, frozen: !!frozen, rollbacks, versions: versions.map(v => v.version) };
}
