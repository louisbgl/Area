import { useTheme } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { Text } from 'react-native';
import type { FieldError } from '../../auth/validation';
import { PASSWORD_MAX, PASSWORD_MIN } from '../../auth/validation';
import { createStyles } from './FieldMessage.styles';

/** Why a field is refused, translated. */
export default function FieldMessage({ error }: { error: FieldError }) {
  const { t } = useTranslation();
  const styles = createStyles(useTheme());
  return (
    <Text role="alert" style={styles.message}>
      {t(`form.errors.${error}`, { min: PASSWORD_MIN, max: PASSWORD_MAX })}
    </Text>
  );
}
