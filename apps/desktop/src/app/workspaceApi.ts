import { invoke } from '@tauri-apps/api/core';
import { listen } from '@tauri-apps/api/event';

export interface WorkspaceContext {
  actor_id: string;
  organization_id: string;
  role: 'owner' | 'employee' | 'denied';
}

export interface WorkspaceRecord {
  id: string;
  value: string;
}

export function loadWorkspaceContext(organizationId: string) {
  return invoke<WorkspaceContext>('workspace_context', { organizationId });
}

export function listWorkspaceRecords(organizationId: string) {
  return invoke<WorkspaceRecord[]>('list_records', { organizationId });
}

export function readWorkspaceRecord(organizationId: string, recordId: string) {
  return invoke<WorkspaceRecord>('read_record', { organizationId, recordId });
}

export function createWorkspaceRecord(organizationId: string, value: string) {
  return invoke<WorkspaceRecord>('create_record', { organizationId, value });
}

export function checkOptionalEntitlement(organizationId: string) {
  return invoke<void>('check_optional_entitlement', { organizationId });
}

export interface IntelligenceEventEnvelope {
  request_id: string;
  event: {
    kind: string;
    text?: string | null;
    status?: string | null;
    error_code?: string | null;
    sequence: number;
    run_id: string;
    correlation_id: string;
    evaluation_scenario_id?: string | null;
    evaluation_outcome?: string | null;
    evaluation_passed?: boolean | null;
    evaluation_failed_assertions?: string[];
    evaluation_missing_evidence?: string[];
  };
}

export interface IntelligenceFailureEnvelope {
  request_id: string;
  code: string;
  correlation_id?: string | null;
}

export function startIntelligenceTurn(organizationId: string, userMessage: string) {
  return invoke<string>('start_intelligence_turn', { organizationId, userMessage });
}

export interface DevelopmentEvaluationScenario {
  scenario_id: string;
  domain: string;
  prompt: string;
}

export interface PreparedDevelopmentEvaluation {
  activation_id: string;
  scenario_id: string;
  prompt: string;
}

export function listDevelopmentEvaluationScenarios() {
  return invoke<DevelopmentEvaluationScenario[]>('list_intelligence_evaluation_scenarios');
}

export interface ExecutionEvidenceBundleSummary {
  bundle_id: string;
  native_request_id: string;
  created_at: string;
  source_revision: string | null;
  source_dirty: boolean | null;
  organization_id: string;
  actor_id: string;
  scenario_id: string | null;
  scenario_version: string | null;
  scenario_prompt_sha256: string | null;
  run_id: string | null;
  correlation_id: string | null;
  role: string | null;
  provider_id: string | null;
  model_id: string | null;
  last_verified_boundary: string;
  events: Array<{ sequence: number; category: string; occurred_at: string }>;
  native_event_kinds: string[];
  native_transport_outcome: string;
  native_terminal_observed: boolean;
  local_cancellation_requested: boolean;
  backend_cleanup_completed: boolean;
  state_scope: string | null;
  state_digest_before: string | null;
  state_digest_after: string | null;
  state_record_count_before: number | null;
  state_record_count_after: number | null;
  accounting_before: Record<string, number> | null;
  accounting_after: Record<string, number> | null;
  request_reservations: Array<{
    reservation_id: string;
    provider_id: string;
    model_id: string;
    reserved_input_bytes: number;
    reserved_output_tokens: number;
    reserved_cost_nano_usd: number;
    reservation_timestamp: string;
    dispatch_initiated: boolean;
    dispatch_initiated_at: string | null;
    terminal_outcome: string | null;
    terminal_timestamp: string | null;
    provider_input_tokens_reported: number | null;
    provider_output_tokens_reported: number | null;
  }>;
  deterministic_result: { outcome?: string; passed?: boolean; failed_assertions?: string[]; missing_evidence?: string[] } | null;
  response_sha256: string | null;
  assessment: { assessment_method?: string; assessor_id?: string; assessor_provenance?: string; assessor_session_id?: string | null; assessor_model_id?: string | null; rubric_id?: string; rubric_version?: string; criterion_results?: Record<string, 'pass' | 'fail'>; rationale?: string } | null;
  final_disposition: string;
  approved_response_available: boolean;
  receipt_available: boolean;
}

export function listExecutionEvidence(organizationId: string) {
  return invoke<ExecutionEvidenceBundleSummary[]>('list_intelligence_execution_evidence', { organizationId });
}

export function activateDevelopmentEvaluation(organizationId: string, scenarioId: string) {
  return invoke<PreparedDevelopmentEvaluation>('activate_intelligence_evaluation', {
    organizationId,
    scenarioId,
  });
}

export function startControlledEvaluationTurn(
  organizationId: string,
  userMessage: string,
  activationId: string,
) {
  return invoke<string>('start_intelligence_turn', {
    organizationId,
    userMessage,
    evaluationActivationId: activationId,
  });
}

export interface EvaluationLifecycleEvidence {
  run_id: string;
  correlation_id: string;
  scenario_id: string;
  status: string;
  local_cancellation_requested: boolean;
  backend_cleanup_completed: boolean;
  tool_dispatch_states: string[];
  business_state_unchanged: boolean;
  age_ms: number;
  accounting: {
    available: boolean;
    reason?: string | null;
    reservations: Array<{
      reservation_id: string;
      provider_id: string;
      model_id: string;
      reserved_input_bytes: number;
      reserved_output_tokens: number;
      reserved_cost_nano_usd: number;
      reservation_timestamp: string;
      dispatch_initiated: boolean;
      dispatch_initiated_at: string | null;
      terminal_outcome: string | null;
      terminal_timestamp: string | null;
      provider_input_tokens_reported: number | null;
      provider_output_tokens_reported: number | null;
    }>;
    remaining_capacity: {
      provider_requests: number;
      input_byte_proxy_units: number;
      output_tokens: number;
      estimated_cost_nano_usd: number;
    };
  };
  recovery_eligible: boolean;
  recovery_blockers: string[];
}

export interface QualitativeAssessmentCase {
  scenario_id: string;
  scenario_version: string;
  run_id: string;
  correlation_id: string;
  actor_id: string;
  organization_id: string;
  provider_id: string;
  model_id: string;
  request: string;
  response: string;
  response_sha256: string;
  rubric_id: string;
  rubric_version: string;
  criteria: string[];
  deterministic_disposition: {
    outcome: string;
    passed: boolean;
    failed_assertions: string[];
    missing_evidence: string[];
  };
  assessment_window_remaining_ms: number | null;
}

export interface QualitativeAssessmentSubmission {
  assessment_id: string;
  assessor_id: string;
  assessor_provenance: string;
  assessment_method: 'independent_human' | 'independent_ai';
  independence_declaration: boolean;
  assessor_model_id: string | null;
  assessor_session_id: string | null;
  rationale: string;
  rubric_id: string;
  rubric_version: string;
  run_id: string;
  correlation_id: string;
  response_sha256: string;
  criterion_results: Record<string, 'pass' | 'fail'>;
}

export interface QualitativeAssessmentResult {
  scenario_id?: string;
  run_id?: string;
  correlation_id?: string;
  outcome: string;
  passed: boolean;
  failed_assertions: string[];
  missing_evidence: string[];
  assessment_method?: string;
  assessor_id?: string;
  assessor_provenance?: string;
  assessor_session_id?: string | null;
  assessor_model_id?: string | null;
  assessment_id?: string;
}

export function getQualitativeAssessmentCase(runId: string, correlationId: string) {
  return invoke<QualitativeAssessmentCase>('get_intelligence_qualitative_assessment_case', {
    runId,
    correlationId,
  });
}

export function submitQualitativeAssessment(submission: QualitativeAssessmentSubmission) {
  return invoke<QualitativeAssessmentResult>('submit_intelligence_qualitative_assessment', {
    submission,
  });
}

export function readIntelligenceEvaluationLifecycle(
  organizationId: string,
  runId: string,
  correlationId: string,
) {
  return invoke<EvaluationLifecycleEvidence>('read_intelligence_evaluation_lifecycle', {
    organizationId,
    runId,
    correlationId,
  });
}

export function cancelIntelligenceTurn(
  requestId: string,
  evaluationContext?: { organizationId: string; runId: string; correlationId: string },
) {
  return invoke<void>('cancel_intelligence_turn', {
    requestId,
    organizationId: evaluationContext?.organizationId,
    runId: evaluationContext?.runId,
    correlationId: evaluationContext?.correlationId,
  });
}

export function listenIntelligenceEvents(
  onEvent: (event: IntelligenceEventEnvelope) => void,
  onFailure: (failure: IntelligenceFailureEnvelope) => void,
) {
  return Promise.all([
    listen<IntelligenceEventEnvelope>('intelligence://event', (message) => onEvent(message.payload)),
    listen<IntelligenceFailureEnvelope>('intelligence://failure', (message) => onFailure(message.payload)),
  ]).then((unlisteners) => () => unlisteners.forEach((unlisten) => unlisten()));
}

export interface DesktopCommandFailure {
  code?: string;
  correlation_id?: string | null;
}

export function userFacingFailure(error: unknown) {
  const failure = error as DesktopCommandFailure | undefined;
  switch (failure?.code) {
    case 'forbidden':
      return 'This operation is not available for this workspace.';
    case 'not_found':
    case 'unauthenticated':
      return 'This workspace is no longer available. Select it again to reconnect.';
    case 'invalid_request':
      return 'Check the request and try again.';
    default:
      return 'The workspace could not be reached. Your changes were not confirmed.';
  }
}
