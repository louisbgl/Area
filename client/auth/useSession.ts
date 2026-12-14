import { use } from 'react';
import { SessionContext } from './SessionContext';

export function useSession() {
  const value = use(SessionContext);
  if (!value) throw new Error('useSession needs a SessionProvider above it');
  return value;
}
