import { Link } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { StyleSheet, Text, View } from 'react-native';

export default function NotFoundScreen() {
  const { t } = useTranslation();

  return (
    <View style={styles.container}>
      <Text role="heading" style={styles.title}>{t('notFound.title')}</Text>
      <Link href="/" style={styles.link}>{t('notFound.backHome')}</Link>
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
    backgroundColor: '#ffffff',
  },
  title: {
    fontSize: 24,
    fontWeight: '700',
  },
  link: {
    color: '#1d4ed8',
    textDecorationLine: 'underline',
    padding: 12,
  },
});
