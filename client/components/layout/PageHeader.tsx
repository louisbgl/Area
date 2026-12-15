import { useTheme, type Href } from 'expo-router';
import type { ReactNode } from 'react';
import { Platform, Text, View } from 'react-native';
import BackButton from './BackButton';
import { createStyles } from './PageHeader.styles';

type Props = {
  title: string;
  /** Parent page of a nested page. The web has no navigation header, so the back button lives here. */
  back?: Href;
  children?: ReactNode;
};

/** The page title, and its actions on the right (they go under it on a narrow screen). */
export default function PageHeader({ title, back, children }: Props) {
  const styles = createStyles(useTheme());
  return (
    <View style={styles.header}>
      <View style={styles.heading}>
        {back && Platform.OS === 'web' && <BackButton fallback={back} />}
        <Text role="heading" style={styles.title}>{title}</Text>
      </View>
      <View style={styles.actions}>{children}</View>
    </View>
  );
}
