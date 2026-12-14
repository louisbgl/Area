import { useTheme } from 'expo-router';
import { ActivityIndicator } from 'react-native';
import { uiColors } from '../../theme';
import Button from '../ui/Button';

type Props = { label: string; busy: boolean; onPress: () => void };

/** The form's main button. While the request runs, a spinner replaces the label. */
export default function SubmitButton({ label, busy, onPress }: Props) {
  const { dark } = useTheme();
  return (
    <Button onPress={onPress} busy={busy}>
      {busy ? <ActivityIndicator color={uiColors[dark ? 'dark' : 'light'].onPrimary} /> : label}
    </Button>
  );
}
