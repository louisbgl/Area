import { useTheme } from 'expo-router';
import { ActivityIndicator } from 'react-native';
import ApiErrorNotice from '../ApiErrorNotice';

type Props = { loading: boolean; error: string | null; onRetry: () => void };

/** What a page shows before its data is there: a spinner, or the error with a retry. */
export default function LoadState({ loading, error, onRetry }: Props) {
  const { colors } = useTheme();
  if (error) return <ApiErrorNotice code={error} onRetry={onRetry} retrying={loading} />;
  if (loading) return <ActivityIndicator color={colors.primary} />;
  return null;
}
