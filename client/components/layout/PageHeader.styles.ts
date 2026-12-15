import type { Theme } from 'expo-router';
import { StyleSheet } from 'react-native';
import { fonts } from '../../typography';
import { fontSize, space } from '../../tokens';

export function createStyles({ colors }: Theme) {
  return StyleSheet.create({
    header: {
      flexDirection: 'row',
      flexWrap: 'wrap',
      justifyContent: 'space-between',
      alignItems: 'center',
      gap: space.md,
    },
    title: {
      color: colors.text,
      fontFamily: fonts.bold,
      fontSize: fontSize.title,
    },
    actions: {
      flexDirection: 'row',
      flexWrap: 'wrap',
      alignItems: 'center',
      gap: space.sm,
    },
  });
}
