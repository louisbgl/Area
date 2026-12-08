import AsyncStorage from '@react-native-async-storage/async-storage';

const storageKey = 'area.serverAddress';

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

export async function getServerAddress(): Promise<string> {
  return (await AsyncStorage.getItem(storageKey)) ?? process.env.EXPO_PUBLIC_API_URL ?? '';
}

export async function checkServerAddress(address: string): Promise<void> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 8000);
  try {
    const response = await fetch(`${address}/openapi.json`, { signal: controller.signal });
    if (!response.ok) throw new Error('unreachable');
    const spec = await response.json();
    if (typeof spec?.openapi !== 'string' || typeof spec?.paths !== 'object' || !spec.paths) {
      throw new Error('unreachable');
    }
  } finally {
    clearTimeout(timeout);
  }
}

export async function saveServerAddress(address: string): Promise<void> {
  await AsyncStorage.setItem(storageKey, address);
}
