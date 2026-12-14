import { useTranslation } from 'react-i18next';
import { ActivityIndicator } from 'react-native';
import type { ConfirmState } from '../../auth/useConfirm';
import ApiErrorNotice from '../ApiErrorNotice';
import { CardContent } from '../ui/Card';
import TextLink from '../ui/TextLink';

/** The spinner, then the way to the login, or why it failed. */
export default function ConfirmResult({ state }: { state: ConfirmState }) {
  const { t } = useTranslation();
  if (state.status === 'confirming') return <ActivityIndicator accessibilityLabel={t('auth.confirm.confirming')} />;
  return (
    <CardContent>
      {state.status === 'failed' && <ApiErrorNotice code={state.code} />}
      <TextLink href="/login">{t('auth.toLogin')}</TextLink>
    </CardContent>
  );
}
