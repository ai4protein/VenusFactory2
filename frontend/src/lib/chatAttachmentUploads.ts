type Receipt = { sessionId: string; path: string };
type Upload = (sessionId: string, files: File[]) => Promise<{ files: { path: string }[] }>;

/** Keep acknowledged uploads with the browser File while a rejected draft can be retried. */
export class ChatAttachmentUploads {
  private receipts = new WeakMap<File, Receipt>();

  async paths(sessionId: string, files: File[], upload: Upload): Promise<string[]> {
    const resolved = new Map<File, string>();
    const missing: File[] = [];
    for (const file of files) {
      const receipt = this.receipts.get(file);
      if (receipt?.sessionId === sessionId) resolved.set(file, receipt.path);
      else missing.push(file);
    }
    if (missing.length) {
      const result = await upload(sessionId, missing);
      if (!Array.isArray(result.files) || result.files.length !== missing.length || result.files.some(item => !item?.path)) {
        throw new Error(globalThis.location?.pathname.startsWith('/zh/')
          ? '未能确认全部附件已上传。请重试。' : 'Could not confirm every attachment was uploaded. Please try again.');
      }
      missing.forEach((file, i) => {
        const path = result.files[i].path;
        this.receipts.set(file, { sessionId, path });
        resolved.set(file, path);
      });
    }
    return files.map(file => resolved.get(file)!);
  }

  forget(file: File, sessionId: string) {
    if (this.receipts.get(file)?.sessionId === sessionId) this.receipts.delete(file);
  }
}
