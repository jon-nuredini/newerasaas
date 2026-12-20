import { useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import {
  checkOptionalEntitlement,
  createWorkspaceRecord,
  listWorkspaceRecords,
  loadWorkspaceContext,
  userFacingFailure,
} from '../workspaceApi';
import type { WorkspaceContext, WorkspaceRecord } from '../workspaceApi';

type LoadState = 'loading' | 'ready' | 'failed';

export function WorkspacePanel({
  organizationId,
  organizationName,
}: {
  organizationId: string;
  organizationName: string;
}) {
  const [loadState, setLoadState] = useState<LoadState>('loading');
  const [context, setContext] = useState<WorkspaceContext | null>(null);
  const [records, setRecords] = useState<WorkspaceRecord[]>([]);
  const [value, setValue] = useState('');
  const [saving, setSaving] = useState(false);
  const [checkingEntitlement, setCheckingEntitlement] = useState(false);
  const [feedback, setFeedback] = useState('');
  const activeRequest = useRef(0);

  useEffect(() => {
    const request = ++activeRequest.current;
    let active = true;
    setLoadState('loading');
    setContext(null);
    setRecords([]);
    setFeedback('');

    Promise.all([
      loadWorkspaceContext(organizationId),
      listWorkspaceRecords(organizationId),
    ]).then(([nextContext, nextRecords]) => {
      if (!active || request !== activeRequest.current) return;
      if (nextContext.organization_id !== organizationId) {
        throw new Error('Workspace response did not match the requested context.');
      }
      setContext(nextContext);
      setRecords(nextRecords);
      setLoadState('ready');
    }).catch((error: unknown) => {
      if (!active || request !== activeRequest.current) return;
      setContext(null);
      setRecords([]);
      setLoadState('failed');
      setFeedback(formatFailure(error));
    });

    return () => {
      active = false;
      activeRequest.current += 1;
    };
  }, [organizationId]);

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const requestedValue = value.trim();
    if (!requestedValue || saving) return;
    setSaving(true);
    setFeedback('');
    try {
      const record = await createWorkspaceRecord(organizationId, requestedValue);
      setRecords((current) => [record, ...current]);
      setValue('');
      setFeedback('Record saved to this workspace.');
    } catch (error) {
      setFeedback(formatFailure(error));
    } finally {
      setSaving(false);
    }
  }

  async function handleEntitlementCheck() {
    setCheckingEntitlement(true);
    setFeedback('');
    try {
      await checkOptionalEntitlement(organizationId);
      setFeedback('This capability is available for this workspace.');
    } catch (error) {
      setFeedback(formatFailure(error));
    } finally {
      setCheckingEntitlement(false);
    }
  }

  return (
    <section className="workspace-panel" aria-label={`${organizationName} workspace`}>
      <header className="workspace-panel__header">
        <div>
          <p className="workspace-panel__eyebrow">Organization workspace</p>
          <h2>Recent work</h2>
        </div>
        {context && (
          <span className="workspace-role" aria-label={`Verified role: ${context.role}`}>
            {context.role}
          </span>
        )}
      </header>

      {loadState === 'loading' && (
        <p className="workspace-state" role="status">Resolving workspace access…</p>
      )}
      {loadState === 'failed' && (
        <p className="workspace-state workspace-state--error" role="alert">{feedback}</p>
      )}
      {loadState === 'ready' && (
        <>
          <ul className="workspace-records" aria-label="Workspace records">
            {records.length === 0 ? (
              <li className="workspace-records__empty">Nothing here yet.</li>
            ) : records.map((record) => (
              <li className="workspace-record" key={record.id}>
                <span>{record.value}</span>
                <span className="workspace-record__reference" aria-label="Synthetic record identifier">
                  {record.id.slice(0, 8)}
                </span>
              </li>
            ))}
          </ul>

          <div className="workspace-entitlement">
            <span>Optional capability</span>
            <button type="button" disabled={checkingEntitlement} onClick={handleEntitlementCheck}>
              {checkingEntitlement ? 'Checking…' : 'Check access'}
            </button>
          </div>

          <form className="workspace-create" onSubmit={handleCreate}>
            <label className="workspace-create__label" htmlFor="workspace-record-value">
              Add a synthetic record
            </label>
            <div className="workspace-create__row">
              <input
                id="workspace-record-value"
                aria-label="New record"
                value={value}
                maxLength={200}
                onChange={(event) => setValue(event.currentTarget.value)}
                placeholder="Capture a small piece of work"
                disabled={saving}
              />
              <button type="submit" disabled={saving || !value.trim()}>
                {saving ? 'Saving…' : 'Add record'}
              </button>
            </div>
            {feedback && <p className="workspace-feedback" role="status">{feedback}</p>}
          </form>
        </>
      )}
    </section>
  );
}

function formatFailure(error: unknown) {
  const failure = error as { correlation_id?: unknown } | undefined;
  const correlationId = typeof failure?.correlation_id === 'string'
    && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(failure.correlation_id)
    ? failure.correlation_id.slice(0, 8)
    : undefined;
  return correlationId
    ? `${userFacingFailure(error)} Reference ${correlationId}.`
    : userFacingFailure(error);
}
