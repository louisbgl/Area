import { useTheme } from 'expo-router';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { ActivityIndicator, ScrollView, Text } from 'react-native';
import { session } from '../auth/currentSession';
import Button from '../components/ui/Button';
import Input from '../components/ui/Input';
import Label from '../components/ui/Label';
import { getServerAddress, saveServerAddress } from '../server/address';
import { checkServerAddress, normalizeServerAddress } from '../server/connection';
import { createStyles } from './ServerScreen.styles';

type ErrorKey = 'invalidAddress' | 'unreachable' | 'loadError' | 'saveError';

export default function ServerScreen() {
  const { t } = useTranslation();
  const { dark, colors } = useTheme();
  const styles = createStyles({ dark, colors });
  const [address, setAddress] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<ErrorKey | null>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    let active = true;
    getServerAddress()
      .then((value) => { if (active) setAddress(value); })
      .catch(() => { if (active) setError('loadError'); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  async function save() {
    if (loading || saving) return;
    setError(null);
    setSaved(false);
    let normalized: string;
    try {
      normalized = normalizeServerAddress(address);
    } catch {
      setError('invalidAddress');
      return;
    }
    setSaving(true);
    try {
      try {
        await checkServerAddress(normalized);
      } catch {
        setError('unreachable');
        return;
      }
      try {
        // Tokens belong to the old server: never send them to a new one
        if (normalized !== await getServerAddress()) await session.forget();
        await saveServerAddress(normalized);
      } catch {
        setError('saveError');
        return;
      }
      setAddress(normalized);
      setSaved(true);
    } finally {
      setSaving(false);
    }
  }

  return (
    <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
      <Text role="heading" style={styles.title}>{t('server.title')}</Text>
      <Text style={styles.body}>{t('server.description')}</Text>
      <Label nativeID="server-address-label">{t('server.address')}</Label>
      <Input
        accessibilityLabel={t('server.address')}
        accessibilityLabelledBy="server-address-label"
        value={address}
        onChangeText={(value) => { setAddress(value); setError(null); setSaved(false); }}
        placeholder="http://192.168.1.10:8080"
        autoCapitalize="none"
        autoCorrect={false}
        keyboardType="url"
        returnKeyType="go"
        editable={!loading && !saving}
        onSubmitEditing={() => { void save(); }}
      />
      <Text style={styles.body}>{t('server.hint')}</Text>
      {(loading || saving) && <ActivityIndicator color={colors.primary} accessibilityLabel={t(loading ? 'server.loading' : 'server.checking')} />}
      {error && (
        <Text
          role="alert"
          accessibilityLiveRegion="assertive"
          style={[styles.body, styles.error]}
        >
          {t(`server.${error}`)}
        </Text>
      )}
      {saved && <Text accessibilityLiveRegion="polite" style={styles.body}>{t('server.saved')}</Text>}
      <Button disabled={loading} busy={saving} onPress={() => { void save(); }}>
        {t('server.save')}
      </Button>
    </ScrollView>
  );
}
