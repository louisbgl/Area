import { useTheme } from 'expo-router';
import Moon from 'lucide-react-native/icons/moon';
import Sun from 'lucide-react-native/icons/sun';
import { useTranslation } from 'react-i18next';
import IconButton from './ui/IconButton';

type Props = {
  onPress: () => void;
  disabled: boolean;
};

export default function ThemeSwitch({ onPress, disabled }: Props) {
  const { dark } = useTheme();
  const { t } = useTranslation();

  return (
    <IconButton
      icon={dark ? Sun : Moon}
      label={t(dark ? 'theme.light' : 'theme.dark')}
      onPress={onPress}
      disabled={disabled}
    />
  );
}
