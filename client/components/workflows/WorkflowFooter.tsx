import { useState, type ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { View } from 'react-native';
import MutedText from '../layout/MutedText';
import Button from '../ui/Button';
import { CardFooter } from '../ui/Card';
import { styles } from './WorkflowFooter.styles';

type Props = { name: string; busy: boolean; onDelete: () => void; children: ReactNode };

/** The card's footer: its links and **Delete**, which asks first, like disconnecting a service. */
export default function WorkflowFooter({ name, busy, onDelete, children }: Props) {
  const { t } = useTranslation();
  const [confirming, setConfirming] = useState(false);
  if (confirming) {
    return (
      <View style={styles.confirmation}>
        <MutedText>{t('workflows.deleteWarning', { name })}</MutedText>
        <CardFooter>
          <Button variant="outline" onPress={() => setConfirming(false)}>{t('workflows.cancel')}</Button>
          <Button tone="danger" onPress={() => { setConfirming(false); onDelete(); }}>
            {t('workflows.confirmDelete')}
          </Button>
        </CardFooter>
      </View>
    );
  }
  return (
    <CardFooter>
      {children}
      <Button variant="outline" tone="danger" busy={busy} onPress={() => setConfirming(true)}>
        {t(busy ? 'workflows.deleting' : 'workflows.delete')}
      </Button>
    </CardFooter>
  );
}
