export function getErrorCode(error: unknown): string {
  // What fetch throws when the server can't be reached
  if (error instanceof TypeError) return 'network_error';
  if (error && typeof error === 'object' && 'code' in error && typeof error.code === 'string') {
    return error.code;
  }
  return 'unknown';
}
