import { useEffect, useState } from 'react';

export type BackendState = 'checking' | 'connected' | 'unavailable';

export function useBackendStatus() {
  const [state, setState] = useState<BackendState>('checking');

  useEffect(() => {
    let active = true;
    async function check() {
      try {
        const response = await fetch('http://127.0.0.1:8765/health', {
          signal: AbortSignal.timeout(1500),
        });
        const data: unknown = await response.json();
        if (
          !response.ok ||
          typeof data !== 'object' ||
          data === null ||
          !('status' in data) ||
          data.status !== 'ok'
        ) {
          throw new Error('Invalid health response');
        }
        if (active) setState('connected');
      } catch {
        if (active) setState('unavailable');
      }
    }

    void check();
    const timer = window.setInterval(check, 3000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  return state;
}
