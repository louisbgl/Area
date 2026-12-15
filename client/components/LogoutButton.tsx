import LogOut from 'lucide-react-native/icons/log-out';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSession } from '../auth/useSession';
import Button from './ui/Button';

export default function LogoutButton() {
  const { t } = useTranslation();
  const { logout } = useSession();
  const [busy, setBusy] = useState(false);

  async function signOut() {
    setBusy(true);
    try { await logout(); } finally { setBusy(false); }
  }

  return (
    <Button variant="outline" tone="danger" icon={LogOut} busy={busy} onPress={() => void signOut()}>
      {t('auth.logout')}
    </Button>
  );
}
