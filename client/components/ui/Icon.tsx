import type { LucideIcon, LucideProps } from 'lucide-react-native';
import { icon } from '../../tokens';

type Props = { as: LucideIcon; color: LucideProps['color']; size?: keyof typeof icon.size };

/** A lucide icon at one of our sizes and stroke. Decorative: the control around it carries the label. */
export default function Icon({ as: Glyph, color, size = 'md' }: Props) {
  return <Glyph size={icon.size[size]} color={color} strokeWidth={icon.stroke} aria-hidden />;
}
