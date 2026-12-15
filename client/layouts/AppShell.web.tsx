import { Link, useGlobalSearchParams, usePathname, useTheme } from 'expo-router';
import Home from 'lucide-react-native/icons/house';
import Workflow from 'lucide-react-native/icons/workflow';
import Plus from 'lucide-react-native/icons/plus';
import Plug from 'lucide-react-native/icons/plug';
import Server from 'lucide-react-native/icons/server';
import Download from 'lucide-react-native/icons/download';
import Menu from 'lucide-react-native/icons/menu';
import X from 'lucide-react-native/icons/x';
import { useState, type CSSProperties, type ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { useSession } from '../auth/useSession';
import LanguageSwitch from '../components/LanguageSwitch';
import ThemeSwitch from '../components/ThemeSwitch';
import LogoutButton from '../components/LogoutButton';
import IconButton from '../components/ui/IconButton';
import TextLink from '../components/ui/TextLink';
import Icon from '../components/ui/Icon';
import { uiColors } from '../theme';
import { cssVariables } from '../tokens';
import { fonts } from '../typography';
import './AppShell.css';

type Props = { children: ReactNode; enabled: boolean; onToggleTheme: () => void; themeReady: boolean };

const pages = [
  { href: '/', label: 'navigation.home', icon: Home },
  { href: '/workflows', label: 'workflows.title', icon: Workflow },
  { href: '/workflows/builder', label: 'builder.title', icon: Plus },
  { href: '/services', label: 'services.title', icon: Plug },
  { href: '/server', label: 'server.title', icon: Server },
] as const;

export default function AppShell({ children, enabled, onToggleTheme, themeReady }: Props) {
  const { t } = useTranslation();
  const theme = useTheme();
  const pathname = usePathname();
  // Editing a workflow (`/workflows/builder?id=`) belongs to My workflows, not to Create
  const { id } = useGlobalSearchParams();
  const editing = pathname === '/workflows/builder' && Boolean(id);
  const { state } = useSession();
  const [open, setOpen] = useState(false);
  if (!enabled) return children;
  const palette = theme.dark ? 'dark' : 'light';
  const style = {
    ...cssVariables,
    '--shell-bg': theme.colors.background,
    '--shell-panel': theme.colors.card,
    '--shell-text': theme.colors.text,
    '--shell-muted': uiColors[palette].muted,
    '--shell-border': theme.colors.border,
    '--shell-primary': theme.colors.primary,
    '--shell-font': fonts.regular,
    '--shell-bold': fonts.semibold,
  } as CSSProperties;

  return (
    <div className="app-shell" style={style}>
      <a className="shell-skip" href="#app-content">{t('navigation.skip')}</a>
      {open && <button className="shell-backdrop" onClick={() => setOpen(false)} aria-label={t('navigation.closeMenu')} />}
      <aside id="app-sidebar" className={`app-sidebar${open ? ' is-open' : ''}`}>
        <Link href="/" asChild>
          <a className="shell-brand" onClick={() => setOpen(false)}><span className="shell-brand-mark"><Icon as={Workflow} color="currentColor" /></span>AREA</a>
        </Link>
        <p className="shell-nav-label">{t('navigation.workspace')}</p>
        <nav className="shell-nav" aria-label={t('navigation.main')}>
          {pages.map((page) => {
            const active = page.href === '/workflows'
              ? pathname === page.href || editing || ['/workflows/runs', '/run'].includes(pathname)
              : pathname === page.href && !editing;
            return (
              <TextLink key={page.href} href={page.href} variant="navigation" icon={page.icon} active={active} onPress={() => setOpen(false)}>
                {t(page.label)}
              </TextLink>
            );
          })}
        </nav>
        <div className="shell-sidebar-bottom">
          <a className="shell-download" href="/apk/area.apk" download><Icon as={Download} color="currentColor" /><span>{t('navigation.android')}</span></a>
          {state.status === 'signedIn' && <div className="shell-account"><span>{t('navigation.account')}</span><strong title={state.user.email}>{state.user.email}</strong></div>}
        </div>
      </aside>
      <div className="app-workspace">
        <header className="shell-topbar">
          <div className="shell-menu">
            <IconButton icon={open ? X : Menu} label={t(open ? 'navigation.closeMenu' : 'navigation.openMenu')} expanded={open} controls="app-sidebar" onPress={() => setOpen(!open)} />
          </div>
          <span className="shell-topbar-label">{t('navigation.workspace')}</span>
          <div className="shell-toolbar">
            <ThemeSwitch onPress={onToggleTheme} disabled={!themeReady} />
            <LanguageSwitch />
            <div className="shell-logout"><LogoutButton /></div>
          </div>
        </header>
        <main className="app-content" id="app-content" tabIndex={-1}>{children}</main>
      </div>
    </div>
  );
}
