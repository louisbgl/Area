import { useTranslation } from 'react-i18next';
import AuthHeader from '../components/auth/AuthHeader';
import AuthLayout from '../components/auth/AuthLayout';
import { Card, CardFooter } from '../components/ui/Card';
import TextLink from '../components/ui/TextLink';

export default function SignupSentScreen() {
  const { t } = useTranslation();
  return (
    <AuthLayout>
      <Card>
        <AuthHeader title={t('auth.signupSent.title')} description={t('auth.signupSent.description')} />
        <CardFooter>
          <TextLink href="/login">{t('auth.toLogin')}</TextLink>
        </CardFooter>
      </Card>
    </AuthLayout>
  );
}
