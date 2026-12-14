/** openapi-fetch returns `{ data }` or `{ error }`: this throws the error, so `getErrorCode` reads its `code`. */
export function unwrap<T>(result: { data?: T; error?: unknown }): T {
  if (result.error !== undefined) throw result.error;
  return result.data as T;
}
