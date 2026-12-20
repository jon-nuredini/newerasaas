import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { WorkspacePanel } from './WorkspacePanel';

const api = vi.hoisted(() => ({
  check: vi.fn(),
  create: vi.fn(),
  list: vi.fn(),
  context: vi.fn(),
}));

vi.mock('../workspaceApi', () => ({
  checkOptionalEntitlement: api.check,
  createWorkspaceRecord: api.create,
  listWorkspaceRecords: api.list,
  loadWorkspaceContext: api.context,
  userFacingFailure: (error: { code?: string }) =>
    error.code === 'forbidden' ? 'This operation is not available for this workspace.' : 'Workspace unavailable.',
}));

const organizationA = '00000000-0000-0000-0000-000000004201';
const organizationB = '00000000-0000-0000-0000-000000004202';
const recordA = '00000000-0000-0000-0000-000000004301';
const recordB = '00000000-0000-0000-0000-000000004302';

function context(organizationId: string) {
  return Promise.resolve({
    actor_id: '00000000-0000-0000-0000-000000004101',
    organization_id: organizationId,
    role: 'owner' as const,
  });
}

beforeEach(() => {
  api.check.mockReset();
  api.create.mockReset();
  api.list.mockReset();
  api.context.mockReset();
  api.context.mockImplementation((organizationId: string) => context(organizationId));
  api.list.mockImplementation((organizationId: string) => Promise.resolve([
    { id: organizationId === organizationA ? recordA : recordB, value: `Record ${organizationId}` },
  ]));
  window.localStorage.clear();
});

afterEach(() => cleanup());

describe('S04 workspace behavior', () => {
  it('does not display a late response from the previous organization', async () => {
    let resolveOldRecords: ((records: Array<{ id: string; value: string }>) => void) | undefined;
    api.list.mockImplementation((organizationId: string) => organizationId === organizationA
      ? new Promise((resolve) => { resolveOldRecords = resolve; })
      : Promise.resolve([{ id: recordB, value: 'Current organization record' }]));

    const view = render(
      <WorkspacePanel key={organizationA} organizationId={organizationA} organizationName="Northstar Studio" />,
    );
    view.rerender(
      <WorkspacePanel key={organizationB} organizationId={organizationB} organizationName="Cedarline Rentals" />,
    );

    expect(await screen.findByText('Current organization record')).toBeTruthy();
    resolveOldRecords?.([{ id: recordA, value: 'Stale record from the previous organization' }]);
    await waitFor(() => expect(screen.queryByText('Stale record from the previous organization')).toBeNull());
    expect(api.context).toHaveBeenCalledWith(organizationB);
    expect(api.list).toHaveBeenCalledWith(organizationB);
    expect(window.localStorage.length).toBe(0);
  });

  it('creates only from the approved value contract and appends confirmed server state', async () => {
    const user = userEvent.setup();
    api.create.mockResolvedValue({ id: '00000000-0000-0000-0000-000000004399', value: 'New note' });
    render(<WorkspacePanel organizationId={organizationA} organizationName="Northstar Studio" />);

    await screen.findByText(`Record ${organizationA}`);
    await user.type(screen.getByRole('textbox', { name: 'New record' }), 'New note');
    await user.click(screen.getByRole('button', { name: 'Add record' }));

    expect(await screen.findByText('New note')).toBeTruthy();
    expect(api.create).toHaveBeenCalledWith(organizationA, 'New note');
    expect(window.localStorage.length).toBe(0);
  });

  it('shows a correlated separate entitlement denial without changing records', async () => {
    const user = userEvent.setup();
    api.check.mockRejectedValue({
      code: 'forbidden',
      correlation_id: '73f8a0d1-c4c2-4f15-96d5-e0a8499305b6',
    });
    render(<WorkspacePanel organizationId={organizationA} organizationName="Northstar Studio" />);
    await screen.findByText(`Record ${organizationA}`);
    await user.click(screen.getByRole('button', { name: 'Check access' }));

    expect(await screen.findByText(/not available for this workspace.*Reference 73f8a0d1/)).toBeTruthy();
    expect(screen.getByText(`Record ${organizationA}`)).toBeTruthy();
    expect(api.create).not.toHaveBeenCalled();
  });
});
