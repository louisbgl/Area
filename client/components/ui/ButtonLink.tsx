import { Link, useTheme, type Href } from 'expo-router';
import type { LucideIcon } from 'lucide-react-native';
import { Pressable, Text } from 'react-native';
import Icon from './Icon';
import { createStyles, type ButtonVariant } from './Button.styles';

type Props = { href: Href; children: string; variant?: ButtonVariant; icon?: LucideIcon };

/** A link that looks like a `Button`: a page's main action that opens another page. */
export default function ButtonLink({ href, children, variant = 'default', icon }: Props) {
  const styles = createStyles(useTheme(), variant);
  return (
    <Link href={href} asChild>
      <Pressable role="link" style={({ pressed }) => [styles.button, pressed && styles.dimmed]}>
        {icon && <Icon as={icon} color={styles.text.color} />}
        <Text style={styles.text}>{children}</Text>
      </Pressable>
    </Link>
  );
}
