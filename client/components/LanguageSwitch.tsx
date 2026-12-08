import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet } from 'react-native';
import Svg, { Circle, Path } from 'react-native-svg';

export default function LanguageSwitch() {
  const { t, i18n } = useTranslation();
  const isFrench = i18n.resolvedLanguage === 'fr';

  return (
    <Pressable
      role="button"
      accessibilityLabel={t('language.switch')}
      onPress={() => void i18n.changeLanguage(isFrench ? 'en' : 'fr')}
      style={({ pressed }) => [styles.button, pressed && styles.pressed]}
    >
      <Svg
        width={22}
        height={22}
        viewBox="0 0 24 24"
        fill="none"
        stroke="#1d4ed8"
        strokeWidth={1.75}
        aria-hidden
      >
        <Circle cx={12} cy={12} r={9} />
        <Path d="M3 12h18M12 3a18 18 0 0 1 0 18 18 18 0 0 1 0-18Z" />
      </Svg>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  button: {
    alignItems: 'center',
    justifyContent: 'center',
    minHeight: 44,
    minWidth: 44,
    marginRight: 16,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: '#e2e8f0',
    backgroundColor: '#f8fafc',
  },
  pressed: {
    backgroundColor: '#e2e8f0',
  },
});
