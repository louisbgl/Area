import { useTheme } from 'expo-router';
import type { ReactNode } from 'react';
import { Text, View } from 'react-native';
import { createStyles } from './PageHeader.styles';

type Props = { title: string; children?: ReactNode };

/** The page title, and its actions on the right (they go under it on a narrow screen). */
export default function PageHeader({ title, children }: Props) {
  const styles = createStyles(useTheme());
  return (
    <View style={styles.header}>
      <Text role="heading" style={styles.title}>{title}</Text>
      <View style={styles.actions}>{children}</View>
    </View>
  );
}
