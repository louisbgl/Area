import { StyleSheet } from 'react-native';
import { space } from '../../tokens';

export const styles = StyleSheet.create({
  heading: { flexDirection: 'row', alignItems: 'flex-start', gap: space.lg },
  identity: { flex: 1, minWidth: 0, gap: space.sm },
  name: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  confirmation: { gap: space.md },
});
