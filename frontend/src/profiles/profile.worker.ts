/** The worker accepts only a registered profile ID. It cannot submit a job. */
import { panelFor, profiles } from "./collection";
import { openPanel } from "./scoring";

export type ProfileResponse = { id: string; scores: number[] } | { id?: string; failure: true };

function reply(message: ProfileResponse) {
  self.postMessage(message);
}

async function start(id: string) {
  const response = await fetch(panelFor(id).asset, {
    credentials: "omit", mode: "same-origin", redirect: "error",
  });
  if (!response.ok) throw Error("Profile bundle unavailable");
  return openPanel(await response.arrayBuffer(), id);
}

self.onmessage = async (event: MessageEvent<unknown>) => {
  const id = event.data;
  if (typeof id !== "string" || !profiles.has(id)) {
    reply({ failure: true });
    return;
  }
  try {
    const evaluate = await start(id);
    reply({ id, scores: evaluate(id) });
  } catch {
    reply({ id, failure: true });
  }
};
