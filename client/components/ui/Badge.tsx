import { useTheme } from 'expo-router';
import { Text, View } from 'react-native';
import type { Tone } from '../../theme';
import { createStyles } from './Badge.styles';

type Props = { tone: Tone; children: string };

/** shadcn's Badge: a short status, colored by what it means. */
export default function Badge({ tone, children }: Props) {
  const styles = createStyles(useTheme(), tone);
  return (
    <View style={styles.badge}>
      <Text style={styles.text}>{children}</Text>
    </View>
  );
}
