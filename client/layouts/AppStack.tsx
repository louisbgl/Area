import { Stack } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { View } from 'react-native';
import { useSession } from '../auth/useSession';
import LanguageSwitch from '../components/LanguageSwitch';
import ThemeSwitch from '../components/ThemeSwitch';
import { styles } from './AppStack.styles';

/** Every page, and who may open it. A guarded page sends the others to the first one they may see. */
type Props = { onToggleTheme: () => void; themeReady: boolean };

export default function AppStack({ onToggleTheme, themeReady }: Props) {
  const { t } = useTranslation();
  const { state } = useSession();

  // Until the launch refresh answers, we don't know which pages to show
  if (state.status === 'loading') return null;
  const signedIn = state.status === 'signedIn';

  return (
    <Stack screenOptions={{
      headerRight: () => (
        <View style={styles.headerActions}>
          <ThemeSwitch onPress={onToggleTheme} disabled={!themeReady} />
          <LanguageSwitch />
        </View>
      ),
      headerBackTitle: t('navigation.back'),
    }}>
      <Stack.Protected guard={signedIn}>
        <Stack.Screen name="connections" options={{ title: t('services.title') }} />
        <Stack.Screen name="index" options={{ title: 'AREA' }} />
        <Stack.Screen name="workflows/builder" options={{ title: t('builder.title') }} />
        <Stack.Screen name="workflows/index" options={{ title: t('workflows.title') }} />
        <Stack.Screen name="workflows/runs" options={{ title: t('runs.title') }} />
        <Stack.Screen name="run" options={{ title: t('runs.detailsTitle') }} />
      </Stack.Protected>
      <Stack.Protected guard={!signedIn}>
        <Stack.Screen name="login" options={{ title: t('auth.login.title') }} />
        <Stack.Screen name="signup" options={{ title: t('auth.signup.title') }} />
        <Stack.Screen name="signup-sent" options={{ title: t('auth.signupSent.title') }} />
      </Stack.Protected>
      <Stack.Screen name="confirm" options={{ title: t('auth.confirm.title') }} />
      <Stack.Screen name="server" options={{ title: t('server.title') }} />
      <Stack.Screen name="+not-found" options={{ title: t('notFound.title') }} />
    </Stack>
  );
}
