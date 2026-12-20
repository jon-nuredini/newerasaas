import { useEffect, useRef, useState } from 'react';
import { CheckIcon, CloseIcon, MonitorIcon, MoonIcon, SunIcon } from '../icons';
import type { ThemeMode } from '../useTheme';

const themeOptions: { id: ThemeMode; label: string; icon: typeof SunIcon }[] = [
  { id: 'light', label: 'Light', icon: SunIcon },
  { id: 'dark', label: 'Dark', icon: MoonIcon },
  { id: 'system', label: 'System', icon: MonitorIcon },
];

export function SettingsDialog({
  mode,
  onModeChange,
  onOpenDevelopmentWorkspace,
  onCloseComplete,
}: {
  mode: ThemeMode;
  onModeChange: (mode: ThemeMode) => void;
  onOpenDevelopmentWorkspace?: () => void;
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
        className={'settings-dialog material-elevated' + (closing ? ' settings-dialog--closing' : '')}
        role="dialog"
        aria-modal="true"
        aria-labelledby="settings-title"
      >
        <div className="settings-header">
          <h2 id="settings-title">Settings</h2>
          <button
            ref={closeButtonRef}
            className="icon-button settings-close"
            type="button"
            onClick={beginClose}
            aria-label="Close settings"
            title="Close"
          >
            <CloseIcon className="icon" />
          </button>
        </div>
        <section className="settings-appearance" aria-labelledby="settings-appearance-title">
          <h3 id="settings-appearance-title">Appearance</h3>
          <div className="theme-options" role="group" aria-label="Color theme">
            {themeOptions.map(({ id, label, icon: Icon }) => (
              <button
                className={'theme-option' + (mode === id ? ' theme-option--selected' : '')}
                type="button"
                key={id}
                aria-pressed={mode === id}
                onClick={() => onModeChange(id)}
              >
                <Icon className="icon" />
                <span>{label}</span>
                {mode === id && <CheckIcon className="icon theme-option__check" />}
              </button>
            ))}
          </div>
        </section>
        {import.meta.env.DEV && onOpenDevelopmentWorkspace && (
          <section className="settings-development" aria-labelledby="settings-development-title">
            <div className="settings-development__copy">
              <h3 id="settings-development-title">Development</h3>
              <p>Workspace validation</p>
            </div>
            <button
              className="settings-development__open"
              type="button"
              onClick={onOpenDevelopmentWorkspace}
            >
              Open validation workspace
            </button>
          </section>
        )}
      </section>
    </div>
  );
}
