import RotateCw from 'lucide-react-native/icons/rotate-cw';
import { useTranslation } from 'react-i18next';
import IconButton from '../ui/IconButton';

/** Loads the page's data again. No auto refresh: the user decides. */
export default function RefreshButton({ onPress }: { onPress: () => void }) {
  const { t } = useTranslation();
  return <IconButton icon={RotateCw} label={t('workflows.refresh')} onPress={onPress} />;
}
