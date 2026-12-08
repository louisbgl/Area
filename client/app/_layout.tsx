import '../i18n';
import { Stack } from 'expo-router';
import { useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import LanguageSwitch from '../components/LanguageSwitch';

export default function RootLayout() {
  const { t, i18n } = useTranslation();

  useEffect(() => {
    if (typeof document !== 'undefined') {
      document.documentElement.lang = i18n.resolvedLanguage ?? 'fr';
    }
  }, [i18n.resolvedLanguage]);

  return (
    <Stack screenOptions={{
      headerRight: () => <LanguageSwitch />,
      headerBackTitle: t('navigation.back'),
    }}>
      <Stack.Screen name="index" options={{ title: 'AREA' }} />
      <Stack.Screen name="+not-found" options={{ title: t('notFound.title') }} />
    </Stack>
  );
}
