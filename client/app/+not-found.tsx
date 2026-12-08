import { Link } from 'expo-router';
import { StyleSheet, Text, View } from 'react-native';

export default function NotFoundScreen() {
  return (
    <View style={styles.container}>
      <Text role="heading" style={styles.title}>Page introuvable</Text>
      <Link href="/" style={styles.link}>Retour à l’accueil</Link>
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
