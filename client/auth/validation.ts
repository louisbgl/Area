// Same rules as the server (auth/schemas.py), to answer before the request.
// The server still decides.

export type FieldError = 'required' | 'invalidEmail' | 'passwordLength';

export const PASSWORD_MIN = 12;
export const PASSWORD_MAX = 128;

export function checkEmail(email: string): FieldError | null {
  if (!email.trim()) return 'required';
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim()) ? null : 'invalidEmail';
}

export function checkNewPassword(password: string): FieldError | null {
  if (!password) return 'required';
  return password.length < PASSWORD_MIN || password.length > PASSWORD_MAX ? 'passwordLength' : null;
}

/** Login doesn't repeat the length rule: a wrong password is just wrong. */
export function checkPassword(password: string): FieldError | null {
  return password ? null : 'required';
}
