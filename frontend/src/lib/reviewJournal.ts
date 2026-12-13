import { MAX_EVENTS, PROTOCOL, replay } from "./reviewLearning";
import type { ReviewContext, ReviewEvent, ReviewMode, ReviewView } from "./reviewLearning";

type Journal = { protocol: string; mode: ReviewMode; enabled: boolean; salt: string; events: ReviewEvent[] };
export type Action =
  | { type: "enabled"; value: boolean }
  | { type: "vote"; recordKey: string; context: ReviewContext; choice: ReviewView }
  | { type: "restore"; version: number }
  | { type: "clear" };
export type SaveResult = "saved" | "duplicate" | "stale" | "full";
const name = (mode: ReviewMode) => "venus.review-preferences." + mode;
const transient = new Map<string, string>();
const temporaryIds = new Map<string, string>();
const change = "venus-review-changed";
const hex = (bytes: Uint8Array) => Array.from(bytes, x => x.toString(16).padStart(2, "0")).join("");
const random = () => hex(crypto.getRandomValues(new Uint8Array(32)));

export function persistent() {
  return typeof navigator !== "undefined" && !!navigator.locks && !!globalThis.crypto?.subtle;
}
export function subscribe(wake: () => void) {
  window.addEventListener("storage", wake);
  window.addEventListener(change, wake);
  return () => {
    window.removeEventListener("storage", wake);
    window.removeEventListener(change, wake);
  };
}

export function snapshot(mode: ReviewMode): string | null {
  try {
    return persistent() ? localStorage.getItem(name(mode)) : transient.get(name(mode)) ?? null;
  } catch {
    return "unavailable";
  }
}

// Reject overlong, foreign and noncanonical journals, including duplicated JSON keys.
export function inspect(mode: ReviewMode, value: string | null) {
  if (value === null) return { data: null, state: replay(mode, []) };
  if (value.length > 400000) throw new Error("Review history is too large");
  const data: Journal = JSON.parse(value);
  if (data?.protocol !== PROTOCOL || data.mode !== mode || typeof data.enabled !== "boolean" ||
      typeof data.salt !== "string" || !/^[a-f0-9]{64}$/.test(data.salt) ||
      Object.keys(data).sort().join() !== "enabled,events,mode,protocol,salt" || JSON.stringify(data) !== value) {
    throw new Error("Incompatible review history");
  }
  return { data, state: replay(mode, data.events) };
}

async function identity(mode: ReviewMode, salt: string, recordKey: string) {
  if (!recordKey || recordKey.length > 1024) throw new Error("Invalid record key");
  const key = JSON.stringify([mode, salt, recordKey]);
  if (persistent()) return hex(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(key))));
  // Plain HTTP may not provide Web Crypto or Web Locks. Keep all data in
  // this page in that case. Nothing identifying the record leaves memory.
  if (!temporaryIds.has(key)) temporaryIds.set(key, random());
  return temporaryIds.get(key)!;
}

export async function update(mode: ReviewMode, expected: string | null, action: Action): Promise<SaveResult> {
  const key = name(mode);
  const write = async (): Promise<SaveResult> => {
    if (expected !== snapshot(mode)) return "stale";
    let next: string | null = null;
    if (action.type !== "clear") {
      const { data } = inspect(mode, expected);
      const journal: Journal = data ?? { protocol: PROTOCOL, mode, salt: random(), enabled: false, events: [] };
      if (action.type === "enabled") journal.enabled = action.value;
      else {
        if (!journal.enabled) return "stale";
        if (journal.events.length >= MAX_EVENTS) return "full";
        if (action.type === "vote") {
          const id = await identity(mode, journal.salt, action.recordKey);
          if (journal.events.some(event => "id" in event && event.id === id)) return "duplicate";
          const { phase, repeat, views } = action.context;
          journal.events.push({ id, phase, repeat, views, choice: action.choice });
        } else {
          journal.events.push({ restore: action.version });
        }
      }
      next = JSON.stringify(journal);
      inspect(mode, next);
    }
    // Also guard a concurrent change during hashing, including a reset.
    if (expected !== snapshot(mode)) return "stale";
    if (persistent()) {
      if (next === null) localStorage.removeItem(key);
      else localStorage.setItem(key, next);
    } else if (next !== null) transient.set(key, next);
    else {
      transient.delete(key);
      for (const id of temporaryIds.keys()) if (id.startsWith('["' + mode + '",')) temporaryIds.delete(id);
    }
    window.dispatchEvent(new Event(change));
    return "saved";
  };
  return persistent() ? navigator.locks.request(key, write) : write();
}

/** Anonymous, replayable choices with batch-local IDs. No mapping to actual sessions. */
export function exportReview(mode: ReviewMode, value: string) {
  const { data, state } = inspect(mode, value);
  if (!data) throw new Error("Missing review history");
  const events = data.events.map((event, i) => "id" in event
    ? { ...event, id: (i + 1).toString(16).padStart(64, "0") }
    : event);
  return { protocol: PROTOCOL, mode, events, version: state.version, history: state.history, rollbacks: state.rollbacks };
}
