import { Link, useTheme } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { StyleSheet, Text, View } from 'react-native';

export default function HomeScreen() {
  const { t } = useTranslation();
  const { colors } = useTheme();

  return (
    <View style={[styles.container, { backgroundColor: colors.background }]}>
      <Text role="heading" style={[styles.title, { color: colors.text }]}>AREA</Text>
      <Text style={{ color: colors.text }}>{t('home.description')}</Text>
      <Text style={{ color: colors.text }}>{t('home.comingSoon')}</Text>
      <Link href="/server" style={{ color: colors.primary, padding: 12, textDecorationLine: 'underline' }}>{t('server.title')}</Link>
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
    fontWeight: '700',
  },
});
