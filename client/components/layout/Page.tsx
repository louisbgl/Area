import { useTheme } from 'expo-router';
import type { ReactNode } from 'react';
import { ScrollView, View } from 'react-native';
import { createStyles } from './Page.styles';

/** Every logged-in list page: one column, from the top, scrolling. */
export default function Page({ children }: { children: ReactNode }) {
  const styles = createStyles(useTheme());
  return (
    <ScrollView contentContainerStyle={styles.page}>
      <View style={styles.column}>{children}</View>
    </ScrollView>
  );
}
