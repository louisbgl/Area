import { useTheme } from 'expo-router';
import type { LucideIcon } from 'lucide-react-native';
import { useState } from 'react';
import { Pressable } from 'react-native';
import { uiColors } from '../../theme';
import Icon from './Icon';
import { createStyles } from './IconButton.styles';

type Props = {
  icon: LucideIcon;
  /** Read by screen readers: the button has no text. */
  label: string;
  onPress: () => void;
  disabled?: boolean;
  expanded?: boolean;
  controls?: string;
  /** `muted`: inside a field, quieter than the text. */
  tone?: 'default' | 'muted';
};

/** A square button with one icon: header actions, the password toggle. */
export default function IconButton({ icon, label, onPress, disabled, tone = 'default', expanded, controls }: Props) {
  const theme = useTheme();
  const styles = createStyles(theme.colors);
  const [hovered, setHovered] = useState(false);
  const color = tone === 'muted' ? uiColors[theme.dark ? 'dark' : 'light'].muted : theme.colors.text;

  return (
    <Pressable
      role="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled, expanded }}
      aria-controls={controls}
      onPress={onPress}
      disabled={disabled}
      onHoverIn={() => setHovered(true)}
      onHoverOut={() => setHovered(false)}
      style={({ pressed }) => [styles.button, (pressed || hovered) && styles.highlighted]}
    >
      <Icon as={icon} color={color} />
    </Pressable>
  );
}
