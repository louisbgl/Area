import type { Theme } from 'expo-router';
import { StyleSheet } from 'react-native';
import { fonts } from '../typography';

export function createStyles(colors: Theme['colors']) {
  return StyleSheet.create({
    container: {
      backgroundColor: colors.background,
      flex: 1,
      justifyContent: 'center',
      alignItems: 'center',
      padding: 24,
      gap: 16,
    },
    title: {
      color: colors.text,
      fontSize: 32,
      fontFamily: fonts.bold,
    },
    body: {
      color: colors.text,
      fontFamily: fonts.regular,
    },
    link: {
      color: colors.primary,
      fontFamily: fonts.medium,
      padding: 12,
      textDecorationLine: 'underline',
    },
  });
}
