import { useTranslation } from 'react-i18next';
import AuthHeader from '../components/auth/AuthHeader';
import AuthLayout from '../components/auth/AuthLayout';
import AuthSwitch from '../components/auth/AuthSwitch';
import LoginForm from '../components/auth/LoginForm';
import { Card } from '../components/ui/Card';

export default function LoginScreen() {
  const { t } = useTranslation();
  return (
    <AuthLayout>
      <Card>
        <AuthHeader title={t('auth.login.title')} description={t('auth.login.description')} />
        <LoginForm />
        <AuthSwitch question={t('auth.login.noAccount')} action={t('auth.signup.title')} href="/signup" />
      </Card>
    </AuthLayout>
  );
}
