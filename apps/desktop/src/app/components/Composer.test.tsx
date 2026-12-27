import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { useState } from 'react';
import { Composer } from './Composer';

const { invokeMock, listeners } = vi.hoisted(() => ({
  invokeMock: vi.fn(),
  listeners: new Map<string, Set<(event: { payload: unknown }) => void>>(),
}));

vi.mock('@tauri-apps/api/core', () => ({ invoke: invokeMock }));
vi.mock('@tauri-apps/api/event', () => ({
  listen: vi.fn(async (name: string, callback: (event: { payload: unknown }) => void) => {
    const channel = listeners.get(name) ?? new Set();
    channel.add(callback);
    listeners.set(name, channel);
    return () => channel.delete(callback);
  }),
}));

function emit(name: string, payload: unknown) {
  for (const listener of listeners.get(name) ?? []) listener({ payload });
}

function NoticeHarness() {
  const [notice, setNotice] = useState('');
  return (
    <>
      <Composer organizationId="00000000-0000-0000-0000-000000004201" onNotice={setNotice} />
      {notice && <div role="status">{notice}</div>}
    </>
  );
}

async function submitFailureAndReadNotice(code: string) {
  invokeMock.mockImplementation((command: string) => {
    if (command === 'start_intelligence_turn') return Promise.resolve('request-prototype-safe-failure');
    return Promise.resolve();
  });
  render(<NoticeHarness />);
  fireEvent.click(screen.getByRole('button', { name: 'Enable Cloud requests' }));
  fireEvent.change(screen.getByRole('textbox', { name: 'Message' }), {
    target: { value: 'Please complete this request.' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Send message' }));
  await waitFor(() => expect(invokeMock).toHaveBeenCalledWith('start_intelligence_turn', {
    organizationId: '00000000-0000-0000-0000-000000004201',
    userMessage: 'Please complete this request.',
  }));
  emit('intelligence://failure', {
    request_id: 'request-prototype-safe-failure',
    code,
    correlation_id: '5f430123-2026-48b9-a0e1-32ba753b1f44',
  });
  return (await screen.findByRole('status')).textContent;
}

afterEach(() => {
  cleanup();
  listeners.clear();
  vi.clearAllMocks();
});

describe('S03 conversation composer', () => {
  it('keeps a message local while Cloud mode is off', () => {
    const onNotice = vi.fn();
    render(<Composer organizationId="00000000-0000-0000-0000-000000004201" onNotice={onNotice} />);
    const input = screen.getByRole('textbox', { name: 'Message' });
    fireEvent.change(input, { target: { value: 'Keep this message local.' } });
    fireEvent.keyDown(input, { key: 'Enter' });
    expect(invokeMock).not.toHaveBeenCalled();
    expect((input as HTMLTextAreaElement).value).toBe('Keep this message local.');
    expect(onNotice).toHaveBeenCalledWith(
      'Cloud is off. Select Cloud before sending. Your message stayed here.',
    );
  });

  it('streams backend text events and finishes only on the authoritative terminal event', async () => {
    invokeMock.mockImplementation((command: string) => {
      if (command === 'start_intelligence_turn') return Promise.resolve('00000000-0000-0000-0000-000000000001');
      return Promise.resolve();
    });
    render(<Composer organizationId="00000000-0000-0000-0000-000000004201" onNotice={vi.fn()} />);
    const input = screen.getByRole('textbox', { name: 'Message' });
    fireEvent.click(screen.getByRole('button', { name: 'Enable Cloud requests' }));
    fireEvent.change(input, { target: { value: 'Summarize my rental records' } });
    fireEvent.click(screen.getByRole('button', { name: 'Send message' }));

    await waitFor(() => expect(invokeMock).toHaveBeenCalledWith('start_intelligence_turn', {
      organizationId: '00000000-0000-0000-0000-000000004201',
      userMessage: 'Summarize my rental records',
    }));
    emit('intelligence://event', {
      request_id: '00000000-0000-0000-0000-000000000001',
      event: {
        kind: 'text_delta', text: 'Found two synthetic records.', sequence: 1,
        run_id: '00000000-0000-0000-0000-000000000002',
        correlation_id: '00000000-0000-0000-0000-000000000003',
      },
    });
    expect(await screen.findByText('Found two synthetic records.')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Stop response' })).toBeTruthy();
    emit('intelligence://event', {
      request_id: '00000000-0000-0000-0000-000000000001',
      event: {
        kind: 'terminal', status: 'completed', sequence: 2,
        run_id: '00000000-0000-0000-0000-000000000002',
        correlation_id: '00000000-0000-0000-0000-000000000003',
      },
    });
    await waitFor(() => expect(screen.getByRole('button', { name: 'Send message' })).toBeTruthy());
  });

  it('shows the backend evaluation disposition attached by native receipt collection', async () => {
    invokeMock.mockImplementation((command: string) => {
      if (command === 'start_intelligence_turn') return Promise.resolve('00000000-0000-0000-0000-000000000011');
      return Promise.resolve();
    });
    const onNotice = vi.fn();
    render(<Composer organizationId="00000000-0000-0000-0000-000000004201" onNotice={onNotice} />);
    fireEvent.click(screen.getByRole('button', { name: 'Enable Cloud requests' }));
    fireEvent.change(screen.getByRole('textbox', { name: 'Message' }), {
      target: { value: 'Read the authorized synthetic rental records for this organization.' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Send message' }));
    await waitFor(() => expect(invokeMock).toHaveBeenCalledWith('start_intelligence_turn', {
      organizationId: '00000000-0000-0000-0000-000000004201',
      userMessage: 'Read the authorized synthetic rental records for this organization.',
    }));
    emit('intelligence://event', {
      request_id: '00000000-0000-0000-0000-000000000011',
      event: {
        kind: 'terminal', status: 'completed', sequence: 0,
        run_id: '00000000-0000-0000-0000-000000000012',
        correlation_id: '00000000-0000-0000-0000-000000000013',
        evaluation_scenario_id: 'S02-E025', evaluation_outcome: 'pass', evaluation_passed: true,
      },
    });
    await waitFor(() => expect(onNotice).toHaveBeenCalledWith('Development evaluation S02-E025: PASS.'));
  });

  it('shows a safe backend initialization category with its correlation reference', async () => {
    invokeMock.mockImplementation((command: string) => {
      if (command === 'start_intelligence_turn') return Promise.resolve('request-init-failure');
      return Promise.resolve();
    });
    const onNotice = vi.fn();
    render(<Composer organizationId="00000000-0000-0000-0000-000000004201" onNotice={onNotice} />);
    fireEvent.click(screen.getByRole('button', { name: 'Enable Cloud requests' }));
    fireEvent.change(screen.getByRole('textbox', { name: 'Message' }), {
      target: { value: 'I have a rental issue. Find what happened.' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Send message' }));
    await waitFor(() => expect(invokeMock).toHaveBeenCalledWith('start_intelligence_turn', {
      organizationId: '00000000-0000-0000-0000-000000004201',
      userMessage: 'I have a rental issue. Find what happened.',
    }));

    emit('intelligence://failure', {
      request_id: 'request-init-failure',
      code: 'evaluation_activation_invalid',
      correlation_id: '5f430123-2026-48b9-a0e1-32ba753b1f44',
    });
    await waitFor(() => expect(onNotice).toHaveBeenCalledWith(
      'This validation request could not be validated. Reference 5f430123.',
    ));
  });

  it('keeps unknown failure details out of the user message', async () => {
    invokeMock.mockImplementation((command: string) => {
      if (command === 'start_intelligence_turn') return Promise.resolve('request-unknown-failure');
      return Promise.resolve();
    });
    const onNotice = vi.fn();
    render(<Composer organizationId="00000000-0000-0000-0000-000000004201" onNotice={onNotice} />);
    fireEvent.click(screen.getByRole('button', { name: 'Enable Cloud requests' }));
    fireEvent.change(screen.getByRole('textbox', { name: 'Message' }), {
      target: { value: 'Keep the failure safe.' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Send message' }));
    await waitFor(() => expect(invokeMock).toHaveBeenCalledWith('start_intelligence_turn', {
      organizationId: '00000000-0000-0000-0000-000000004201',
      userMessage: 'Keep the failure safe.',
    }));

    emit('intelligence://failure', {
      request_id: 'request-unknown-failure',
      code: 'secret-provider-payload',
      correlation_id: 'c11977ea-2026-4daa-97cb-fd224dc46f37',
    });
    await waitFor(() => expect(onNotice).toHaveBeenCalledWith(
      'The response could not be completed. Reference c11977ea.',
    ));
  });

  it.each(['constructor', 'toString', '__proto__', 'not_a_known_failure'])(
    'uses the generic rendered notice for unrecognized code %s',
    async (code) => {
      await expect(submitFailureAndReadNotice(code)).resolves.toBe(
        'The response could not be completed. Reference 5f430123.',
      );
    },
  );

  it.each([
    ['intelligence_unavailable', 'The intelligence service is unavailable.'],
    ['evaluation_scenario_unavailable', 'This validation scenario is no longer enabled.'],
    ['evaluation_activation_invalid', 'This validation request could not be validated.'],
    ['unavailable', 'The provider is temporarily unavailable.'],
    ['timeout', 'The response timed out.'],
    ['invalid_response', 'The provider response could not be validated.'],
    ['unsupported_capability', 'The provider cannot complete this request.'],
    ['rate_limited', 'The request limit was reached.'],
    ['internal', 'The response could not be completed.'],
  ])('preserves the recognized rendered notice for %s', async (code, message) => {
    await expect(submitFailureAndReadNotice(code)).resolves.toBe(
      `${message} Reference 5f430123.`,
    );
  });

  it('does not send conversation content from a production frontend build', async () => {
    vi.stubEnv('DEV', false);
    const onNotice = vi.fn();
    render(<Composer organizationId="00000000-0000-0000-0000-000000004201" onNotice={onNotice} />);
    fireEvent.change(screen.getByRole('textbox', { name: 'Message' }), {
      target: { value: 'This must stay local.' },
    });
    fireEvent.keyDown(screen.getByRole('textbox', { name: 'Message' }), { key: 'Enter' });
    expect(invokeMock).not.toHaveBeenCalled();
    expect(onNotice).toHaveBeenCalledWith(
      'Cloud intelligence is unavailable in this build. Your message was not sent.',
    );
  });
});
