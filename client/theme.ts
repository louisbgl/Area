import AsyncStorage from '@react-native-async-storage/async-storage';
import { DarkTheme, DefaultTheme } from 'expo-router';
import { useEffect, useState } from 'react';
import { useColorScheme } from 'react-native';

const lightTheme = {
  ...DefaultTheme,
  colors: {
    ...DefaultTheme.colors,
    primary: '#1d4ed8',
    background: '#ffffff',
    card: '#f8fafc',
    text: '#0f172a',
    border: '#e2e8f0',
  },
};

const darkTheme = {
  ...DarkTheme,
  colors: {
    ...DarkTheme.colors,
    primary: '#93c5fd',
    background: '#0f172a',
    card: '#1e293b',
    text: '#f1f5f9',
    border: '#334155',
  },
};

export function useAppTheme() {
  const systemTheme = useColorScheme();
  const [mode, setMode] = useState<'light' | 'dark' | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    AsyncStorage.getItem('area.theme')
      .then((saved) => {
        if (saved === 'light' || saved === 'dark') setMode(saved);
      })
      .catch((error) => console.warn('Could not load theme', error))
      .finally(() => setReady(true));
  }, []);

  const dark = ready && (mode ?? systemTheme) === 'dark';

  function toggleTheme() {
    const next = dark ? 'light' : 'dark';
    setMode(next);
    AsyncStorage.setItem('area.theme', next)
      .catch((error) => console.warn('Could not save theme', error));
  }

  return { theme: dark ? darkTheme : lightTheme, toggleTheme, ready };
}
