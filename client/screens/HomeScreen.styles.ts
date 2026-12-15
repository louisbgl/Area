import type { Theme } from 'expo-router';
import { StyleSheet } from 'react-native';
import { fontSize, lineHeight, space } from '../tokens';
import { fonts } from '../typography';

export function createStyles(colors: Theme['colors']) {
  return StyleSheet.create({
    container: {
      backgroundColor: colors.background,
      flex: 1,
      justifyContent: 'center',
      alignItems: 'center',
      padding: space.xl,
      gap: space.lg,
    },
    title: {
      color: colors.text,
      fontSize: fontSize.display,
      fontFamily: fonts.bold,
    },
    body: {
      color: colors.text,
      fontFamily: fonts.regular,
      fontSize: fontSize.md,
      lineHeight: lineHeight.md,
    },
  });
}
