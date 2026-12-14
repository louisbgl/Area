import type { Theme } from 'expo-router';
import { StyleSheet } from 'react-native';
import { errorColors } from '../../theme';
import { fonts } from '../../typography';
import { fontSize } from '../../tokens';

export function createStyles({ dark }: Theme) {
  return StyleSheet.create({
    message: {
      color: errorColors[dark ? 'dark' : 'light'].accent,
      fontFamily: fonts.medium,
      fontSize: fontSize.sm,
    },
  });
}
