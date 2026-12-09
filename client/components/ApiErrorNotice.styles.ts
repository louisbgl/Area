import type { Theme } from 'expo-router';
import { StyleSheet } from 'react-native';
import { errorColors } from '../theme';
import { fonts } from '../typography';

export function createStyles({ dark, colors }: Theme) {
  const alertColors = errorColors[dark ? 'dark' : 'light'];
  return StyleSheet.create({
    icon: {
      color: alertColors.accent,
    },
    dimmed: {
      opacity: 0.6,
    },
    notice: {
      backgroundColor: alertColors.background,
      borderColor: alertColors.border,
      width: '100%',
      maxWidth: 560,
      flexDirection: 'row',
      alignItems: 'flex-start',
      gap: 12,
      padding: 18,
      borderWidth: 1,
      borderRadius: 14,
    },
    content: {
      flex: 1,
      gap: 6,
    },
    title: {
      color: colors.text,
      fontSize: 15,
      fontFamily: fonts.semibold,
      lineHeight: 22,
    },
    message: {
      color: colors.text,
      fontFamily: fonts.regular,
      fontSize: 14,
      lineHeight: 22,
    },
    retry: {
      alignSelf: 'flex-start',
      flexDirection: 'row',
      alignItems: 'center',
      gap: 8,
      minHeight: 44,
      paddingHorizontal: 8,
      marginLeft: -8,
    },
    retryText: {
      color: alertColors.accent,
      fontSize: 14,
      fontFamily: fonts.semibold,
    },
  });
}
