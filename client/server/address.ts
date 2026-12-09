import AsyncStorage from '@react-native-async-storage/async-storage';
import { normalizeServerAddress } from './connection';

const storageKey = 'area.serverAddress';

export async function getServerAddress(): Promise<string> {
  const address = (await AsyncStorage.getItem(storageKey))
    ?? process.env.EXPO_PUBLIC_API_URL
    ?? 'http://localhost:8080';
  return normalizeServerAddress(address);
}

export async function saveServerAddress(address: string): Promise<void> {
  await AsyncStorage.setItem(storageKey, normalizeServerAddress(address));
}
