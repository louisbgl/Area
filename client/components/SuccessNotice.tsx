import { useTheme } from 'expo-router';
import CircleCheck from 'lucide-react-native/icons/circle-check';
import { Text, View } from 'react-native';
import { createStyles } from './ApiErrorNotice.styles';
import Icon from './ui/Icon';

/** Something worked: the error notice's shape, in the success colors. */
export default function SuccessNotice({ message }: { message: string }) {
  const styles = createStyles(useTheme(), 'success');
  return (
    <View role="status" accessibilityLiveRegion="polite" style={styles.notice}>
      <Icon as={CircleCheck} color={styles.icon.color} />
      <View style={styles.content}>
        <Text style={styles.title}>{message}</Text>
      </View>
    </View>
  );
}
