import type { Theme } from 'expo-router';
import { StyleSheet } from 'react-native';
import { errorColors } from '../../theme';
import { fonts } from '../../typography';
import { borderWidth, controlHeight, fontSize, radius, space } from '../../tokens';

export function createStyles({ dark, colors }: Theme) {
  return StyleSheet.create({
    input: {
      minHeight: controlHeight,
      paddingHorizontal: space.md,
      borderWidth,
      borderRadius: radius.control,
      borderColor: colors.border,
      backgroundColor: colors.background,
      color: colors.text,
      fontFamily: fonts.regular,
      fontSize: fontSize.md,
    },
    invalid: {
      borderColor: errorColors[dark ? 'dark' : 'light'].accent,
    },
    group: {
      justifyContent: 'center',
    },
    withTrailing: {
      // Room for the IconButton at the end
      paddingRight: controlHeight,
    },
    trailing: {
      position: 'absolute',
      right: 0,
    },
  });
}
