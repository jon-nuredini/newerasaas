import { useEffect, useState } from 'react';
import { invoke } from '@tauri-apps/api/core';

export type BackendState = 'checking' | 'connected' | 'unavailable';

const REQUEST_TIMEOUT_MS = 1500;
const HEALTH_INTERVAL_MS = 3000;
const FAILURE_BACKOFF_MS = [1000, 2000, 4000, 8000, 15000];

export function useBackendStatus() {
  const [state, setState] = useState<BackendState>('checking');

  useEffect(() => {
    let active = true;
    let failures = 0;
    let retryTimer: number | undefined;
    let requestTimer: number | undefined;

    async function check() {
      if (!active) return;

      let nextDelay = HEALTH_INTERVAL_MS;

      try {
        const healthy = await Promise.race([
          invoke<boolean>('backend_status'),
          new Promise<never>((_, reject) => {
            requestTimer = window.setTimeout(() => reject(new Error('timeout')), REQUEST_TIMEOUT_MS);
          }),
        ]);
        if (!healthy) {
          throw new Error('Invalid health response');
        }
        failures = 0;
        if (active) setState('connected');
      } catch {
        failures += 1;
        nextDelay = FAILURE_BACKOFF_MS[Math.min(failures - 1, FAILURE_BACKOFF_MS.length - 1)];
        if (active) setState('unavailable');
      } finally {
        window.clearTimeout(requestTimer);
        if (active) retryTimer = window.setTimeout(() => void check(), nextDelay);
      }
    }

    void check();
    return () => {
      active = false;
      window.clearTimeout(retryTimer);
      window.clearTimeout(requestTimer);
    };
  }, []);

  return state;
}
