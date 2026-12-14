import { getServerAddress } from '../server/address';
import { refreshStore } from './refreshStore';
import { createSession } from './session';

/** The app's only session: the access token must live in one place, in memory. */
export const session = createSession(refreshStore, getServerAddress);
