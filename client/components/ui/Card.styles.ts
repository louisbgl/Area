import type { Theme } from 'expo-router';
import { StyleSheet } from 'react-native';
import { uiColors } from '../../theme';
import { fonts } from '../../typography';
import { borderWidth, fontSize, lineHeight, radius, space } from '../../tokens';

export function createStyles({ dark, colors }: Theme) {
  return StyleSheet.create({
    card: {
      width: '100%',
      padding: space.xl,
      gap: space.xl,
      borderWidth,
      borderRadius: radius.surface,
      borderColor: colors.border,
      backgroundColor: colors.card,
    },
    header: {
      gap: space.sm,
    },
    title: {
      color: colors.text,
      fontFamily: fonts.bold,
      fontSize: fontSize.title,
    },
    description: {
      color: uiColors[dark ? 'dark' : 'light'].muted,
      fontFamily: fonts.regular,
      fontSize: fontSize.md,
      lineHeight: lineHeight.md,
    },
    content: {
      gap: space.lg,
    },
    footer: {
      flexDirection: 'row',
      flexWrap: 'wrap',
      justifyContent: 'center',
      alignItems: 'center',
      gap: space.xs,
    },
  });
}
