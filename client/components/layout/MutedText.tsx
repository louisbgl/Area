import { useTheme } from 'expo-router';
import { Text } from 'react-native';
import { createStyles } from './MutedText.styles';

/** Secondary text: dates, durations, empty states. */
export default function MutedText({ children }: { children: string }) {
  return <Text style={createStyles(useTheme()).text}>{children}</Text>;
}
