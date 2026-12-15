import type { Theme } from 'expo-router';
import { StyleSheet } from 'react-native';
import { errorColors } from '../theme';
import { borderWidth, fontSize, formWidth, lineHeight, radius, space } from '../tokens';
import { fonts } from '../typography';

export function createStyles({ dark, colors }: Pick<Theme, 'dark' | 'colors'>) {
  const alertColors = errorColors[dark ? 'dark' : 'light'];
  return StyleSheet.create({
    content: {
      flexGrow: 1,
      padding: space.xl,
      gap: space.lg,
      width: '100%',
      maxWidth: formWidth,
      alignSelf: 'center',
    },
    title: {
      color: colors.text,
      fontSize: fontSize.title,
      fontFamily: fonts.bold,
    },
    body: {
      color: colors.text,
      fontFamily: fonts.regular,
      fontSize: fontSize.md,
      lineHeight: lineHeight.md,
    },
    error: {
      color: alertColors.accent,
      backgroundColor: alertColors.background,
      borderColor: alertColors.border,
      borderWidth,
      borderRadius: radius.surface,
      padding: space.xl,
    },
  });
}
