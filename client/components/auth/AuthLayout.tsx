import { useTheme } from 'expo-router';
import type { ReactNode } from 'react';
import { ScrollView, View } from 'react-native';
import AuthFooter from './AuthFooter';
import { createStyles } from './AuthLayout.styles';

/** Every page you see before logging in: one card in the middle, the footer under it. */
export default function AuthLayout({ children }: { children: ReactNode }) {
  const styles = createStyles(useTheme());
  return (
    <ScrollView contentContainerStyle={styles.page} keyboardShouldPersistTaps="handled">
      <View style={styles.column}>
        {children}
        <AuthFooter />
      </View>
    </ScrollView>
  );
}
