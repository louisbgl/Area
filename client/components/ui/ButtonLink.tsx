import { Link, useTheme, type Href } from 'expo-router';
import type { LucideIcon } from 'lucide-react-native';
import { useState } from 'react';
import { Pressable, StyleSheet, Text } from 'react-native';
import Icon from './Icon';
import { createStyles, type ButtonVariant } from './Button.styles';

type Props = { href: Href; children: string; variant?: ButtonVariant; icon?: LucideIcon };

/** A link that looks like a `Button`: a page's main action that opens another page. */
export default function ButtonLink({ href, children, variant = 'default', icon }: Props) {
  const styles = createStyles(useTheme(), variant);
  const [pressed, setPressed] = useState(false);
  return (
    <Link href={href} asChild>
      <Pressable
        role="link"
        onPressIn={() => setPressed(true)}
        onPressOut={() => setPressed(false)}
        style={StyleSheet.flatten([styles.button, pressed && styles.dimmed])}
      >
        {icon && <Icon as={icon} color={styles.text.color} />}
        <Text style={styles.text}>{children}</Text>
      </Pressable>
    </Link>
  );
}
