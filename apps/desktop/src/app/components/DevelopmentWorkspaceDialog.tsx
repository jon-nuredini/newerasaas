import { useEffect, useRef, useState } from 'react';
import { CloseIcon } from '../icons';
import {
  activateDevelopmentEvaluation,
  listDevelopmentEvaluationScenarios,
} from '../workspaceApi';
import type { DevelopmentEvaluationScenario, PreparedDevelopmentEvaluation } from '../workspaceApi';
import type { EvaluationLifecycleEvidence } from '../workspaceApi';
import { WorkspacePanel } from './WorkspacePanel';

export function DevelopmentWorkspaceDialog({
  organizationId,
  organizationName,
  onBack,
  onCloseComplete,
  onStageEvaluation,
  latestLifecycle,
}: {
  organizationId: string;
  organizationName: string;
  onBack: () => void;
  onCloseComplete: () => void;
  onStageEvaluation: (evaluation: PreparedDevelopmentEvaluation) => void;
  latestLifecycle: EvaluationLifecycleEvidence | null;
}) {
  const [closing, setClosing] = useState(false);
  const closingRef = useRef(false);
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const closeCallbackRef = useRef(onCloseComplete);
  const closeTimerRef = useRef<number | undefined>(undefined);

  useEffect(() => {
    closeCallbackRef.current = onCloseComplete;
  }, [onCloseComplete]);

  useEffect(() => {
    closeButtonRef.current?.focus();

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        event.preventDefault();
        beginClose();
        return;
      }

      if (event.key !== 'Tab') return;
      const dialog = document.querySelector<HTMLElement>('[role="dialog"]');
      if (!dialog) return;
      const focusable = Array.from(
        dialog.querySelectorAll<HTMLElement>(
          'button:not([disabled]), input:not([disabled]), textarea:not([disabled]), select:not([disabled]), a[href], [tabindex]:not([tabindex="-1"])',
        ),
      );
      if (focusable.length === 0) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, []);

  useEffect(
    () => () => {
      window.clearTimeout(closeTimerRef.current);
    },
    [],
  );

  function beginClose() {
    if (closingRef.current) return;
    closingRef.current = true;
    setClosing(true);
    closeTimerRef.current = window.setTimeout(() => closeCallbackRef.current(), 210);
  }

  return (
    <div
      className="settings-layer"
      onPointerDown={(event) => {
        if (event.target === event.currentTarget) beginClose();
      }}
    >
      <section
        className={
          'settings-dialog settings-dialog--development material-elevated'
          + (closing ? ' settings-dialog--closing' : '')
        }
        role="dialog"
        aria-modal="true"
        aria-labelledby="development-workspace-title"
      >
        <div className="settings-header">
          <h2 id="development-workspace-title">Development workspace</h2>
          <button
            ref={closeButtonRef}
            className="icon-button settings-close"
            type="button"
            onClick={beginClose}
            aria-label="Close validation workspace"
            title="Close"
          >
            <CloseIcon className="icon" />
          </button>
        </div>
        <div className="settings-development-workspace">
          <button className="settings-development-back" type="button" onClick={onBack}>
            Back to settings
          </button>
          <div className="settings-development-panel">
            <NativeEvaluationControls
              organizationId={organizationId}
              onStageEvaluation={onStageEvaluation}
              latestLifecycle={latestLifecycle}
            />
            <WorkspacePanel
              key={organizationId}
              organizationId={organizationId}
              organizationName={organizationName}
            />
          </div>
        </div>
      </section>
    </div>
  );
}

function NativeEvaluationControls({
  organizationId,
  onStageEvaluation,
  latestLifecycle,
}: {
  organizationId: string;
  onStageEvaluation: (evaluation: PreparedDevelopmentEvaluation) => void;
  latestLifecycle: EvaluationLifecycleEvidence | null;
}) {
  const [scenarios, setScenarios] = useState<DevelopmentEvaluationScenario[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeScenario, setActiveScenario] = useState<string | null>(null);
  const [message, setMessage] = useState('');
  const requestGeneration = useRef(0);

  useEffect(() => {
    const generation = ++requestGeneration.current;
    let active = true;
    setLoading(true);
    setMessage('');
    listDevelopmentEvaluationScenarios().then((result) => {
      if (active && generation === requestGeneration.current) setScenarios(result);
    }).catch(() => {
      if (active && generation === requestGeneration.current) {
        setScenarios([]);
        setMessage('Controlled evaluation is unavailable in this development backend.');
      }
    }).finally(() => {
      if (active && generation === requestGeneration.current) setLoading(false);
    });
    return () => {
      active = false;
      requestGeneration.current += 1;
    };
  }, []);

  async function activate(scenarioId: string) {
    if (activeScenario) return;
    setActiveScenario(scenarioId);
    setMessage('Preparing the server-approved scenario…');
    try {
      const prepared = await activateDevelopmentEvaluation(organizationId, scenarioId);
      onStageEvaluation(prepared);
    } catch {
      setMessage('The scenario could not be authorized for this workspace.');
    } finally {
      setActiveScenario(null);
    }
  }

  return (
    <section className="workspace-panel" aria-label="Controlled intelligence evaluation">
      <header className="workspace-panel__header">
        <div>
          <p className="workspace-panel__eyebrow">Development</p>
          <h2>Controlled evaluation</h2>
        </div>
      </header>
      {loading ? <p className="workspace-state" role="status">Loading server-approved scenarios…</p> : null}
      {!loading && scenarios.length === 0 && !message ? (
        <p className="workspace-state">No evaluation scenarios are enabled by the backend.</p>
      ) : null}
      {scenarios.map((scenario) => (
        <div className="workspace-entitlement" key={scenario.scenario_id}>
          <span>{scenario.scenario_id} · {scenario.domain}</span>
          <button
            type="button"
            disabled={Boolean(activeScenario)}
            onClick={() => void activate(scenario.scenario_id)}
          >
            {activeScenario === scenario.scenario_id ? 'Preparing…' : 'Use in composer'}
          </button>
        </div>
      ))}
      {message && <p className="workspace-feedback" role="status">{message}</p>}
      <p className="workspace-state">The backend selects the prompt and expected checks. Cloud routing requires explicit enablement in the composer.</p>
      {latestLifecycle && latestLifecycle.accounting.available && (
        <section aria-label="Latest evaluation lifecycle">
          <h3>Latest run evidence</h3>
          <p>Run {latestLifecycle.run_id.slice(0, 8)} · correlation {latestLifecycle.correlation_id.slice(0, 8)}</p>
          <p>{latestLifecycle.scenario_id} · {latestLifecycle.status} · {latestLifecycle.accounting.reservations.length} request reservations</p>
          <p>
            Local cancellation: {latestLifecycle.local_cancellation_requested ? 'requested' : 'not requested'} ·
            backend cleanup: {latestLifecycle.backend_cleanup_completed ? 'complete' : 'incomplete'} ·
            business state: {latestLifecycle.business_state_unchanged ? 'unchanged' : 'unverified'}
          </p>
          {latestLifecycle.accounting.reservations.map((reservation) => (
            <p key={reservation.reservation_id}>
              {reservation.provider_id} · {reservation.model_id} · dispatch {reservation.dispatch_initiated ? 'initiated' : 'not initiated'} ·
              outcome {reservation.terminal_outcome ?? 'pending'} · usage {reservation.provider_input_tokens_reported === null ? 'unavailable' : 'reported'}
            </p>
          ))}
          <p role="status">
            Recovery eligibility: {latestLifecycle.recovery_eligible ? 'eligible for separately authorized recovery' : 'blocked'}
            {!latestLifecycle.recovery_eligible && latestLifecycle.recovery_blockers.length > 0
              ? ` (${latestLifecycle.recovery_blockers.join(', ')})`
              : ''}
          </p>
        </section>
      )}
    </section>
  );
}
