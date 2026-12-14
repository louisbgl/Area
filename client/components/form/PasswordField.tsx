import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { FieldError } from '../../auth/validation';
import Input from '../ui/Input';
import FormField from './FormField';
import PasswordToggle from './PasswordToggle';

type Props = {
  value: string;
  onChange: (value: string) => void;
  error: FieldError | null | undefined;
  /** `new`: sign-up, so password managers offer to generate one. */
  purpose: 'current' | 'new';
  onSubmit?: () => void;
};

export default function PasswordField({ value, onChange, error, purpose, onSubmit }: Props) {
  const { t } = useTranslation();
  const [visible, setVisible] = useState(false);
  return (
    <FormField label={t('form.password')} error={error}>
      {(labelId) => (
        <Input
          aria-labelledby={labelId}
          value={value}
          onChangeText={onChange}
          invalid={Boolean(error)}
          secureTextEntry={!visible}
          trailing={<PasswordToggle visible={visible} onToggle={() => setVisible(!visible)} />}
          autoComplete={purpose === 'new' ? 'new-password' : 'current-password'}
          textContentType={purpose === 'new' ? 'newPassword' : 'password'}
          autoCapitalize="none"
          autoCorrect={false}
          returnKeyType="go"
          onSubmitEditing={onSubmit}
        />
      )}
    </FormField>
  );
}
