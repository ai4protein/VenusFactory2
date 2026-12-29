/** The worker accepts only a registered profile ID. It cannot submit a job. */
import { profiles } from "./collection";
import { openPanel } from "./scoring";

export type ProfileResponse = { id: string; scores: number[] } | { id?: string; failure: true };

function reply(message: ProfileResponse) {
  self.postMessage(message);
}

let session: ReturnType<typeof openPanel> | undefined;

async function start() {
  const response = await fetch(new URL("./panel.bin", import.meta.url), {
    credentials: "omit", mode: "same-origin", redirect: "error",
  });
  if (!response.ok) throw Error("Profile bundle unavailable");
  return openPanel(await response.arrayBuffer());
}

self.onmessage = async (event: MessageEvent<unknown>) => {
  const id = event.data;
  if (typeof id !== "string" || !profiles.has(id)) {
    reply({ failure: true });
    return;
  }
  try {
    session ??= start();
    const evaluate = await session;
    reply({ id, scores: evaluate(id) });
  } catch {
    session = undefined;
    reply({ id, failure: true });
  }
};
