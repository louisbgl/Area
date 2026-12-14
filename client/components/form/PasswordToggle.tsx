import Eye from 'lucide-react-native/icons/eye';
import EyeOff from 'lucide-react-native/icons/eye-off';
import { useTranslation } from 'react-i18next';
import IconButton from '../ui/IconButton';

type Props = { visible: boolean; onToggle: () => void };

/** Shows the password as typed. We have no password reset: a typo at sign-up locks the account. */
export default function PasswordToggle({ visible, onToggle }: Props) {
  const { t } = useTranslation();
  return (
    <IconButton
      icon={visible ? EyeOff : Eye}
      label={t(visible ? 'form.hidePassword' : 'form.showPassword')}
      onPress={onToggle}
      tone="muted"
    />
  );
}
