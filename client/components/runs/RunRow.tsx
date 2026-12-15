import { useTheme } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { View } from 'react-native';
import type { components } from '../../api/schema';
import { formatDateTime, formatDuration } from '../../runs/format';
import MutedText from '../layout/MutedText';
import TextLink from '../ui/TextLink';
import RunStatusBadge from './RunStatusBadge';
import { createStyles } from './RunRow.styles';

type Run = components['schemas']['RunSummary'];

/** One line of a workflow's history: status, when, how long, and the link to its details. */
export default function RunRow({ run }: { run: Run }) {
  const { t, i18n } = useTranslation();
  const styles = createStyles(useTheme());
  const duration = formatDuration(run.started_at, run.finished_at);
  return (
    <View style={styles.row}>
      <RunStatusBadge status={run.status} />
      <MutedText>{formatDateTime(run.created_at, i18n.language)}</MutedText>
      {duration && <MutedText>{duration}</MutedText>}
      <View style={styles.link}>
        <TextLink href={`/run?id=${run.id}`}>{t('runs.details')}</TextLink>
      </View>
    </View>
  );
}
