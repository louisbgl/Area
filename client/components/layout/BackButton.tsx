import { router, type Href } from 'expo-router';
import ArrowLeft from 'lucide-react-native/icons/arrow-left';
import { useTranslation } from 'react-i18next';
import IconButton from '../ui/IconButton';

/** Back to the previous page, or to `fallback` when the page was opened directly. */
export default function BackButton({ fallback }: { fallback: Href }) {
  const { t } = useTranslation();
  return (
    <IconButton
      icon={ArrowLeft}
      label={t('navigation.back')}
      onPress={() => (router.canGoBack() ? router.back() : router.replace(fallback))}
    />
  );
}
