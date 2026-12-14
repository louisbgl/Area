import { useTheme } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { Text, View } from 'react-native';
import TextLink from '../components/ui/TextLink';
import { createStyles } from './HomeScreen.styles';

export default function WorkflowBuilderScreen() {
  const { t } = useTranslation();
  const { colors } = useTheme();
  const styles = createStyles(colors);
  return <View style={styles.container}>
    <Text role="heading" style={styles.title}>{t('builder.title')}</Text>
    <Text style={styles.body}>{t('builder.webOnly')}</Text>
    <TextLink href="/">{t('notFound.backHome')}</TextLink>
  </View>;
}
