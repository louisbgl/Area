import type { Theme } from 'expo-router';
import { StyleSheet } from 'react-native';
import { fontSize, space } from '../tokens';
import { fonts } from '../typography';

export function createStyles(colors: Theme['colors']) {
  return StyleSheet.create({
    container: {
      backgroundColor: colors.background,
      flex: 1,
      justifyContent: 'center',
      alignItems: 'center',
      padding: space.xl,
      gap: space.lg,
    },
    title: {
      color: colors.text,
      fontSize: fontSize.title,
      fontFamily: fonts.bold,
    },
  });
}
