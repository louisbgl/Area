import { useTranslation } from 'react-i18next';
import { Linking, Platform } from 'react-native';
import Button from './ui/Button';

/** Built by the `mobile` service and served next to the web client (docs/MOBILE.md). */
const APK_URL = '/apk/area.apk';

/** Web only: on the phone, the app is already installed. */
export default function ApkLink() {
  const { t } = useTranslation();
  if (Platform.OS !== 'web') return null;
  return (
    <Button variant="link" onPress={() => Linking.openURL(APK_URL)}>
      {t('home.downloadApk')}
    </Button>
  );
}
