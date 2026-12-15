import { useTheme } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { Text, View } from 'react-native';
import MutedText from '../layout/MutedText';
import { createStyles } from './KeyValueList.styles';

/** A node's output: one line per key. Text stays as it is, anything else is shown as JSON. */
export default function KeyValueList({ values }: { values: Record<string, unknown> | null }) {
  const { t } = useTranslation();
  const styles = createStyles(useTheme());
  const entries = Object.entries(values ?? {});
  if (entries.length === 0) return <MutedText>{t('runs.noData')}</MutedText>;
  return (
    <View style={styles.list}>
      {entries.map(([key, value]) => (
        <View key={key} style={styles.row}>
          <Text style={styles.key}>{key}</Text>
          <Text selectable style={styles.value}>
            {typeof value === 'string' ? value : JSON.stringify(value)}
          </Text>
        </View>
      ))}
    </View>
  );
}
