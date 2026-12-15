import type { Theme } from 'expo-router';
import { StyleSheet } from 'react-native';
import { uiColors } from '../../theme';
import { fonts } from '../../typography';
import { borderWidth, controlHeight, dimmed, fontSize, radius, space } from '../../tokens';

export type ButtonVariant = 'default' | 'outline' | 'ghost' | 'link';

export function createStyles({ dark, colors }: Theme, variant: ButtonVariant) {
  const { onPrimary } = uiColors[dark ? 'dark' : 'light'];
  const filled = variant === 'default';
  return StyleSheet.create({
    button: {
      minHeight: controlHeight,
      paddingHorizontal: variant === 'link' ? 0 : space.lg,
      borderRadius: radius.control,
      borderWidth: variant === 'outline' ? borderWidth : 0,
      borderColor: colors.border,
      backgroundColor: filled ? colors.primary : 'transparent',
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'center',
      gap: space.sm,
    },
    dimmed: {
      opacity: dimmed,
    },
    text: {
      color: filled ? onPrimary : variant === 'link' ? colors.primary : colors.text,
      fontFamily: fonts.semibold,
      fontSize: fontSize.md,
      textDecorationLine: variant === 'link' ? 'underline' : 'none',
    },
  });
}
