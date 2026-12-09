import type { Theme } from 'expo-router';
import { StyleSheet } from 'react-native';
import { errorColors } from '../theme';
import { fonts } from '../typography';

export function createStyles({ dark, colors }: Pick<Theme, 'dark' | 'colors'>) {
  const alertColors = errorColors[dark ? 'dark' : 'light'];
  return StyleSheet.create({
    content: {
      flexGrow: 1,
      padding: 24,
      gap: 16,
      width: '100%',
      maxWidth: 600,
      alignSelf: 'center',
    },
    title: {
      color: colors.text,
      fontSize: 24,
      fontFamily: fonts.bold,
    },
    body: {
      color: colors.text,
      fontFamily: fonts.regular,
      lineHeight: 22,
    },
    buttonText: {
      color: colors.primary,
      fontFamily: fonts.semibold,
    },
    error: {
      color: alertColors.accent,
      backgroundColor: alertColors.background,
      borderColor: alertColors.border,
      borderWidth: 1,
      borderRadius: 8,
      padding: 12,
    },
    input: {
      color: colors.text,
      borderColor: colors.border,
      backgroundColor: colors.card,
      borderWidth: 1,
      borderRadius: 8,
      minHeight: 48,
      padding: 12,
      fontSize: 16,
      fontFamily: fonts.regular,
    },
    button: {
      borderColor: colors.primary,
      borderWidth: 1,
      borderRadius: 8,
      minHeight: 48,
      alignItems: 'center',
      justifyContent: 'center',
      padding: 12,
    },
    dimmed: {
      opacity: 0.5,
    },
  });
}
