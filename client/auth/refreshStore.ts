import * as SecureStore from 'expo-secure-store';
import type { RefreshStore } from './session';

const key = 'area.refreshToken';

/** Mobile: Android Keystore through SecureStore. Never AsyncStorage, which is plain text. */
export const refreshStore: RefreshStore = {
  delivery: 'body',
  load: () => SecureStore.getItemAsync(key),
  save: (token) => (token ? SecureStore.setItemAsync(key, token) : SecureStore.deleteItemAsync(key)),
};
