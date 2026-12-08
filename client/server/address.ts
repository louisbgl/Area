import AsyncStorage from '@react-native-async-storage/async-storage';

const storageKey = 'area.serverAddress';

export async function getServerAddress(): Promise<string> {
  return (await AsyncStorage.getItem(storageKey)) ?? process.env.EXPO_PUBLIC_API_URL ?? '';
}

export async function saveServerAddress(address: string): Promise<void> {
  await AsyncStorage.setItem(storageKey, address);
}
