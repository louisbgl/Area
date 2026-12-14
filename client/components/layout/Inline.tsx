import type { ReactNode } from 'react';
import { View } from 'react-native';
import { styles } from './Inline.styles';

/** Small things side by side, wrapping on a narrow screen: a badge and its date, a switch and its word. */
export default function Inline({ children }: { children: ReactNode }) {
  return <View style={styles.row}>{children}</View>;
}
