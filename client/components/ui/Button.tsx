import { useTheme } from 'expo-router';
import type { LucideIcon } from 'lucide-react-native';
import type { ReactNode } from 'react';
import { Pressable, Text } from 'react-native';
import Icon from './Icon';
import { createStyles, type ButtonVariant } from './Button.styles';

type Props = {
  children: ReactNode;
  onPress?: () => void;
  variant?: ButtonVariant;
  disabled?: boolean;
  busy?: boolean;
  icon?: LucideIcon;
  tone?: 'default' | 'danger';
};

/** Shared button with shadcn-inspired variants, optional icon and danger tone. */
export default function Button({ children, onPress, variant = 'default', disabled, busy, icon, tone = 'default' }: Props) {
  const styles = createStyles(useTheme(), variant, tone);
  return (
    <Pressable
      role="button"
      onPress={onPress}
      disabled={disabled || busy}
      accessibilityState={{ disabled: disabled || busy, busy }}
      style={({ pressed }) => [styles.button, (pressed || disabled || busy) && styles.dimmed]}
    >
      {icon && <Icon as={icon} color={styles.text.color} />}
      {typeof children === 'string' ? <Text style={styles.text}>{children}</Text> : children}
    </Pressable>
  );
}
