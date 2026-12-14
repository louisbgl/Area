import { useTheme } from 'expo-router';
import type { ReactNode } from 'react';
import { Text, View } from 'react-native';
import { createStyles } from './Card.styles';

// shadcn's Card, split the same way: a card is a header, a content and a footer.

type Children = { children: ReactNode };

function useStyles() {
  return createStyles(useTheme());
}

export function Card({ children }: Children) {
  return <View style={useStyles().card}>{children}</View>;
}

export function CardHeader({ children }: Children) {
  return <View style={useStyles().header}>{children}</View>;
}

export function CardTitle({ children }: { children: string }) {
  return <Text role="heading" style={useStyles().title}>{children}</Text>;
}

export function CardDescription({ children }: { children: string }) {
  return <Text style={useStyles().description}>{children}</Text>;
}

export function CardContent({ children }: Children) {
  return <View style={useStyles().content}>{children}</View>;
}

export function CardFooter({ children }: Children) {
  return <View style={useStyles().footer}>{children}</View>;
}
