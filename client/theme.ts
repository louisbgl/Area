import AsyncStorage from '@react-native-async-storage/async-storage';
import { DarkTheme, DefaultTheme } from 'expo-router';
import { useEffect, useState } from 'react';
import { useColorScheme } from 'react-native';
import { fonts } from './typography';

const navigationFonts = {
  regular: { fontFamily: fonts.regular, fontWeight: 'normal' as const },
  medium: { fontFamily: fonts.medium, fontWeight: 'normal' as const },
  bold: { fontFamily: fonts.bold, fontWeight: 'normal' as const },
  heavy: { fontFamily: fonts.bold, fontWeight: 'normal' as const },
};

export const errorColors = {
  light: { background: '#fff1f2', border: '#fecdd3', accent: '#be123c' },
  dark: { background: '#2d1b27', border: '#713047', accent: '#fda4af' },
};

/** Colors the navigation theme has no slot for. `onPrimary`: text on a primary background. */
export const uiColors = {
  light: { onPrimary: '#ffffff', muted: '#475569' },
  dark: { onPrimary: '#0f172a', muted: '#94a3b8' },
};

/** Badge colors, by meaning. `neutral`: waiting or off. */
/**
 * The switch's own colors. Dark: a light thumb in both states, so it never melts into the page,
 * and a stronger blue track so the white thumb stands out (3:1 against the card and the track).
 */
export const switchColors = {
  light: { on: '#1d4ed8', off: '#e2e8f0', thumbOn: '#ffffff', thumbOff: '#ffffff' },
  dark: { on: '#3b82f6', off: '#475569', thumbOn: '#ffffff', thumbOff: '#cbd5e1' },
};

export const toneColors = {
  light: {
    success: { background: '#dcfce7', text: '#166534' },
    danger: { background: '#ffe4e6', text: '#9f1239' },
    info: { background: '#dbeafe', text: '#1e40af' },
    neutral: { background: '#f1f5f9', text: '#334155' },
  },
  dark: {
    success: { background: '#14532d', text: '#bbf7d0' },
    danger: { background: '#4c0519', text: '#fecdd3' },
    info: { background: '#1e3a8a', text: '#bfdbfe' },
    neutral: { background: '#334155', text: '#e2e8f0' },
  },
};

export type Tone = keyof typeof toneColors.light;

const lightTheme = {
  ...DefaultTheme,
  fonts: navigationFonts,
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
  fonts: navigationFonts,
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
