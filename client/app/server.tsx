import { useTheme } from 'expo-router';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput } from 'react-native';
import { getServerAddress, saveServerAddress } from '../server/address';
import { checkServerAddress, normalizeServerAddress } from '../server/connection';

type ErrorKey = 'invalidAddress' | 'unreachable' | 'loadError' | 'saveError';

export default function ServerScreen() {
  const { t } = useTranslation();
  const { colors } = useTheme();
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
      <Text role="heading" style={[styles.title, { color: colors.text }]}>{t('server.title')}</Text>
      <Text style={{ color: colors.text }}>{t('server.description')}</Text>
      <Text style={{ color: colors.text }} nativeID="server-address-label">{t('server.address')}</Text>
      <TextInput
        accessibilityLabel={t('server.address')}
        accessibilityLabelledBy="server-address-label"
        value={address}
        onChangeText={(value) => { setAddress(value); setError(null); setSaved(false); }}
        placeholder="http://192.168.1.10:8080"
        placeholderTextColor={colors.text}
        autoCapitalize="none"
        autoCorrect={false}
        keyboardType="url"
        returnKeyType="go"
        editable={!loading && !saving}
        onSubmitEditing={() => { void save(); }}
        style={[styles.input, { color: colors.text, borderColor: colors.border, backgroundColor: colors.card }]}
      />
      <Text style={{ color: colors.text }}>{t('server.hint')}</Text>
      {(loading || saving) && <ActivityIndicator color={colors.primary} accessibilityLabel={t(loading ? 'server.loading' : 'server.checking')} />}
      {error && <Text role="alert" accessibilityLiveRegion="assertive" style={{ color: colors.text }}>{t(`server.${error}`)}</Text>}
      {saved && <Text accessibilityLiveRegion="polite" style={{ color: colors.text }}>{t('server.saved')}</Text>}
      <Pressable
        role="button"
        disabled={loading || saving}
        accessibilityState={{ disabled: loading || saving, busy: saving }}
        onPress={() => { void save(); }}
        style={({ pressed }) => [styles.button, { borderColor: colors.primary, opacity: loading || saving || pressed ? 0.5 : 1 }]}
      >
        <Text style={{ color: colors.primary }}>{t('server.save')}</Text>
      </Pressable>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  content: { flexGrow: 1, padding: 24, gap: 16, width: '100%', maxWidth: 600, alignSelf: 'center' },
  title: { fontSize: 24, fontWeight: '700' },
  input: { borderWidth: 1, borderRadius: 8, minHeight: 48, padding: 12, fontSize: 16 },
  button: { borderWidth: 1, borderRadius: 8, minHeight: 48, alignItems: 'center', justifyContent: 'center', padding: 12 },
});
