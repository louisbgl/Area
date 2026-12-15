import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { getApi } from '../api/client';
import { session } from './currentSession';
import { SessionContext, type SessionState } from './SessionContext';

/** Who is logged in, for the whole app. On launch, a refresh tells if a session survived. */
export default function SessionProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<SessionState>({ status: 'loading' });

  const loadUser = useCallback(async () => {
    const { data, error } = await (await getApi()).GET('/me');
    if (error) throw error;
    setState({ status: 'signedIn', user: data });
  }, []);

  useEffect(() => session.onSignedOut(() => setState({ status: 'signedOut' })), []);

  useEffect(() => {
    session.refresh()
      .then((restored) => (restored ? loadUser() : setState({ status: 'signedOut' })))
      .catch(() => setState({ status: 'signedOut' }));
  }, [loadUser]);

  const value = useMemo(() => ({
    state,
    login: async (email: string, password: string) => {
      await session.login(email, password);
      await loadUser();
    },
    logout: () => session.logout(),
  }), [state, loadUser]);

  return <SessionContext value={value}>{children}</SessionContext>;
}
