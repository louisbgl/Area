import type { Theme } from 'expo-router';
import { StyleSheet } from 'react-native';
import { pageWidth, space } from '../../tokens';

export function createStyles({ colors }: Theme) {
  return StyleSheet.create({
    page: {
      flexGrow: 1,
      alignItems: 'center',
      padding: space.xl,
      backgroundColor: colors.background,
    },
    column: {
      width: '100%',
      maxWidth: pageWidth,
      gap: space.lg,
    },
  });
}
