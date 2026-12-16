import { useState, type ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { View } from 'react-native';
import Archive from 'lucide-react-native/icons/archive';
import MutedText from '../layout/MutedText';
import Button from '../ui/Button';
import { CardFooter } from '../ui/Card';
import { styles } from './WorkflowFooter.styles';

type Props = { name: string; busy: boolean; onArchive: () => void; children: ReactNode };

/** The card's links and archive confirmation. */
export default function WorkflowFooter({ name, busy, onArchive, children }: Props) {
  const { t } = useTranslation();
  const [confirming, setConfirming] = useState(false);
  if (confirming) {
    return (
      <View style={styles.confirmation}>
        <MutedText>{t('workflows.archiveWarning', { name })}</MutedText>
        <CardFooter>
          <Button variant="outline" onPress={() => setConfirming(false)}>{t('workflows.cancel')}</Button>
          <Button onPress={() => { setConfirming(false); onArchive(); }}>
            {t('workflows.confirmArchive')}
          </Button>
        </CardFooter>
      </View>
    );
  }
  return (
    <CardFooter>
      {children}
      <Button variant="outline" icon={Archive} busy={busy} onPress={() => setConfirming(true)}>
        {t(busy ? 'workflows.archiving' : 'workflows.archive')}
      </Button>
    </CardFooter>
  );
}
