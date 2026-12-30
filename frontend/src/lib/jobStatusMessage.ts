/** Translate only the public failure messages emitted by the search adapter. */
export function jobStatusMessage(status: string, message: string, zh: boolean): string {
  if (!zh || status !== 'failed') return message;
  switch (message) {
    case 'Search provider rate limit reached. Retry later or choose another source.':
      return '检索服务暂时限流。请稍后重试，或选择其他来源。';
    case 'Search provider timed out. Retry later or choose another source.':
      return '检索服务响应超时。请稍后重试，或选择其他来源。';
    case 'The search provider did not return a complete result. Please retry.':
      return '检索服务未返回完整结果。请稍后重试。';
    default:
      return message;
  }
}
