import { useTheme } from 'expo-router';
import { Switch as NativeSwitch } from 'react-native';
import { switchColors } from '../../theme';

type Props = {
  value: boolean;
  onValueChange: (value: boolean) => void;
  /** Read by screen readers: what the switch turns on. */
  label: string;
  disabled?: boolean;
};

/** shadcn's Switch: on or off, in the theme's colors. */
export default function Switch({ value, onValueChange, label, disabled }: Props) {
  const { dark } = useTheme();
  const palette = switchColors[dark ? 'dark' : 'light'];
  return (
    <NativeSwitch
      value={value}
      onValueChange={onValueChange}
      disabled={disabled}
      accessibilityLabel={label}
      trackColor={{ true: palette.on, false: palette.off }}
      thumbColor={value ? palette.thumbOn : palette.thumbOff}
      // The web's "on" thumb color: react-native-web reads it, React Native's types don't have it
      {...{ activeThumbColor: palette.thumbOn }}
    />
  );
}
