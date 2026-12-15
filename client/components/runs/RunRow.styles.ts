import type { Theme } from 'expo-router';
import { StyleSheet } from 'react-native';
import { borderWidth, space } from '../../tokens';

export function createStyles({ colors }: Theme) {
  return StyleSheet.create({
    row: {
      flexDirection: 'row',
      flexWrap: 'wrap',
      alignItems: 'center',
      gap: space.md,
      paddingVertical: space.md,
      borderBottomWidth: borderWidth,
      borderColor: colors.border,
    },
    link: {
      marginLeft: 'auto',
    },
  });
}
