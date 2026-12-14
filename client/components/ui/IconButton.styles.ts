import type { Theme } from 'expo-router';
import { StyleSheet } from 'react-native';
import { controlHeight, radius } from '../../tokens';

export function createStyles(colors: Theme['colors']) {
  return StyleSheet.create({
    button: {
      alignItems: 'center',
      justifyContent: 'center',
      width: controlHeight,
      height: controlHeight,
      borderRadius: radius.control,
      backgroundColor: 'transparent',
    },
    highlighted: {
      backgroundColor: colors.border,
    },
  });
}
