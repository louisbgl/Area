import { useTheme } from 'expo-router';
import { Text } from 'react-native';
import { createStyles } from './Label.styles';

type Props = { children: string; nativeID?: string };

/** shadcn's Label: the name above a field. */
export default function Label({ children, nativeID }: Props) {
  const styles = createStyles(useTheme());
  return <Text nativeID={nativeID} style={styles.label}>{children}</Text>;
}
