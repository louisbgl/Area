import { useTheme } from 'expo-router';
import CircleAlert from 'lucide-react-native/icons/circle-alert';
import RotateCw from 'lucide-react-native/icons/rotate-cw';
import { useTranslation } from 'react-i18next';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { errorColors } from '../theme';
import { fonts } from '../typography';

type Props = {
  code: string;
  onRetry?: () => void;
  retrying?: boolean;
};

export default function ApiErrorNotice({ code, onRetry, retrying = false }: Props) {
  const { t } = useTranslation();
  const { dark, colors } = useTheme();
  const alertColors = errorColors[dark ? 'dark' : 'light'];
  const message = t(`apiErrors.messages.${code}`, {
    defaultValue: t('apiErrors.messages.unknown'),
    returnObjects: false,
  });

  return (
    <View
      role="alert"
      accessibilityLiveRegion="polite"
      style={[styles.notice, {
        backgroundColor: alertColors.background,
        borderColor: alertColors.border,
      }]}
    >
      <CircleAlert size={22} color={alertColors.accent} aria-hidden />
      <View style={styles.content}>
        <Text style={[styles.title, { color: colors.text }]}>{t('apiErrors.title')}</Text>
        <Text style={[styles.message, { color: colors.text }]}>{message}</Text>
        {onRetry && (
          <Pressable
            role="button"
            onPress={onRetry}
            disabled={retrying}
            accessibilityState={{ busy: retrying }}
            style={({ pressed }) => [styles.retry, { opacity: pressed || retrying ? 0.6 : 1 }]}
          >
            {retrying
              ? <ActivityIndicator size="small" color={alertColors.accent} />
              : <RotateCw size={16} color={alertColors.accent} aria-hidden />}
            <Text style={[styles.retryText, { color: alertColors.accent }]}>
              {t(retrying ? 'apiErrors.retrying' : 'apiErrors.retry')}
            </Text>
          </Pressable>
        )}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  notice: {
    width: '100%',
    maxWidth: 560,
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 12,
    padding: 18,
    borderWidth: 1,
    borderRadius: 14,
  },
  content: {
    flex: 1,
    gap: 6,
  },
  title: {
    fontSize: 15,
    fontFamily: fonts.semibold,
    lineHeight: 22,
  },
  message: {
    fontFamily: fonts.regular,
    fontSize: 14,
    lineHeight: 22,
  },
  retry: {
    alignSelf: 'flex-start',
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    minHeight: 44,
    paddingHorizontal: 8,
    marginLeft: -8,
  },
  retryText: {
    fontSize: 14,
    fontFamily: fonts.semibold,
  },
});
