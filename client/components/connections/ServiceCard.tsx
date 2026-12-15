import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { View } from 'react-native';
import type { components } from '../../api/schema';
import ServiceLogo from '../../workflows/ServiceLogo.web';
import MutedText from '../layout/MutedText';
import Badge from '../ui/Badge';
import Button from '../ui/Button';
import { Card, CardDescription, CardTitle } from '../ui/Card';
import { styles } from './ServiceCard.styles';

type Props = {
  service: components['schemas']['Service'];
  connection?: components['schemas']['Connection'];
  busy: boolean;
  disabled: boolean;
  onConnect: () => void;
  onDisconnect: () => void;
};

export default function ServiceCard({ service, connection, busy, disabled, onConnect, onDisconnect }: Props) {
  const { t } = useTranslation();
  const [confirming, setConfirming] = useState(false);
  const noAuth = service.auth === 'none';
  const ready = noAuth || !!connection;
  return (
    <Card>
      <View style={styles.heading}>
        <View style={styles.identity}>
          <View style={styles.name}>
            <ServiceLogo service={service.id} />
            <CardTitle>{service.name}</CardTitle>
          </View>
          {connection?.account && <MutedText>{connection.account}</MutedText>}
        </View>
        <Badge tone={ready ? 'success' : 'neutral'}>
          {t(noAuth ? 'services.noAuth' : connection ? 'services.connected' : 'services.disconnected')}
        </Badge>
      </View>
      <CardDescription>
        {t(`services.descriptions.${service.id}`, { defaultValue: service.description })}
      </CardDescription>
      {noAuth && <MutedText>{t('services.noAuthHint')}</MutedText>}
      {connection && !noAuth && (
        confirming ? (
          <View style={styles.confirmation}>
            <MutedText>{t('services.disconnectWarning', { service: service.name })}</MutedText>
            <View style={styles.footer}>
              <Button variant="outline" disabled={disabled} onPress={() => setConfirming(false)}>
                {t('services.cancel')}
              </Button>
              <Button disabled={disabled} onPress={() => { setConfirming(false); onDisconnect(); }}>
                {t('services.confirmDisconnect')}
              </Button>
            </View>
          </View>
        ) : (
          <View style={styles.footer}>
            <Button variant="outline" busy={busy} disabled={disabled} onPress={() => setConfirming(true)}>
              {t(busy ? 'services.disconnecting' : 'services.disconnect')}
            </Button>
          </View>
        )
      )}
      {!ready && (
        <View style={styles.footer}>
          <Button busy={busy} disabled={disabled} onPress={onConnect}>
            {t(busy ? 'services.connecting' : 'services.connect')}
          </Button>
        </View>
      )}
    </Card>
  );
}
