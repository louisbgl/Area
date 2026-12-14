import type { Theme } from 'expo-router';
import { StyleSheet } from 'react-native';
import { fonts } from '../../typography';
import { fontSize, space } from '../../tokens';

export function createStyles({ colors }: Theme) {
  return StyleSheet.create({
    link: {
      color: colors.primary,
      fontFamily: fonts.semibold,
      fontSize: fontSize.md,
      textDecorationLine: 'underline',
      padding: space.xs,
    },
  });
}
