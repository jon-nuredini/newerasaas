import { useEffect, useRef, useState } from 'react';
import { CloseIcon } from '../icons';
import { WorkspacePanel } from './WorkspacePanel';

export function DevelopmentWorkspaceDialog({
  organizationId,
  organizationName,
  onBack,
  onCloseComplete,
}: {
  organizationId: string;
  organizationName: string;
  onBack: () => void;
  onCloseComplete: () => void;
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
