import type { RefreshStore } from './session';

/** Web: the server keeps the refresh token in an httpOnly cookie. No script, ours included,
 * can read it, so there is nothing to store here (docs/API.md, "Tokens"). */
export const refreshStore: RefreshStore = {
  delivery: 'cookie',
  load: async () => null,
  save: async () => undefined,
};
