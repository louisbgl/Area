import createClient from 'openapi-fetch';
import { getServerAddress } from '../server/address';
import type { paths } from './schema';

// Read storage before creating the client, including on the first call after restart.
export async function getApi() {
  return createClient<paths>({ baseUrl: await getServerAddress() });
}
