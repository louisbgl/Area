import type { Theme } from 'expo-router';
import { StyleSheet } from 'react-native';
import { uiColors } from '../../theme';
import { fonts } from '../../typography';
import { controlHeight, fontSize, radius, space } from '../../tokens';

export function createStyles({ dark, colors }: Theme, active = false) {
  return StyleSheet.create({
    navigation: {
      minHeight: controlHeight,
      flexDirection: 'row',
      alignItems: 'center',
      gap: space.md,
      padding: space.md,
      borderRadius: radius.control,
      backgroundColor: active ? colors.border : 'transparent',
    },
    hovered: { backgroundColor: colors.border },
    navigationText: {
      flexShrink: 1,
      color: active ? colors.primary : uiColors[dark ? 'dark' : 'light'].muted,
      fontFamily: active ? fonts.semibold : fonts.regular,
      fontSize: fontSize.md,
    },
    link: {
      color: colors.primary,
      fontFamily: fonts.semibold,
      fontSize: fontSize.md,
      textDecorationLine: 'underline',
      padding: space.xs,
    },
  });
}
