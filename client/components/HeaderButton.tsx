import { useTheme } from 'expo-router';
import { type ReactNode, useState } from 'react';
import { Pressable } from 'react-native';
import { createStyles } from './HeaderButton.styles';

type Props = {
  label: string;
  onPress: () => void;
  children: ReactNode;
  disabled?: boolean;
};

export default function HeaderButton({ label, onPress, children, disabled }: Props) {
  const { colors } = useTheme();
  const styles = createStyles(colors);
  const [hovered, setHovered] = useState(false);

  return (
    <Pressable
      role="button"
      accessibilityLabel={label}
      onPress={onPress}
      disabled={disabled}
      onHoverIn={() => setHovered(true)}
      onHoverOut={() => setHovered(false)}
      style={({ pressed }) => [styles.button, (pressed || hovered) && styles.highlighted]}
    >
      {children}
    </Pressable>
  );
}
