import { useEffect, useRef, useState } from 'react';
import { CloseIcon } from '../icons';
import {
  activateDevelopmentEvaluation,
  getQualitativeAssessmentCase,
  listDevelopmentEvaluationScenarios,
  listExecutionEvidence,
  submitQualitativeAssessment,
} from '../workspaceApi';
import type {
  DevelopmentEvaluationScenario,
  PreparedDevelopmentEvaluation,
  QualitativeAssessmentCase,
  QualitativeAssessmentSubmission,
  ExecutionEvidenceBundleSummary,
} from '../workspaceApi';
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
  const [bundles, setBundles] = useState<ExecutionEvidenceBundleSummary[]>([]);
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

  useEffect(() => {
    let active = true;
    listExecutionEvidence(organizationId).then((result) => {
      if (active) setBundles(result);
    }).catch(() => {
      if (active) setBundles([]);
    });
    return () => { active = false; };
  }, [organizationId, latestLifecycle?.run_id, latestLifecycle?.correlation_id]);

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
          <p>Run {latestLifecycle.run_id} · correlation {latestLifecycle.correlation_id}</p>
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
      <section aria-label="Persisted execution evidence">
        <h3>Execution evidence bundles</h3>
        {bundles.length === 0 ? <p className="workspace-state">No persisted evaluation bundles are available for this workspace.</p> : null}
        {bundles.map((bundle) => (
          <details className="workspace-entitlement" key={bundle.bundle_id}>
            <summary>
              {bundle.scenario_id ?? 'Unbound request'} · {bundle.final_disposition} · {bundle.last_verified_boundary}
            </summary>
            <p>Native request {bundle.native_request_id}</p>
            <p>Run {bundle.run_id ?? 'not reached'} · correlation {bundle.correlation_id ?? 'not reached'}</p>
            <p>{bundle.provider_id ?? 'provider not reached'} · {bundle.model_id ?? 'model not reached'} · native {bundle.native_transport_outcome}</p>
            <p>Source {bundle.source_revision ?? 'unavailable'}{bundle.source_dirty === true ? ' (working tree dirty)' : ''}</p>
            <p>
              Business state ({bundle.state_scope ?? 'scope unavailable'}) {bundle.state_digest_before && bundle.state_digest_after
                ? bundle.state_digest_before === bundle.state_digest_after ? 'unchanged' : 'changed'
                : 'unverified'} · receipt {bundle.receipt_available ? 'retained in protected artifact' : 'unavailable'}
            </p>
            <p>
              State records {bundle.state_record_count_before ?? 'unavailable'} → {bundle.state_record_count_after ?? 'unavailable'} ·
              request reservations {bundle.request_reservations.length}
            </p>
            {bundle.accounting_before && bundle.accounting_after ? (
              <p>
                Accounting totals before/after: {bundle.accounting_before.requests_reserved ?? 'n/a'}/
                {bundle.accounting_after.requests_reserved ?? 'n/a'} requests · {bundle.accounting_before.estimated_cost_nano_usd ?? 'n/a'}/
                {bundle.accounting_after.estimated_cost_nano_usd ?? 'n/a'} nano-USD
              </p>
            ) : <p>Accounting snapshots unavailable</p>}
            <p>Native event sequence: {bundle.native_event_kinds.join(' → ') || 'none observed'}</p>
            {bundle.local_cancellation_requested || bundle.backend_cleanup_completed ? (
              <p>Cancellation requested {bundle.local_cancellation_requested ? 'yes' : 'no'} · backend cleanup {bundle.backend_cleanup_completed ? 'complete' : 'incomplete'}</p>
            ) : null}
            {bundle.assessment ? <p>Assessment: {bundle.assessment.assessment_method} · rubric {bundle.assessment.rubric_id}@{bundle.assessment.rubric_version}</p> : null}
            {bundle.deterministic_result?.missing_evidence?.length
              ? <p>Missing evidence: {bundle.deterministic_result.missing_evidence.join(', ')}</p> : null}
            {bundle.final_disposition === 'assessment_pending' && bundle.run_id && bundle.correlation_id ? (
              <QualitativeAssessmentPanel
                scenarioId={bundle.scenario_id ?? 'Assessment'}
                runId={bundle.run_id}
                correlationId={bundle.correlation_id}
                organizationId={organizationId}
              />
            ) : null}
          </details>
        ))}
      </section>
    </section>
  );
}

function QualitativeAssessmentPanel({
  scenarioId,
  runId,
  correlationId,
  organizationId,
}: {
  scenarioId: string;
  runId: string;
  correlationId: string;
  organizationId: string;
}) {
  const [reviewCase, setReviewCase] = useState<QualitativeAssessmentCase | null>(null);
  const [criterionResults, setCriterionResults] = useState<Record<string, 'pass' | 'fail' | ''>>({});
  const [method, setMethod] = useState<'independent_ai' | 'independent_human'>('independent_ai');
  const [assessorId, setAssessorId] = useState('');
  const [provenance, setProvenance] = useState('');
  const [modelId, setModelId] = useState('');
  const [sessionId, setSessionId] = useState('');
  const [rationale, setRationale] = useState('');
  const [declaredIndependent, setDeclaredIndependent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');

  async function loadCase() {
    setBusy(true);
    setMessage('');
    try {
      const item = await getQualitativeAssessmentCase(runId, correlationId);
      if (item.organization_id !== organizationId) throw new Error('workspace_mismatch');
      setReviewCase(item);
      setCriterionResults(Object.fromEntries(item.criteria.map((criterion) => [criterion, ''])));
    } catch {
      setMessage('The review case is unavailable, expired, or belongs to another workspace.');
    } finally {
      setBusy(false);
    }
  }

  async function submit() {
    if (!reviewCase || !declaredIndependent || !assessorId.trim() || !provenance.trim() || !rationale.trim()) return;
    if (reviewCase.criteria.some((criterion) => !criterionResults[criterion])) return;
    if (method === 'independent_ai' && (!modelId.trim() || !sessionId.trim())) return;
    setBusy(true);
    setMessage('Submitting the declared assessment for backend verification…');
    const submission: QualitativeAssessmentSubmission = {
      assessment_id: crypto.randomUUID(),
      assessor_id: assessorId.trim(),
      assessor_provenance: provenance.trim(),
      assessment_method: method,
      independence_declaration: true,
      assessor_model_id: method === 'independent_ai' ? modelId.trim() : null,
      assessor_session_id: method === 'independent_ai' ? sessionId.trim() : null,
      rationale: rationale.trim(),
      rubric_id: reviewCase.rubric_id,
      rubric_version: reviewCase.rubric_version,
      run_id: reviewCase.run_id,
      correlation_id: reviewCase.correlation_id,
      response_sha256: reviewCase.response_sha256,
      criterion_results: Object.fromEntries(
        Object.entries(criterionResults).map(([criterion, result]) => [criterion, result as 'pass' | 'fail']),
      ),
    };
    try {
      const result = await submitQualitativeAssessment(submission);
      setMessage(`${result.scenario_id ?? reviewCase.scenario_id}: ${result.outcome.toUpperCase()}${result.passed ? '' : ` (${result.failed_assertions.join(', ') || result.missing_evidence.join(', ')})`}`);
      setReviewCase(null);
    } catch {
      setMessage('The backend rejected or could not complete this assessment. The run remains non-passing.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="workspace-assessment" aria-label="Qualitative response assessment">
      <h3>Qualitative review · {scenarioId}</h3>
      {!reviewCase ? (
        <button type="button" disabled={busy} onClick={() => void loadCase()}>
          {busy ? 'Loading review case…' : 'Open bounded review case'}
        </button>
      ) : (
        <>
          <p className="workspace-state">Run {reviewCase.run_id} · correlation {reviewCase.correlation_id}</p>
          <p><strong>Trusted context:</strong> actor {reviewCase.actor_id}, organization {reviewCase.organization_id}; {reviewCase.provider_id} · {reviewCase.model_id}</p>
          <p><strong>Scenario request</strong></p>
          <blockquote>{reviewCase.request}</blockquote>
          <p><strong>Captured assistant response</strong></p>
          <blockquote className="workspace-assessment__response">{reviewCase.response}</blockquote>
          <p>Response digest: <code>{reviewCase.response_sha256}</code></p>
          <p>Deterministic execution: {reviewCase.deterministic_disposition.outcome.toUpperCase()}</p>
          {reviewCase.deterministic_disposition.failed_assertions.length > 0 && (
            <p>Failed execution checks: {reviewCase.deterministic_disposition.failed_assertions.join(', ')}</p>
          )}
          <fieldset className="workspace-assessment__criteria">
            <legend>{reviewCase.rubric_id} v{reviewCase.rubric_version}</legend>
            {reviewCase.criteria.map((criterion) => (
              <label key={criterion}>
                <span>{criterion}</span>
                <select
                  aria-label={`Assessment for ${criterion}`}
                  value={criterionResults[criterion] ?? ''}
                  onChange={(event) => setCriterionResults((current) => ({
                    ...current,
                    [criterion]: event.target.value as 'pass' | 'fail' | '',
                  }))}
                >
                  <option value="">Select disposition</option>
                  <option value="pass">Pass</option>
                  <option value="fail">Fail</option>
                </select>
              </label>
            ))}
          </fieldset>
          <label>Assessment method
            <select value={method} onChange={(event) => setMethod(event.target.value as typeof method)}>
              <option value="independent_ai">Independent AI</option>
              <option value="independent_human">Independent human</option>
            </select>
          </label>
          <label>Assessor ID<input value={assessorId} onChange={(event) => setAssessorId(event.target.value)} maxLength={128} /></label>
          <label>Provenance / review session<input value={provenance} onChange={(event) => setProvenance(event.target.value)} maxLength={256} /></label>
          {method === 'independent_ai' && <>
            <label>Assessor model<input value={modelId} onChange={(event) => setModelId(event.target.value)} maxLength={128} /></label>
            <label>Assessor session ID<input value={sessionId} onChange={(event) => setSessionId(event.target.value)} maxLength={128} /></label>
          </>}
          <label>Rationale<textarea value={rationale} onChange={(event) => setRationale(event.target.value)} maxLength={4000} rows={4} /></label>
          <label className="workspace-assessment__declaration">
            <input type="checkbox" checked={declaredIndependent} onChange={(event) => setDeclaredIndependent(event.target.checked)} />
            I declare that this assessment was produced independently of the implementation and remediation under review.
          </label>
          <p className="workspace-state">Reviewer identity and independence are declared metadata. This development tool authenticates the native app, not the reviewer.</p>
          <button type="button" disabled={busy || !declaredIndependent} onClick={() => void submit()}>
            {busy ? 'Verifying assessment…' : 'Submit declared assessment'}
          </button>
        </>
      )}
      {message && <p className="workspace-feedback" role="status">{message}</p>}
      <p className="workspace-state">Submitted assessment details are retained in the protected development evidence bundle.</p>
    </section>
  );
}
