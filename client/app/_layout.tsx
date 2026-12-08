import '../i18n';
import { Stack, ThemeProvider } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import * as SystemUI from 'expo-system-ui';
import { useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';
import LanguageSwitch from '../components/LanguageSwitch';
import ThemeSwitch from '../components/ThemeSwitch';
import { useAppTheme } from '../theme';

export default function RootLayout() {
  const { t, i18n } = useTranslation();
  const { theme, toggleTheme, ready } = useAppTheme();

  useEffect(() => {
    if (typeof document !== 'undefined') {
      document.documentElement.lang = i18n.resolvedLanguage ?? 'fr';
    }
  }, [i18n.resolvedLanguage]);

  useEffect(() => {
    if (typeof document !== 'undefined') {
      document.documentElement.style.colorScheme = theme.dark ? 'dark' : 'light';
    }
    void SystemUI.setBackgroundColorAsync(theme.colors.background);
  }, [theme]);

  return (
    <ThemeProvider value={theme}>
      <StatusBar style={theme.dark ? 'light' : 'dark'} />
      <Stack screenOptions={{
        headerRight: () => (
          <View style={styles.headerActions}>
            <ThemeSwitch onPress={toggleTheme} disabled={!ready} />
            <LanguageSwitch />
          </View>
        ),
        headerBackTitle: t('navigation.back'),
      }}>
        <Stack.Screen name="index" options={{ title: 'AREA' }} />
        <Stack.Screen name="server" options={{ title: t('server.title') }} />
        <Stack.Screen name="+not-found" options={{ title: t('notFound.title') }} />
      </Stack>
    </ThemeProvider>
  );
}

const styles = StyleSheet.create({
  headerActions: {
    flexDirection: 'row',
    gap: 8,
    marginRight: 16,
  },
});
