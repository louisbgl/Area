import { useTranslation } from 'react-i18next';
import type { FieldError } from '../../auth/validation';
import Input from '../ui/Input';
import FormField from './FormField';

type Props = {
  value: string;
  onChange: (value: string) => void;
  error: FieldError | null | undefined;
  onSubmit?: () => void;
};

export default function EmailField({ value, onChange, error, onSubmit }: Props) {
  const { t } = useTranslation();
  return (
    <FormField label={t('form.email')} error={error}>
      {(labelId) => (
        <Input
          aria-labelledby={labelId}
          value={value}
          onChangeText={onChange}
          invalid={Boolean(error)}
          autoComplete="email"
          textContentType="emailAddress"
          keyboardType="email-address"
          autoCapitalize="none"
          autoCorrect={false}
          returnKeyType="next"
          onSubmitEditing={onSubmit}
        />
      )}
    </FormField>
  );
}
