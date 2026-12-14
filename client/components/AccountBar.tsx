import { useTheme } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { Text, View } from 'react-native';
import { useSession } from '../auth/useSession';
import { createStyles } from './AccountBar.styles';
import LogoutButton from './LogoutButton';

/** Who is logged in, and the way out. */
export default function AccountBar() {
  const { t } = useTranslation();
  const { state } = useSession();
  const styles = createStyles(useTheme());
  if (state.status !== 'signedIn') return null;
  return (
    <View style={styles.bar}>
      <Text style={styles.email}>{t('auth.signedInAs', { email: state.user.email })}</Text>
      <LogoutButton />
    </View>
  );
}
