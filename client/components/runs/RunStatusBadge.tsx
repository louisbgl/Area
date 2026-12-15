import { useTranslation } from 'react-i18next';
import { statusTone, type Status } from '../../runs/status';
import Badge from '../ui/Badge';

/** A run's or a step's status, translated and colored. */
export default function RunStatusBadge({ status }: { status: Status }) {
  const { t } = useTranslation();
  return <Badge tone={statusTone(status)}>{t(`runs.status.${status}`)}</Badge>;
}
