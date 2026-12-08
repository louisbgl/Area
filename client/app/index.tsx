import { Link, useTheme } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { StyleSheet, Text, View } from 'react-native';
import { fonts } from '../typography';

export default function HomeScreen() {
  const { t } = useTranslation();
  const { colors } = useTheme();

  return (
    <View style={[styles.container, { backgroundColor: colors.background }]}>
      <Text role="heading" style={[styles.title, { color: colors.text }]}>AREA</Text>
      <Text style={[styles.body, { color: colors.text }]}>{t('home.description')}</Text>
      <Text style={[styles.body, { color: colors.text }]}>{t('home.comingSoon')}</Text>
      <Link href="/server" style={[styles.link, { color: colors.primary }]}>{t('server.title')}</Link>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    padding: 24,
    gap: 16,
  },
  title: {
    fontSize: 32,
    fontFamily: fonts.bold,
  },
  link: {
    fontFamily: fonts.medium,
    padding: 12,
    textDecorationLine: 'underline',
  },
  body: {
    fontFamily: fonts.regular,
  },
});
