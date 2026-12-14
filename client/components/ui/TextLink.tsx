import { Link, useTheme, type Href } from 'expo-router';
import { createStyles } from './TextLink.styles';

type Props = { href: Href; children: string };

/** A link inside text: a real `<a>` on web, a navigation on mobile. */
export default function TextLink({ href, children }: Props) {
  const styles = createStyles(useTheme());
  return <Link href={href} style={styles.link}>{children}</Link>;
}
