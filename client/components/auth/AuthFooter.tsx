import { useTranslation } from 'react-i18next';
import { View } from 'react-native';
import ApkLink from '../ApkLink';
import TextLink from '../ui/TextLink';
import { styles } from './AuthFooter.styles';

/** On a phone, the server must be set before logging in: its link stays reachable here. */
export default function AuthFooter() {
  const { t } = useTranslation();
  return (
    <View style={styles.footer}>
      <TextLink href="/server">{t('server.title')}</TextLink>
      <ApkLink />
    </View>
  );
}
