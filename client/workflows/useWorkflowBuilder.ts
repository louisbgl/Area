import { useCallback, useEffect, useRef, useState } from 'react';
import { getApi } from '../api/client';
import { BuilderApiError, loadBuilderData, saveWorkflow } from './api';
import { createWorkflowDraft, validateWorkflowStructure } from './model';
import type { BuilderFieldError, WorkflowDocument } from './model';

type Api = Awaited<ReturnType<typeof getApi>>;
type BuilderData = Awaited<ReturnType<typeof loadBuilderData>>;

export function useWorkflowBuilder(workflowId?: string) {
  const [api, setApi] = useState<Api | null>(null);
  const [document, setDocument] = useState(createWorkflowDraft);
  const [baseline, setBaseline] = useState(() => JSON.stringify(createWorkflowDraft()));
  const [data, setData] = useState<BuilderData | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadedKey, setLoadedKey] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [fields, setFields] = useState<BuilderFieldError[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [revision, setRevision] = useState(0);
  const loadedId = useRef<string | null>(null);
  const currentId = useRef(workflowId);
  const inFlight = useRef(false);
  const reload = useCallback(() => {
    setLoading(true);
    setError(null);
    setRevision(value => value + 1);
  }, []);
  const key = workflowId ?? 'new';

  useEffect(() => {
    const controller = new AbortController();
    getApi().then(client => {
      if (controller.signal.aborted) return;
      setApi(client);
      return loadBuilderData(client, workflowId, controller.signal);
    }).then(result => {
      if (controller.signal.aborted || !result) return;
      setData(result);
      setLoadedKey(key);
      setError(null);
      if (loadedId.current !== key) {
        const draft = createWorkflowDraft(result.workflow ?? undefined);
        setDocument(draft);
        setBaseline(JSON.stringify(draft));
        loadedId.current = key;
        currentId.current = workflowId;
        setFields([]);
        setSaved(false);
      }
    }).catch(failure => {
      if (controller.signal.aborted) return;
      setData(null);
      setLoadedKey(key);
      setError(failure instanceof BuilderApiError ? failure.code : 'network_error');
    }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [workflowId, revision, key]);

  function change(next: WorkflowDocument) {
    if (inFlight.current) return;
    setDocument(next);
    setFields([]);
    setError(null);
    setSaved(false);
  }

  async function save() {
    if (!api || inFlight.current || loading) return;
    const errors = validateWorkflowStructure(document);
    setFields(errors);
    setError(null);
    if (errors.length) return;
    inFlight.current = true;
    setSaving(true);
    setSaved(false);
    try {
      const result = await saveWorkflow(api, createWorkflowDraft(document), currentId.current);
      const draft = createWorkflowDraft(result);
      currentId.current = result.id;
      loadedId.current = result.id;
      setLoadedKey(result.id);
      setDocument(draft);
      setBaseline(JSON.stringify(draft));
      setSaved(true);
      return result.id;
    } catch (failure) {
      if (failure instanceof BuilderApiError) {
        setFields(failure.fields);
        setError(failure.code);
      } else setError('network_error');
    } finally { inFlight.current = false; setSaving(false); }
  }

  return {
    document, data: loadedKey === key ? data : null,
    loading: loading || Boolean(api && loadedKey !== key),
    saving, saved, fields, error,
    dirty: JSON.stringify(document) !== baseline, change, save, reload,
  };
}
