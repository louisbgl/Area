import { Link, useTheme } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { Linking, Platform, Text, View } from 'react-native';
import { createStyles } from './HomeScreen.styles';

/** Built by the `mobile` service and served next to the web client (docs/MOBILE.md). */
const APK_URL = '/apk/area.apk';

export default function HomeScreen() {
  const { t } = useTranslation();
  const { colors } = useTheme();
  const styles = createStyles(colors);

  return (
    <View style={styles.container}>
      <Text role="heading" style={styles.title}>AREA</Text>
      <Text style={styles.body}>{t('home.description')}</Text>
      <Text style={styles.body}>{t('home.comingSoon')}</Text>
      <Link href="/server" style={styles.link}>{t('server.title')}</Link>
      {Platform.OS === 'web' && <Link href="/workflows/builder" style={styles.link}>{t('builder.title')}</Link>}
      {Platform.OS === 'web' && (
        <Text role="link" style={styles.link} onPress={() => Linking.openURL(APK_URL)}>
          {t('home.downloadApk')}
        </Text>
      )}
    </View>
  );
}
