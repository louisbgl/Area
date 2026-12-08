import { useTheme } from 'expo-router';
import { type ReactNode, useState } from 'react';
import { Pressable, StyleSheet } from 'react-native';

type Props = {
  label: string;
  onPress: () => void;
  children: ReactNode;
  disabled?: boolean;
};

export default function HeaderButton({ label, onPress, children, disabled }: Props) {
  const { colors } = useTheme();
  const [hovered, setHovered] = useState(false);

  return (
    <Pressable
      role="button"
      accessibilityLabel={label}
      onPress={onPress}
      disabled={disabled}
      onHoverIn={() => setHovered(true)}
      onHoverOut={() => setHovered(false)}
      style={({ pressed }) => [styles.button, {
        backgroundColor: pressed || hovered ? colors.border : 'transparent',
      }]}
    >
      {children}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  button: {
    alignItems: 'center',
    justifyContent: 'center',
    minHeight: 44,
    minWidth: 44,
    borderRadius: 10,
  },
});
