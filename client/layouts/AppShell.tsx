import type { ReactNode } from 'react';

type Props = { children: ReactNode; enabled: boolean; onToggleTheme: () => void; themeReady: boolean };

export default function AppShell({ children }: Props) {
  return children;
}
