import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { App } from './App';

const { invokeMock } = vi.hoisted(() => ({ invokeMock: vi.fn() }));
vi.mock('@tauri-apps/api/core', () => ({ isTauri: () => false, invoke: invokeMock }));
vi.mock('@tauri-apps/api/event', () => ({
  listen: vi.fn().mockResolvedValue(() => undefined),
}));
vi.mock('@tauri-apps/api/window', () => ({
  getCurrentWindow: () => ({
    close: vi.fn(),
    minimize: vi.fn(),
    toggleMaximize: vi.fn(),
    isMaximized: vi.fn().mockResolvedValue(false),
    onResized: vi.fn().mockResolvedValue(() => undefined),
  }),
}));

function installMatchMedia(matches = false) {
  const listeners = new Set<(event: MediaQueryListEvent) => void>();
  const media = {
    matches,
    media: '(prefers-color-scheme: dark)',
    onchange: null,
    addEventListener: (_type: string, listener: (event: MediaQueryListEvent) => void) => {
      listeners.add(listener);
    },
    removeEventListener: (_type: string, listener: (event: MediaQueryListEvent) => void) => {
      listeners.delete(listener);
    },
    addListener: (listener: (event: MediaQueryListEvent) => void) => listeners.add(listener),
    removeListener: (listener: (event: MediaQueryListEvent) => void) => listeners.delete(listener),
    dispatchEvent: (event: Event) => {
      listeners.forEach((listener) => listener(event as MediaQueryListEvent));
      return true;
    },
  } as unknown as MediaQueryList;
  vi.stubGlobal('matchMedia', vi.fn(() => media));
  Object.defineProperty(window, 'matchMedia', { configurable: true, value: vi.fn(() => media) });
  return media;
}

function defaultCommand(command: string, args?: { organizationId?: string; value?: string }) {
  if (command === 'backend_status') return Promise.resolve(true);
  if (command === 'workspace_context') {
    return Promise.resolve({
      actor_id: '00000000-0000-0000-0000-000000004101',
      organization_id: args?.organizationId,
      role: 'owner',
    });
  }
  if (command === 'list_records') {
    const tenant = args?.organizationId?.endsWith('4201') ? 'A' : 'B';
    return Promise.resolve([{
      id: tenant === 'A'
        ? '00000000-0000-0000-0000-000000004301'
        : '00000000-0000-0000-0000-000000004302',
      value: `Synthetic ${tenant} record`,
    }]);
  }
  if (command === 'create_record') {
    return Promise.resolve({ id: '00000000-0000-0000-0000-000000004303', value: args?.value });
  }
  if (command === 'check_optional_entitlement') {
    return Promise.reject({
      code: 'forbidden',
      correlation_id: '73f8a0d1-c4c2-4f15-96d5-e0a8499305b6',
    });
  }
  return Promise.reject({ code: 'request_failed' });
}

beforeEach(() => {
  window.localStorage.clear();
  document.documentElement.dataset.theme = '';
  installMatchMedia(false);
  invokeMock.mockImplementation(defaultCommand);
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe('S04 desktop workspace foundation', () => {
  it('keeps the home screen centered on the greeting and composer', async () => {
    render(<App />);

    await screen.findByText('Backend connected');
    const main = screen.getByRole('main');
    const composition = main.querySelector('.home-composition');

    expect(screen.getByRole('heading', { name: 'What would you like to work on?' })).toBeTruthy();
    expect(screen.getByRole('textbox', { name: 'Message' })).toBeTruthy();
    expect(composition?.classList.contains('home-composition--functional')).toBe(false);
    expect(screen.queryByText('Organization workspace')).toBeNull();
    expect(screen.queryByText('Recent work')).toBeNull();
    expect(screen.queryByRole('list', { name: 'Workspace records' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Check access' })).toBeNull();
    expect(screen.queryByRole('textbox', { name: 'New record' })).toBeNull();
  });

  it('collapses the sidebar and keeps organization selection explicitly non-authoritative', async () => {
    const user = userEvent.setup();
    render(<App />);

    await screen.findByText('Backend connected');
    const sidebar = document.querySelector('aside[aria-label="Workspace navigation"]');
    expect(sidebar?.getAttribute('aria-hidden')).toBe('false');

    await user.click(screen.getByRole('button', { name: 'Close sidebar' }));
    expect(sidebar?.getAttribute('aria-hidden')).toBe('true');
    await user.click(screen.getByRole('button', { name: 'Open sidebar' }));
    expect(sidebar?.getAttribute('aria-hidden')).toBe('false');

    await user.click(screen.getByRole('button', { name: /Current: Northstar Studio/ }));
    await user.click(screen.getByRole('menuitemradio', { name: /Cedarline Rentals/ }));
    expect(screen.getByRole('button', { name: /Current: Cedarline Rentals/ })).toBeTruthy();
    expect(screen.getByText('Workspace context requested. Membership is verified by the backend.')).toBeTruthy();

    expect(screen.queryByText('Synthetic B record')).toBeNull();
    expect(invokeMock.mock.calls.some(([command, args]) =>
      command === 'list_records' && args.organizationId.endsWith('4202'))).toBe(false);

    await user.click(screen.getByRole('button', { name: 'Settings' }));
    await user.click(await screen.findByRole('button', { name: 'Open validation workspace' }));
    await screen.findByText('Synthetic B record');
    expect(invokeMock.mock.calls.some(([command, args]) =>
      command === 'workspace_context' && args.organizationId.endsWith('4202'))).toBe(true);
    expect(invokeMock.mock.calls.some(([command, args]) =>
      command === 'list_records' && args.organizationId.endsWith('4202'))).toBe(true);
    expect(window.localStorage.getItem('liquid-intelligence.organization')).toBeNull();
  });

  it('keeps authorized reads and creates plus entitlement denial in the development Settings workspace', async () => {
    const user = userEvent.setup();
    render(<App />);

    await user.click(screen.getByRole('button', { name: 'Settings' }));
    expect(await screen.findByRole('heading', { name: 'Development' })).toBeTruthy();
    await user.click(screen.getByRole('button', { name: 'Open validation workspace' }));

    expect(await screen.findByRole('dialog', { name: 'Development workspace' })).toBeTruthy();
    expect(await screen.findByText('Synthetic A record')).toBeTruthy();
    expect(screen.getByLabelText('Verified role: owner')).toBeTruthy();
    expect(invokeMock.mock.calls.some(([command, args]) =>
      command === 'workspace_context' && args.organizationId.endsWith('4201'))).toBe(true);
    expect(invokeMock.mock.calls.some(([command, args]) =>
      command === 'list_records' && args.organizationId.endsWith('4201'))).toBe(true);

    await user.type(screen.getByRole('textbox', { name: 'New record' }), 'A synthetic note');
    await user.click(screen.getByRole('button', { name: 'Add record' }));
    expect(await screen.findByText('A synthetic note')).toBeTruthy();
    expect(invokeMock.mock.calls.some(([command, args]) =>
      command === 'create_record'
      && args.organizationId.endsWith('4201')
      && args.value === 'A synthetic note')).toBe(true);

    await user.click(screen.getByRole('button', { name: 'Check access' }));
    expect(await screen.findByText(/not available for this workspace.*Reference 73f8a0d1/)).toBeTruthy();
    expect(screen.getByText('A synthetic note')).toBeTruthy();

    await user.click(screen.getByRole('button', { name: 'Close validation workspace' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull(), { timeout: 700 });
    expect(screen.getByRole('heading', { name: 'What would you like to work on?' })).toBeTruthy();
    expect((screen.getByRole('textbox', { name: 'Message' }) as HTMLTextAreaElement).value).toBe('');
    expect(screen.queryByText('Organization workspace')).toBeNull();
    expect(screen.queryByRole('button', { name: 'Check access' })).toBeNull();
  });

  it('does not expose the development validation workspace in a production composition', async () => {
    const user = userEvent.setup();
    vi.stubEnv('DEV', false);
    render(<App />);

    await user.click(screen.getByRole('button', { name: 'Settings' }));
    expect(await screen.findByRole('dialog', { name: 'Settings' })).toBeTruthy();
    expect(screen.queryByRole('heading', { name: 'Development' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Open validation workspace' })).toBeNull();
  });

  it('ignores a stale tenant response after closing validation and switching organizations', async () => {
    const user = userEvent.setup();
    let resolveOldRecords: ((records: Array<{ id: string; value: string }>) => void) | undefined;
    invokeMock.mockImplementation((command: string, args?: { organizationId?: string; value?: string }) => {
      if (command === 'list_records' && args?.organizationId?.endsWith('4201')) {
        return new Promise((resolve) => { resolveOldRecords = resolve; });
      }
      return defaultCommand(command, args);
    });
    render(<App />);

    await user.click(screen.getByRole('button', { name: 'Settings' }));
    await user.click(await screen.findByRole('button', { name: 'Open validation workspace' }));
    await screen.findByText('Resolving workspace access…');
    await user.click(screen.getByRole('button', { name: 'Close validation workspace' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull(), { timeout: 700 });

    await user.click(screen.getByRole('button', { name: /Current: Northstar Studio/ }));
    await user.click(screen.getByRole('menuitemradio', { name: /Cedarline Rentals/ }));
    await user.click(screen.getByRole('button', { name: 'Settings' }));
    await user.click(await screen.findByRole('button', { name: 'Open validation workspace' }));
    expect(await screen.findByText('Synthetic B record')).toBeTruthy();

    resolveOldRecords?.([{ id: '00000000-0000-0000-0000-000000004301', value: 'Stale A record' }]);
    await waitFor(() => expect(screen.queryByText('Stale A record')).toBeNull());
    expect(screen.getByText('Synthetic B record')).toBeTruthy();
  });

  it('expands the composer, supports Shift+Enter, and preserves drafts when native transport is unavailable', async () => {
    const user = userEvent.setup();
    render(<App />);
    const textarea = screen.getByRole('textbox', { name: 'Message' }) as HTMLTextAreaElement;
    Object.defineProperty(textarea, 'scrollHeight', {
      configurable: true,
      get: () => (textarea.value.includes('\n') ? 96 : 36),
    });

    await user.type(textarea, 'Draft');
    expect(textarea.style.height).toBe('36px');
    await user.click(screen.getByRole('button', { name: 'Enable Cloud requests' }));
    await user.click(textarea);
    await user.keyboard('{Enter}');
    await waitFor(() => expect(textarea.value).toBe('Draft'));
    expect(screen.getByText(/message was not sent/)).toBeTruthy();
    await user.keyboard('{Shift>}{Enter}{/Shift}');
    expect(textarea.value).toBe('Draft\n');
    expect(textarea.style.height).toBe('96px');
  });

  it('persists appearance only, supports system theme, and restores focus after dismissal', async () => {
    const user = userEvent.setup();
    render(<App />);
    const trigger = screen.getByRole('button', { name: 'Settings' });

    await user.click(trigger);
    const dialog = await screen.findByRole('dialog', { name: 'Settings' });
    expect(dialog.contains(document.activeElement)).toBe(true);
    await user.click(screen.getByRole('button', { name: /Dark/ }));
    expect(document.documentElement.dataset.theme).toBe('dark');
    expect(window.localStorage.getItem('liquid-intelligence.theme')).toBe('dark');
    await user.click(screen.getByRole('button', { name: /System/ }));
    expect(document.documentElement.dataset.theme).toBe('light');

    await user.keyboard('{Escape}');
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull(), { timeout: 700 });
    await waitFor(() => expect(document.activeElement).toBe(trigger));
    expect(window.localStorage.getItem('liquid-intelligence.organization')).toBeNull();
  });

  it('keeps the shell usable while the backend is unavailable and recovers with bounded retry', async () => {
    const statusResults = [
      () => Promise.reject({ code: 'backend_unavailable' }),
      () => Promise.reject({ code: 'backend_unavailable' }),
      () => Promise.resolve(true),
    ];
    invokeMock.mockImplementation((command: string, args: { organizationId?: string; value?: string }) =>
      command === 'backend_status' ? statusResults.shift()?.() : defaultCommand(command, args));
    render(<App />);

    expect(screen.getByRole('heading', { name: 'What would you like to work on?' })).toBeTruthy();
    expect(screen.getByRole('textbox', { name: 'Message' })).toBeTruthy();
    await screen.findByText('Backend unavailable');
    await waitFor(() => expect(screen.getByText('Backend connected')).toBeTruthy(), { timeout: 4500 });
    expect(invokeMock.mock.calls.filter(([command]) => command === 'backend_status')).toHaveLength(3);
  });

  it('treats an unexpected health response as unavailable without hiding the shell', async () => {
    invokeMock.mockImplementation((command: string, args: { organizationId?: string; value?: string }) =>
      command === 'backend_status' ? Promise.resolve(false) : defaultCommand(command, args));
    render(<App />);

    await screen.findByText('Backend unavailable');
    expect(screen.getByRole('heading', { name: 'What would you like to work on?' })).toBeTruthy();
  });

  it('times out native status checks without hiding the shell', async () => {
    invokeMock.mockImplementation((command: string, args: { organizationId?: string; value?: string }) =>
      command === 'backend_status' ? new Promise(() => undefined) : defaultCommand(command, args));
    render(<App />);

    await screen.findByText('Backend unavailable', {}, { timeout: 3000 });
    expect(invokeMock.mock.calls.filter(([command]) => command === 'backend_status')).toHaveLength(1);
    expect(screen.getByRole('heading', { name: 'What would you like to work on?' })).toBeTruthy();
  });

  it('ignores a late native status result after the shell unmounts', async () => {
    let resolveStatus: ((value: boolean) => void) | undefined;
    invokeMock.mockImplementation((command: string, args: { organizationId?: string; value?: string }) =>
      command === 'backend_status'
        ? new Promise<boolean>((resolve) => { resolveStatus = resolve; })
        : defaultCommand(command, args));
    const { unmount } = render(<App />);
    expect(invokeMock.mock.calls.some(([command]) => command === 'backend_status')).toBe(true);
    unmount();
    resolveStatus?.(true);
  });
});
