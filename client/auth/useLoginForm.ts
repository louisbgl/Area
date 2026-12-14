import { useState } from 'react';
import { getErrorCode } from '../api/errors';
import { useSession } from './useSession';
import { checkEmail, checkPassword, type FieldError } from './validation';

type Errors = { email?: FieldError | null; password?: FieldError | null };

/** The login form's state. On success the session changes and the router leaves the page. */
export function useLoginForm() {
  const { login } = useSession();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [errors, setErrors] = useState<Errors>({});
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit() {
    if (busy) return;
    const found = { email: checkEmail(email), password: checkPassword(password) };
    setErrors(found);
    setProblem(null);
    if (found.email || found.password) return;
    setBusy(true);
    try {
      await login(email.trim(), password);
    } catch (error) {
      setProblem(getErrorCode(error));
    } finally {
      setBusy(false);
    }
  }

  return { email, setEmail, password, setPassword, errors, problem, busy, submit };
}
