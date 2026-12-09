import { useTheme } from 'expo-router';
import { useTranslation } from 'react-i18next';
import Languages from 'lucide-react-native/icons/languages';
import HeaderButton from './HeaderButton';

export default function LanguageSwitch() {
  const { t, i18n } = useTranslation();
  const { colors } = useTheme();
  const isFrench = i18n.resolvedLanguage === 'fr';

  return (
    <HeaderButton
      label={t('language.switch')}
      onPress={() => void i18n.changeLanguage(isFrench ? 'en' : 'fr')}
    >
      <Languages size={20} color={colors.text} strokeWidth={1.75} aria-hidden />
    </HeaderButton>
  );
}
