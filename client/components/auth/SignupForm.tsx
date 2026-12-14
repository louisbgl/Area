import { useTranslation } from 'react-i18next';
import { useSignupForm } from '../../auth/useSignupForm';
import EmailField from '../form/EmailField';
import FormProblem from '../form/FormProblem';
import PasswordField from '../form/PasswordField';
import SubmitButton from '../form/SubmitButton';
import { CardContent } from '../ui/Card';

export default function SignupForm() {
  const { t } = useTranslation();
  const form = useSignupForm();
  const submit = () => void form.submit();
  return (
    <CardContent>
      <EmailField value={form.email} onChange={form.setEmail} error={form.errors.email} />
      <PasswordField
        purpose="new"
        value={form.password}
        onChange={form.setPassword}
        error={form.errors.password}
        onSubmit={submit}
      />
      <FormProblem code={form.problem} />
      <SubmitButton label={t('auth.signup.submit')} busy={form.busy} onPress={submit} />
    </CardContent>
  );
}
