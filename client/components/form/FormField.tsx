import { useId, type ReactElement } from 'react';
import { View } from 'react-native';
import type { FieldError } from '../../auth/validation';
import Label from '../ui/Label';
import FieldMessage from './FieldMessage';
import { styles } from './FormField.styles';

type Props = {
  label: string;
  error: FieldError | null | undefined;
  /** The input. It gets its accessible name from `label`. */
  children: (labelId: string) => ReactElement;
};

/** A label, its input, and the input's error under it. */
export default function FormField({ label, error, children }: Props) {
  const labelId = useId();
  return (
    <View style={styles.field}>
      <Label nativeID={labelId}>{label}</Label>
      {children(labelId)}
      {error && <FieldMessage error={error} />}
    </View>
  );
}
