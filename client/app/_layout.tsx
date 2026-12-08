import { Stack } from 'expo-router';

export default function RootLayout() {
  return (
    <Stack>
      <Stack.Screen name="index" options={{ title: 'AREA' }} />
      <Stack.Screen name="+not-found" options={{ title: 'Page introuvable' }} />
    </Stack>
  );
}
