import type { WorkspaceFile } from "./workspaceApi";

type Draft = { message: string; files: File[]; workspaceFiles: WorkspaceFile[] };

/** Unsent drafts live only in this mounted chat. Keep File references, never read or persist their bytes. */
export class AgentDrafts {
  private saved = new Map<string, Draft>();
  private owner = "";

  // A newly allocated session owns the draft already being submitted.
  adopt(sessionId: string) {
    this.owner = sessionId;
  }

  forget(sessionId: string) {
    this.saved.delete(sessionId);
  }

  sync(sessionId: string, draft: Draft): Draft | undefined {
    if (sessionId !== this.owner) {
      this.owner = sessionId;
      return this.saved.get(sessionId) ?? { message: "", files: [], workspaceFiles: [] };
    }
    if (!sessionId) return;
    this.saved.delete(sessionId);
    if (!draft.message && !draft.files.length && !draft.workspaceFiles.length) return;
    this.saved.set(sessionId, draft);
    while (this.saved.size > 8) this.saved.delete(this.saved.keys().next().value!);
  }
}
