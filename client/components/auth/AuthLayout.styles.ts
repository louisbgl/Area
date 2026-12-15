import type { Theme } from 'expo-router';
import { StyleSheet } from 'react-native';
import { formWidth, space } from '../../tokens';

export function createStyles({ colors }: Theme) {
  return StyleSheet.create({
    page: {
      flexGrow: 1,
      justifyContent: 'center',
      alignItems: 'center',
      padding: space.xl,
      backgroundColor: colors.background,
    },
    column: {
      width: '100%',
      maxWidth: formWidth,
      gap: space.lg,
      alignItems: 'center',
    },
  });
}
