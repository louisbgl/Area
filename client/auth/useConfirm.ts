import { useEffect, useRef, useState } from 'react';
import { getApi } from '../api/client';
import { getErrorCode } from '../api/errors';

export type ConfirmState =
  | { status: 'confirming' }
  | { status: 'confirmed' }
  | { status: 'failed'; code: string };

/** Confirms the account as soon as the page opens, with the token from the email link. */
export function useConfirm(token: string | undefined): ConfirmState {
  const [state, setState] = useState<ConfirmState>(
    token ? { status: 'confirming' } : { status: 'failed', code: 'invalid_token' },
  );
  // Tokens are single use: React may run this effect twice in development,
  // and the second call would show "expired" to someone who just confirmed
  const sent = useRef(false);

  useEffect(() => {
    if (sent.current || !token) return;
    sent.current = true;
    getApi()
      .then((api) => api.POST('/auth/confirm', { body: { token } }))
      .then(({ error }) => {
        if (error) throw error;
        setState({ status: 'confirmed' });
      })
      .catch((error: unknown) => setState({ status: 'failed', code: getErrorCode(error) }));
  }, [token]);

  return state;
}
