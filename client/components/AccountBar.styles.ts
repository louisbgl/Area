import type { Theme } from 'expo-router';
import { StyleSheet } from 'react-native';
import { fonts } from '../typography';
import { space } from '../tokens';

export function createStyles({ colors }: Theme) {
  return StyleSheet.create({
    bar: {
      alignItems: 'center',
      gap: space.md,
    },
    email: {
      color: colors.text,
      fontFamily: fonts.medium,
    },
  });
}
