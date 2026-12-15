import type { Tone } from '../theme';

export type Status = 'pending' | 'running' | 'succeeded' | 'failed' | 'skipped';

/** The badge color of a run or step status. */
export function statusTone(status: Status): Tone {
  if (status === 'succeeded') return 'success';
  if (status === 'failed') return 'danger';
  if (status === 'running') return 'info';
  return 'neutral';
}
