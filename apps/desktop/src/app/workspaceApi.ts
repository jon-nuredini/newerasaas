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

export function cancelIntelligenceTurn(requestId: string) {
  return invoke<void>('cancel_intelligence_turn', { requestId });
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
