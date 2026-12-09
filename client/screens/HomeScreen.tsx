import { Link, useTheme } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { Text, View } from 'react-native';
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
      <Link href="/server" style={styles.link}>{t('server.title')}</Link>
    </View>
  );
}
