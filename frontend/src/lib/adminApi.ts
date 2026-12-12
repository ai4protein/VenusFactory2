import { readResponseError } from './responseError';

export async function adminApi<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await fetch('/api/admin' + path, {
    method,
    cache: 'no-store',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', 'X-Venus-Access': '1' },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  });
  if (!response.ok) {
    if (response.status === 401 && path !== '/login') window.dispatchEvent(new Event('vf:admin-expired'));
    throw new Error(await readResponseError(response));
  }
  try {
    return await response.json() as T;
  } catch {
    throw new Error(globalThis.location?.pathname.startsWith('/zh/')
      ? '管理服务返回了无效响应，请稍后重试。'
      : 'The administration service returned an invalid response. Please try again.');
  }
}
