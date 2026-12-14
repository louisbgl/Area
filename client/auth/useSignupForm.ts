import { router } from 'expo-router';
import { useState } from 'react';
import { getApi } from '../api/client';
import { getErrorCode } from '../api/errors';
import { checkEmail, checkNewPassword, type FieldError } from './validation';

type Errors = { email?: FieldError | null; password?: FieldError | null };

/** The sign-up form's state. On success, the "check your email" page. */
export function useSignupForm() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [errors, setErrors] = useState<Errors>({});
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit() {
    if (busy) return;
    const found = { email: checkEmail(email), password: checkNewPassword(password) };
    setErrors(found);
    setProblem(null);
    if (found.email || found.password) return;
    setBusy(true);
    try {
      const { error } = await (await getApi()).POST('/auth/register', {
        body: { email: email.trim(), password },
      });
      if (error) throw error;
      router.replace('/signup-sent');
    } catch (error) {
      setProblem(getErrorCode(error));
    } finally {
      setBusy(false);
    }
  }

  return { email, setEmail, password, setPassword, errors, problem, busy, submit };
}
