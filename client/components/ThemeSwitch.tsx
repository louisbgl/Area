import { useTheme } from 'expo-router';
import { useTranslation } from 'react-i18next';
import Moon from 'lucide-react-native/icons/moon';
import Sun from 'lucide-react-native/icons/sun';
import HeaderButton from './HeaderButton';

type Props = {
  onPress: () => void;
  disabled: boolean;
};

export default function ThemeSwitch({ onPress, disabled }: Props) {
  const { dark, colors } = useTheme();
  const { t } = useTranslation();
  const Icon = dark ? Sun : Moon;

  return (
    <HeaderButton
      label={t(dark ? 'theme.light' : 'theme.dark')}
      onPress={onPress}
      disabled={disabled}
    >
      <Icon size={20} color={colors.text} strokeWidth={1.75} aria-hidden />
    </HeaderButton>
  );
}
