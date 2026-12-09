import type { Theme } from 'expo-router';
import { StyleSheet } from 'react-native';

export function createStyles(colors: Theme['colors']) {
  return StyleSheet.create({
    button: {
      alignItems: 'center',
      justifyContent: 'center',
      minHeight: 44,
      minWidth: 44,
      borderRadius: 10,
      backgroundColor: 'transparent',
    },
    highlighted: {
      backgroundColor: colors.border,
    },
  });
}
