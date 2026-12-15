import { Link, useTheme, type Href } from 'expo-router';
import type { LucideIcon } from 'lucide-react-native';
import { useState } from 'react';
import { Pressable, StyleSheet, Text } from 'react-native';
import Icon from './Icon';
import { createStyles } from './TextLink.styles';

type Props = {
  href: Href;
  children: string;
  variant?: 'text' | 'navigation';
  icon?: LucideIcon;
  active?: boolean;
  onPress?: () => void;
};

/** A real link on web, with an optional navigation style and active-page indicator. */
export default function TextLink({ href, children, variant = 'text', icon, active = false, onPress }: Props) {
  const styles = createStyles(useTheme(), active);
  const [hovered, setHovered] = useState(false);
  if (variant === 'text') return <Link href={href} style={styles.link} onPress={onPress}>{children}</Link>;
  return (
    <Link href={href} asChild>
      <Pressable
        role="link"
        aria-current={active ? 'page' : undefined}
        onPress={onPress}
        onHoverIn={() => setHovered(true)}
        onHoverOut={() => setHovered(false)}
        style={StyleSheet.flatten([styles.navigation, hovered && !active && styles.hovered])}
      >
        {icon && <Icon as={icon} color={styles.navigationText.color} />}
        <Text style={styles.navigationText}>{children}</Text>
      </Pressable>
    </Link>
  );
}
