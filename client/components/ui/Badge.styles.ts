import type { Theme } from 'expo-router';
import { StyleSheet } from 'react-native';
import { toneColors, type Tone } from '../../theme';
import { fonts } from '../../typography';
import { fontSize, radius, space } from '../../tokens';

export function createStyles({ dark }: Theme, tone: Tone) {
  const colors = toneColors[dark ? 'dark' : 'light'][tone];
  return StyleSheet.create({
    badge: {
      alignSelf: 'flex-start',
      paddingHorizontal: space.sm,
      paddingVertical: space.xs,
      borderRadius: radius.control,
      backgroundColor: colors.background,
    },
    text: {
      color: colors.text,
      fontFamily: fonts.semibold,
      fontSize: fontSize.sm,
    },
  });
}
