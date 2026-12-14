import type { Theme } from 'expo-router';
import { StyleSheet } from 'react-native';
import { fonts } from '../../typography';
import { fontSize } from '../../tokens';

export function createStyles({ colors }: Theme) {
  return StyleSheet.create({
    label: {
      color: colors.text,
      fontFamily: fonts.medium,
      fontSize: fontSize.md,
    },
  });
}
