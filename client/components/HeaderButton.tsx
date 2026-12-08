import { useTheme } from 'expo-router';
import { type ReactNode } from 'react';
import { Pressable, StyleSheet } from 'react-native';

type Props = {
  label: string;
  onPress: () => void;
  children: ReactNode;
  disabled?: boolean;
};

export default function HeaderButton({ label, onPress, children, disabled }: Props) {
  const { colors } = useTheme();

  return (
    <Pressable
      role="button"
      accessibilityLabel={label}
      onPress={onPress}
      disabled={disabled}
      style={({ pressed }) => [styles.button, {
        borderColor: colors.border,
        backgroundColor: pressed ? colors.border : colors.card,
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
    borderWidth: 1,
  },
});
