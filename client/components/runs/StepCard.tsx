import { useTranslation } from 'react-i18next';
import type { components } from '../../api/schema';
import type { NodeKind } from '../../runs/nodes';
import { useNodeName } from '../../workflows/useNodeName';
import { Card, CardContent, CardHeader, CardTitle } from '../ui/Card';
import ErrorText from './ErrorText';
import KeyValueList from './KeyValueList';
import RunStatusBadge from './RunStatusBadge';

type Props = { step: components['schemas']['Step']; kind: NodeKind | undefined };

/** What one step did (the trigger is the first): its status, then its output or its error. */
export default function StepCard({ step, kind }: Props) {
  const { t } = useTranslation();
  const nodeName = useNodeName();
  const title = !kind ? step.node_id
    : kind.role === 'condition' ? t('runs.condition')
      : kind.role === 'trigger' ? t('runs.triggerStep', { name: nodeName(kind.type) })
        : nodeName(kind.type);
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <RunStatusBadge status={step.status} />
      </CardHeader>
      <CardContent>
        {step.error ? <ErrorText>{step.error}</ErrorText> : <KeyValueList values={step.output} />}
      </CardContent>
    </Card>
  );
}
