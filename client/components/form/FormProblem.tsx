import ApiErrorNotice from '../ApiErrorNotice';

/** What the server refused, translated from its `code`. Nothing when there is none. */
export default function FormProblem({ code }: { code: string | null }) {
  return code ? <ApiErrorNotice code={code} /> : null;
}
