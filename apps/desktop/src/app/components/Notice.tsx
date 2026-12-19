import { useEffect } from 'react';
import { CloseIcon } from '../icons';

export function Notice({ message, onDismiss }: { message: string; onDismiss: () => void }) {
  useEffect(() => {
    const timeout = window.setTimeout(onDismiss, 3400);
    return () => window.clearTimeout(timeout);
  }, [message, onDismiss]);

  return (
    <div className="notice material-floating" role="status" aria-live="polite">
      <span className="notice-indicator" aria-hidden="true" />
      <span>{message}</span>
      <button
        className="icon-button notice-close"
        type="button"
        onClick={onDismiss}
        aria-label="Dismiss message"
      >
        <CloseIcon className="icon" />
      </button>
    </div>
  );
}
