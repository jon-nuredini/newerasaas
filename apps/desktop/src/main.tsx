import React, {useEffect, useState} from 'react';
import {createRoot} from 'react-dom/client';

function App() {
  const [status, setStatus] = useState('Checking connection');
  useEffect(() => {
    let active = true;
    async function check() {
      try {
        const response = await fetch('http://127.0.0.1:8765/health', {signal: AbortSignal.timeout(1500)});
        const data: unknown = await response.json();
        if (!response.ok || typeof data !== 'object' || data === null || !('status' in data) || data.status !== 'ok') throw new Error('Invalid health response');
        if (active) setStatus('Connected');
      } catch { if (active) setStatus('Service unavailable'); }
    }
    void check();
    const timer = setInterval(check, 3000);
    return () => { active = false; clearInterval(timer); };
  }, []);
  return <main><h1>Foundation</h1><p role="status">Backend: {status}</p></main>;
}
createRoot(document.getElementById('root')!).render(<App/>);
