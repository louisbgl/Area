import { useTranslation } from 'react-i18next';
import { useSession } from '../auth/useSession';
import Button from './ui/Button';

export default function LogoutButton() {
  const { t } = useTranslation();
  const { logout } = useSession();
  return <Button variant="outline" onPress={() => void logout()}>{t('auth.logout')}</Button>;
}
