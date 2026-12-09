import { useTheme } from 'expo-router';
import CircleAlert from 'lucide-react-native/icons/circle-alert';
import RotateCw from 'lucide-react-native/icons/rotate-cw';
import { useTranslation } from 'react-i18next';
import { ActivityIndicator, Pressable, Text, View } from 'react-native';
import { createStyles } from './ApiErrorNotice.styles';

type Props = {
  code: string;
  onRetry?: () => void;
  retrying?: boolean;
};

export default function ApiErrorNotice({ code, onRetry, retrying = false }: Props) {
  const { t } = useTranslation();
  const theme = useTheme();
  const styles = createStyles(theme);
  const message = t(`apiErrors.messages.${code}`, {
    defaultValue: t('apiErrors.messages.unknown'),
    returnObjects: false,
  });

  return (
    <View
      role="alert"
      accessibilityLiveRegion="polite"
      style={styles.notice}
    >
      <CircleAlert size={22} color={styles.icon.color} aria-hidden />
      <View style={styles.content}>
        <Text style={styles.title}>{t('apiErrors.title')}</Text>
        <Text style={styles.message}>{message}</Text>
        {onRetry && (
          <Pressable
            role="button"
            onPress={onRetry}
            disabled={retrying}
            accessibilityState={{ busy: retrying }}
            style={({ pressed }) => [styles.retry, (pressed || retrying) && styles.dimmed]}
          >
            {retrying
              ? <ActivityIndicator size="small" color={styles.icon.color} />
              : <RotateCw size={16} color={styles.icon.color} aria-hidden />}
            <Text style={styles.retryText}>
              {t(retrying ? 'apiErrors.retrying' : 'apiErrors.retry')}
            </Text>
          </Pressable>
        )}
      </View>
    </View>
  );
}
