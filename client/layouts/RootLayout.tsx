import '../i18n';
import { Manrope_400Regular } from '@expo-google-fonts/manrope/400Regular';
import { Manrope_500Medium } from '@expo-google-fonts/manrope/500Medium';
import { Manrope_600SemiBold } from '@expo-google-fonts/manrope/600SemiBold';
import { Manrope_700Bold } from '@expo-google-fonts/manrope/700Bold';
import { useFonts } from 'expo-font';
import { SplashScreen, ThemeProvider } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import * as SystemUI from 'expo-system-ui';
import { useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import SessionProvider from '../auth/SessionProvider';
import { useAppTheme } from '../theme';
import AppStack from './AppStack';

void SplashScreen.preventAutoHideAsync();

export default function RootLayout() {
  const [fontsLoaded, fontError] = useFonts({
    Manrope_400Regular,
    Manrope_500Medium,
    Manrope_600SemiBold,
    Manrope_700Bold,
  });
  const { i18n } = useTranslation();
  const { theme, toggleTheme, ready } = useAppTheme();

  useEffect(() => {
    if (ready && (fontsLoaded || fontError)) void SplashScreen.hideAsync();
  }, [ready, fontsLoaded, fontError]);

  useEffect(() => {
    if (typeof document !== 'undefined') {
      document.documentElement.lang = i18n.resolvedLanguage ?? 'fr';
    }
  }, [i18n.resolvedLanguage]);

  useEffect(() => {
    if (!ready) return;
    if (typeof document !== 'undefined') {
      document.documentElement.style.colorScheme = theme.dark ? 'dark' : 'light';
      document.documentElement.style.setProperty('--area-background', theme.colors.background);
    }
    void SystemUI.setBackgroundColorAsync(theme.colors.background);
  }, [ready, theme]);

  if (!ready || (!fontsLoaded && !fontError)) return null;

  return (
    <ThemeProvider value={theme}>
      <StatusBar style={theme.dark ? 'light' : 'dark'} />
      <SessionProvider>
        <AppStack onToggleTheme={toggleTheme} themeReady={ready} />
      </SessionProvider>
    </ThemeProvider>
  );
}
