import { StyleSheet } from 'react-native';
import { space } from '../../tokens';

export const styles = StyleSheet.create({
  heading: { flexDirection: 'row', alignItems: 'flex-start', gap: space.lg },
  identity: { flex: 1, minWidth: 0, gap: space.sm },
  name: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  footer: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'flex-start', gap: space.sm },
  confirmation: { gap: space.md },
});
