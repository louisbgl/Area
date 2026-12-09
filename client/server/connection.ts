export function normalizeServerAddress(value: string): string {
  const url = new URL(value.trim());
  if (
    !['http:', 'https:'].includes(url.protocol) ||
    url.username || url.password || url.search || url.hash
  ) {
    throw new Error('invalidAddress');
  }
  return url.toString().replace(/\/+$/, '');
}

export async function checkServerAddress(address: string): Promise<void> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 8000);
  try {
    const response = await fetch(`${address}/openapi.json`, { signal: controller.signal });
    if (!response.ok) throw new Error('unreachable');
    const spec = await response.json();
    if (
      typeof spec?.openapi !== 'string' || !/^3\.\d+\.\d+$/.test(spec.openapi) ||
      !spec.paths || typeof spec.paths !== 'object' || Array.isArray(spec.paths)
    ) {
      throw new Error('unreachable');
    }
  } finally {
    clearTimeout(timeout);
  }
}
