import { useCallback, useEffect, useRef, useState } from 'react';
import { Composer } from './components/Composer';
import { Notice } from './components/Notice';
import { SettingsDialog } from './components/SettingsDialog';
import { Sidebar } from './components/Sidebar';
import { TitleBar } from './components/TitleBar';
import { useTheme } from './useTheme';

const organizations = [
  { name: 'Northstar Studio', monogram: 'N' },
  { name: 'Cedarline Rentals', monogram: 'C' },
];

export function App() {
  const [sidebarClosed, setSidebarClosed] = useState(false);
  const [organizationIndex, setOrganizationIndex] = useState(0);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [notice, setNotice] = useState('');
  const [conversationKey, setConversationKey] = useState(0);
  const { mode, changeMode } = useTheme();
  const settingsTriggerRef = useRef<HTMLButtonElement>(null);
  const previousSettingsOpenRef = useRef(false);
  const organization = organizations[organizationIndex];

  const showNotice = useCallback((message: string) => setNotice(message), []);
  const dismissNotice = useCallback(() => setNotice(''), []);

  useEffect(() => {
    function handleShortcut(event: KeyboardEvent) {
      const target = event.target;
      const isTyping =
        target instanceof HTMLElement &&
        (target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName));

      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k' && !isTyping) {
        event.preventDefault();
        setConversationKey((current) => current + 1);
        showNotice('A new local conversation is ready.');
      }
    }

    document.addEventListener('keydown', handleShortcut);
    return () => document.removeEventListener('keydown', handleShortcut);
  }, [showNotice]);

  useEffect(() => {
    if (previousSettingsOpenRef.current && !settingsOpen) {
      window.requestAnimationFrame(() => {
        settingsTriggerRef.current?.focus({ preventScroll: true });
      });
    }
    previousSettingsOpenRef.current = settingsOpen;
  }, [settingsOpen]);

  function startConversation() {
    setConversationKey((current) => current + 1);
    showNotice('A new local conversation is ready.');
  }

  function finishSettingsClose() {
    setSettingsOpen(false);
  }

  return (
    <div className="app-root">
      <div className="app-shell" inert={settingsOpen}>
        <a className="skip-link" href="#main-content">Skip to workspace</a>
        <TitleBar
          sidebarClosed={sidebarClosed}
          onToggleSidebar={() => setSidebarClosed((closed) => !closed)}
          onNotice={showNotice}
        />
        <Sidebar
          closed={sidebarClosed}
          organization={organization}
          organizations={organizations}
          onOrganizationChange={(next) => {
            const nextIndex = organizations.findIndex((item) => item.name === next.name);
            if (nextIndex >= 0) setOrganizationIndex(nextIndex);
            showNotice('Organization display changed. Backend access is unchanged.');
          }}
          onNewConversation={startConversation}
          onOpenSettings={() => setSettingsOpen(true)}
          settingsTriggerRef={settingsTriggerRef}
        />
        <main className="workspace" id="main-content">
          <div className="home-composition">
            <h1 className="welcome-title">What would you like to work on?</h1>
            <Composer key={conversationKey} onNotice={showNotice} />
          </div>
        </main>
      </div>

      {settingsOpen && (
        <SettingsDialog
          mode={mode}
          onModeChange={changeMode}
          onCloseComplete={finishSettingsClose}
        />
      )}
      {notice && <Notice message={notice} onDismiss={dismissNotice} />}
    </div>
  );
}
