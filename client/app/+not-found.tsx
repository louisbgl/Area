import { Link, useTheme } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { StyleSheet, Text, View } from 'react-native';
import { fonts } from '../typography';

export default function NotFoundScreen() {
  const { t } = useTranslation();
  const { colors } = useTheme();

  return (
    <View style={[styles.container, { backgroundColor: colors.background }]}>
      <Text role="heading" style={[styles.title, { color: colors.text }]}>{t('notFound.title')}</Text>
      <Link href="/" style={[styles.link, { color: colors.primary }]}>{t('notFound.backHome')}</Link>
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
    fontSize: 24,
    fontFamily: fonts.bold,
  },
  link: {
    fontFamily: fonts.regular,
    textDecorationLine: 'underline',
    padding: 12,
  },
});
