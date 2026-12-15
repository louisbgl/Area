import { useTheme } from 'expo-router';
import type { ReactNode } from 'react';
import { Pressable, Text } from 'react-native';
import { createStyles, type ButtonVariant } from './Button.styles';

type Props = {
  children: ReactNode;
  onPress?: () => void;
  variant?: ButtonVariant;
  disabled?: boolean;
  busy?: boolean;
};

/** shadcn's Button: `default`, `outline`, `ghost` or `link`. Text children get the variant's text style. */
export default function Button({ children, onPress, variant = 'default', disabled, busy }: Props) {
  const styles = createStyles(useTheme(), variant);
  return (
    <Pressable
      role="button"
      onPress={onPress}
      disabled={disabled || busy}
      accessibilityState={{ disabled: disabled || busy, busy }}
      style={({ pressed }) => [styles.button, (pressed || disabled || busy) && styles.dimmed]}
    >
      {typeof children === 'string' ? <Text style={styles.text}>{children}</Text> : children}
    </Pressable>
  );
}
