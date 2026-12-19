import { useEffect, useMemo, useState } from 'react';
import { isTauri } from '@tauri-apps/api/core';
import { getCurrentWindow } from '@tauri-apps/api/window';
import {
  CloseIcon,
  PanelIcon,
  WindowMaximizeIcon,
  WindowMinimizeIcon,
  WindowRestoreIcon,
} from '../icons';

export function TitleBar({
  sidebarClosed,
  onToggleSidebar,
  onNotice,
}: {
  sidebarClosed: boolean;
  onToggleSidebar: () => void;
  onNotice: (message: string) => void;
}) {
  const nativeWindow = useMemo(() => (isTauri() ? getCurrentWindow() : null), []);
  const [maximized, setMaximized] = useState(false);

  useEffect(() => {
    if (!nativeWindow) return;
    let active = true;
    let unlistenResize: (() => void) | undefined;
    let syncTimer: number | undefined;
    const syncMaximizedState = () => {
      window.clearTimeout(syncTimer);
      syncTimer = window.setTimeout(() => {
        void nativeWindow
          .isMaximized()
          .then((value) => {
            if (active) setMaximized(value);
          })
          .catch(() => undefined);
      }, 80);
    };

    syncMaximizedState();
    void nativeWindow
      .onResized(syncMaximizedState)
      .then((unlisten) => {
        if (active) unlistenResize = unlisten;
        else unlisten();
      })
      .catch(() => undefined);

    return () => {
      active = false;
      window.clearTimeout(syncTimer);
      unlistenResize?.();
    };
  }, [nativeWindow]);

  async function runWindowAction(action: 'minimize' | 'toggleMaximize' | 'close') {
    if (!nativeWindow) {
      onNotice('Window controls are available in the desktop application.');
      return;
    }

    try {
      await nativeWindow[action]();
      if (action === 'toggleMaximize') setMaximized(await nativeWindow.isMaximized());
    } catch {
      onNotice('The window control could not be completed.');
    }
  }

  return (
    <header className="titlebar" aria-label="Application window controls">
      <button
        className="titlebar-sidebar-toggle"
        type="button"
        onClick={onToggleSidebar}
        aria-label={sidebarClosed ? 'Open sidebar' : 'Close sidebar'}
        aria-expanded={!sidebarClosed}
        title={sidebarClosed ? 'Open sidebar' : 'Close sidebar'}
      >
        <PanelIcon className="icon" />
      </button>

      <div className="titlebar-drag-region" data-tauri-drag-region aria-hidden="true" />

      <div className="window-controls" aria-label="Window actions">
        <button
          className="window-control"
          type="button"
          onClick={() => void runWindowAction('minimize')}
          aria-label="Minimize window"
          title="Minimize"
        >
          <WindowMinimizeIcon className="icon" />
        </button>
        <button
          className="window-control"
          type="button"
          onClick={() => void runWindowAction('toggleMaximize')}
          aria-label={maximized ? 'Restore window' : 'Maximize window'}
          title={maximized ? 'Restore' : 'Maximize'}
        >
          {maximized ? (
            <WindowRestoreIcon className="icon" />
          ) : (
            <WindowMaximizeIcon className="icon" />
          )}
        </button>
        <button
          className="window-control window-control--close"
          type="button"
          onClick={() => void runWindowAction('close')}
          aria-label="Close window"
          title="Close"
        >
          <CloseIcon className="icon" />
        </button>
      </div>
    </header>
  );
}
