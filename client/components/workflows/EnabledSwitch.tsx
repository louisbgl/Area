import { useTranslation } from 'react-i18next';
import Inline from '../layout/Inline';
import MutedText from '../layout/MutedText';
import Switch from '../ui/Switch';

type Props = { name: string; enabled: boolean; busy: boolean; onChange: (enabled: boolean) => void };

/** On or off, with the word next to it so the state doesn't rely on color. */
export default function EnabledSwitch({ name, enabled, busy, onChange }: Props) {
  const { t } = useTranslation();
  return (
    <Inline>
      <Switch value={enabled} onValueChange={onChange} disabled={busy} label={t('workflows.enable', { name })} />
      <MutedText>{t(enabled ? 'workflows.on' : 'workflows.off')}</MutedText>
    </Inline>
  );
}
