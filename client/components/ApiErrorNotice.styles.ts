import type { Theme } from 'expo-router';
import { StyleSheet } from 'react-native';
import { errorColors, toneColors } from '../theme';
import { fonts } from '../typography';
import { borderWidth, controlHeight, dimmed, fontSize, lineHeight, radius, space } from '../tokens';

/** `success`: the same notice for something that worked (see `SuccessNotice`). */
export function createStyles({ dark, colors }: Theme, tone: 'error' | 'success' = 'error') {
  const success = toneColors[dark ? 'dark' : 'light'].success;
  const alertColors = tone === 'error' ? errorColors[dark ? 'dark' : 'light']
    : { background: success.background, border: success.background, accent: success.text };
  return StyleSheet.create({
    icon: {
      color: alertColors.accent,
    },
    dimmed: {
      opacity: dimmed,
    },
    notice: {
      backgroundColor: alertColors.background,
      borderColor: alertColors.border,
      width: '100%',
      flexDirection: 'row',
      alignItems: 'flex-start',
      gap: space.md,
      padding: space.xl,
      borderWidth,
      borderRadius: radius.surface,
    },
    content: {
      flex: 1,
      gap: space.sm,
    },
    title: {
      color: colors.text,
      fontSize: fontSize.md,
      fontFamily: fonts.semibold,
      lineHeight: lineHeight.md,
    },
    message: {
      color: colors.text,
      fontFamily: fonts.regular,
      fontSize: fontSize.md,
      lineHeight: lineHeight.md,
    },
    retry: {
      alignSelf: 'flex-start',
      flexDirection: 'row',
      alignItems: 'center',
      gap: space.sm,
      minHeight: controlHeight,
      paddingHorizontal: space.sm,
      // The text lines up with the message; only the tap area sticks out
      marginLeft: -space.sm,
    },
    retryText: {
      color: alertColors.accent,
      fontSize: fontSize.md,
      fontFamily: fonts.semibold,
    },
  });
}
