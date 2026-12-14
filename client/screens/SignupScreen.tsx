import { useTranslation } from 'react-i18next';
import AuthHeader from '../components/auth/AuthHeader';
import AuthLayout from '../components/auth/AuthLayout';
import AuthSwitch from '../components/auth/AuthSwitch';
import SignupForm from '../components/auth/SignupForm';
import { Card } from '../components/ui/Card';

export default function SignupScreen() {
  const { t } = useTranslation();
  return (
    <AuthLayout>
      <Card>
        <AuthHeader title={t('auth.signup.title')} description={t('auth.signup.description')} />
        <SignupForm />
        <AuthSwitch question={t('auth.signup.hasAccount')} action={t('auth.login.title')} href="/login" />
      </Card>
    </AuthLayout>
  );
}
