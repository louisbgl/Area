import type { Theme } from 'expo-router';
import { StyleSheet } from 'react-native';
import { uiColors } from '../../theme';
import { fonts } from '../../typography';
import { fontSize, lineHeight } from '../../tokens';

export function createStyles({ dark }: Theme) {
  return StyleSheet.create({
    text: {
      color: uiColors[dark ? 'dark' : 'light'].muted,
      fontFamily: fonts.regular,
      fontSize: fontSize.md,
      lineHeight: lineHeight.md,
    },
  });
}
