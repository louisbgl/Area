import Languages from 'lucide-react-native/icons/languages';
import { useTranslation } from 'react-i18next';
import IconButton from './ui/IconButton';

export default function LanguageSwitch() {
  const { t, i18n } = useTranslation();
  const isFrench = i18n.resolvedLanguage === 'fr';

  return (
    <IconButton
      icon={Languages}
      label={t('language.switch')}
      onPress={() => void i18n.changeLanguage(isFrench ? 'en' : 'fr')}
    />
  );
}
