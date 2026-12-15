import { useTranslation } from 'react-i18next';
import MutedText from '../components/layout/MutedText';
import Page from '../components/layout/Page';

export default function ServicesScreen() {
  const { t } = useTranslation();
  return <Page><MutedText>{t('services.webOnly')}</MutedText></Page>;
}
