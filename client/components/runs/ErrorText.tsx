import { useTheme } from 'expo-router';
import { Text } from 'react-native';
import { createStyles } from '../form/FieldMessage.styles';

/** An error message from the server, as it is: a run's or a step's `error`. */
export default function ErrorText({ children }: { children: string }) {
  return <Text selectable style={createStyles(useTheme()).message}>{children}</Text>;
}
