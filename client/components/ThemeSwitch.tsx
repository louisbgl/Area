import { useTheme } from 'expo-router';
import { useTranslation } from 'react-i18next';
import Svg, { Circle, Path } from 'react-native-svg';
import HeaderButton from './HeaderButton';

type Props = {
  onPress: () => void;
  disabled: boolean;
};

export default function ThemeSwitch({ onPress, disabled }: Props) {
  const { dark, colors } = useTheme();
  const { t } = useTranslation();

  return (
    <HeaderButton
      label={t(dark ? 'theme.light' : 'theme.dark')}
      onPress={onPress}
      disabled={disabled}
    >
      <Svg
        width={22}
        height={22}
        viewBox="0 0 24 24"
        fill="none"
        stroke={colors.primary}
        strokeWidth={1.75}
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden
      >
        {dark ? (
          <>
            <Circle cx={12} cy={12} r={4} />
            <Path d="M12 2v2m0 16v2M2 12h2m16 0h2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42" />
          </>
        ) : (
          <Path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79Z" />
        )}
      </Svg>
    </HeaderButton>
  );
}
