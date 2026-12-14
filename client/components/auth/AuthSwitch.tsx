import type { Href } from 'expo-router';
import { useTheme } from 'expo-router';
import { Text } from 'react-native';
import { CardFooter } from '../ui/Card';
import TextLink from '../ui/TextLink';
import { createStyles } from './AuthSwitch.styles';

type Props = { question: string; action: string; href: Href };

/** "No account? Sign up", and the other way around. */
export default function AuthSwitch({ question, action, href }: Props) {
  const styles = createStyles(useTheme());
  return (
    <CardFooter>
      <Text style={styles.question}>{question}</Text>
      <TextLink href={href}>{action}</TextLink>
    </CardFooter>
  );
}
