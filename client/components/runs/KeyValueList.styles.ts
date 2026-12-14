import type { Theme } from 'expo-router';
import { StyleSheet } from 'react-native';
import { fonts } from '../../typography';
import { fontSize, lineHeight, space } from '../../tokens';

export function createStyles({ colors }: Theme) {
  const text = { color: colors.text, fontSize: fontSize.md, lineHeight: lineHeight.md };
  return StyleSheet.create({
    list: {
      gap: space.sm,
    },
    row: {
      flexDirection: 'row',
      flexWrap: 'wrap',
      gap: space.sm,
    },
    key: {
      ...text,
      fontFamily: fonts.semibold,
    },
    value: {
      ...text,
      flexShrink: 1,
      fontFamily: fonts.regular,
    },
  });
}
