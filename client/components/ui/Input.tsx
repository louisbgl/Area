import { useTheme } from 'expo-router';
import type { ReactNode } from 'react';
import { TextInput, View, type TextInputProps } from 'react-native';
import { uiColors } from '../../theme';
import { createStyles } from './Input.styles';

type Props = Omit<TextInputProps, 'style'> & {
  invalid?: boolean;
  /** A small button inside the field, at its end (like shadcn's InputGroup). */
  trailing?: ReactNode;
};

/** shadcn's Input. `invalid` draws the error border and tells screen readers. */
export default function Input({ invalid = false, trailing, ...props }: Props) {
  const theme = useTheme();
  const styles = createStyles(theme);
  const input = (
    <TextInput
      aria-invalid={invalid}
      placeholderTextColor={uiColors[theme.dark ? 'dark' : 'light'].muted}
      style={[styles.input, invalid && styles.invalid, Boolean(trailing) && styles.withTrailing]}
      {...props}
    />
  );
  if (!trailing) return input;
  return (
    <View style={styles.group}>
      {input}
      <View style={styles.trailing}>{trailing}</View>
    </View>
  );
}
