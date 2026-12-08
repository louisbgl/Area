import { useTheme } from 'expo-router';
import { useTranslation } from 'react-i18next';
import Svg, { Circle, Path } from 'react-native-svg';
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
      <Svg
        width={22}
        height={22}
        viewBox="0 0 24 24"
        fill="none"
        stroke={colors.primary}
        strokeWidth={1.75}
        aria-hidden
      >
        <Circle cx={12} cy={12} r={9} />
        <Path d="M3 12h18M12 3a18 18 0 0 1 0 18 18 18 0 0 1 0-18Z" />
      </Svg>
    </HeaderButton>
  );
}
