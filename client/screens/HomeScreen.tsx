import { useTheme } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { Platform, Text, View } from 'react-native';
import AccountBar from '../components/AccountBar';
import ApkLink from '../components/ApkLink';
import TextLink from '../components/ui/TextLink';
import { createStyles } from './HomeScreen.styles';

export default function HomeScreen() {
  const { t } = useTranslation();
  const { colors } = useTheme();
  const styles = createStyles(colors);

  return (
    <View style={styles.container}>
      <Text role="heading" style={styles.title}>AREA</Text>
      <Text style={styles.body}>{t('home.description')}</Text>
      <Text style={styles.body}>{t('home.comingSoon')}</Text>
      <TextLink href="/server">{t('server.title')}</TextLink>
      <TextLink href="/workflows">{t('workflows.title')}</TextLink>
      {Platform.OS === 'web' && <TextLink href="/workflows/builder">{t('builder.title')}</TextLink>}
      {Platform.OS === 'web' && <TextLink href="/connections">{t('services.title')}</TextLink>}
      <ApkLink />
      <AccountBar />
    </View>
  );
}
