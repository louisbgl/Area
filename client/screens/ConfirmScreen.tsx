import { useLocalSearchParams } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { useConfirm } from '../auth/useConfirm';
import AuthHeader from '../components/auth/AuthHeader';
import AuthLayout from '../components/auth/AuthLayout';
import ConfirmResult from '../components/auth/ConfirmResult';
import { Card } from '../components/ui/Card';

/** Opened from the confirmation email: `CONFIRM_URL?token=...` (docs/API.md). */
export default function ConfirmScreen() {
  const { t } = useTranslation();
  const { token } = useLocalSearchParams<{ token?: string }>();
  const state = useConfirm(token);
  return (
    <AuthLayout>
      <Card>
        <AuthHeader title={t('auth.confirm.title')} description={t(`auth.confirm.${state.status}`)} />
        <ConfirmResult state={state} />
      </Card>
    </AuthLayout>
  );
}
