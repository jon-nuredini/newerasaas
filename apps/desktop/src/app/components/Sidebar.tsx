import { useEffect, useRef, useState } from 'react';
import type { RefObject, KeyboardEvent as ReactKeyboardEvent } from 'react';
import { useBackendStatus } from '../useBackendStatus';
import {
  CheckIcon,
  ChevronIcon,
  HomeIcon,
  PlusIcon,
  SettingsIcon,
} from '../icons';

type Organization = { id: string; name: string; monogram: string };

function BackendIndicator() {
  const status = useBackendStatus();
  const labels = {
    checking: 'Checking backend',
    connected: 'Backend connected',
    unavailable: 'Backend unavailable',
  };

  return (
    <div className="backend-status" role="status" aria-live="polite" title={labels[status]}>
      <span className={'status-dot status-dot--' + status} aria-hidden="true" />
      <span>{labels[status]}</span>
    </div>
  );
}

function moveMenuFocus(event: ReactKeyboardEvent<HTMLDivElement>, close: () => void) {
  if (event.key === 'Escape') {
    event.preventDefault();
    close();
    return;
  }

  if (!['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key)) return;
  const items = Array.from(
    event.currentTarget.querySelectorAll<HTMLButtonElement>('[role^="menuitem"]:not(:disabled)'),
  );
  if (items.length === 0) return;
  event.preventDefault();
  const current = items.indexOf(document.activeElement as HTMLButtonElement);
  const next =
    event.key === 'Home'
      ? 0
      : event.key === 'End'
        ? items.length - 1
        : (current + (event.key === 'ArrowDown' ? 1 : items.length - 1)) % items.length;
  items[next].focus();
}

export function Sidebar({
  closed,
  organization,
  organizations,
  onOrganizationChange,
  onNewConversation,
  onOpenSettings,
  settingsTriggerRef,
}: {
  closed: boolean;
  organization: Organization;
  organizations: Organization[];
  onOrganizationChange: (organization: Organization) => void;
  onNewConversation: () => void;
  onOpenSettings: () => void;
  settingsTriggerRef: RefObject<HTMLButtonElement | null>;
}) {
  const [organizationMenuOpen, setOrganizationMenuOpen] = useState(false);
  const organizationRef = useRef<HTMLDivElement>(null);
  const organizationButtonRef = useRef<HTMLButtonElement>(null);
  const organizationMenuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (closed) setOrganizationMenuOpen(false);
  }, [closed]);

  useEffect(() => {
    if (!organizationMenuOpen) return;

    organizationMenuRef.current
      ?.querySelector<HTMLButtonElement>('[role="menuitemradio"]')
      ?.focus();

    function closeOnOutsidePointer(event: PointerEvent) {
      if (event.target instanceof Node && !organizationRef.current?.contains(event.target)) {
        setOrganizationMenuOpen(false);
      }
    }

    document.addEventListener('pointerdown', closeOnOutsidePointer);
    return () => document.removeEventListener('pointerdown', closeOnOutsidePointer);
  }, [organizationMenuOpen]);

  function closeOrganizationMenu() {
    setOrganizationMenuOpen(false);
    window.requestAnimationFrame(() => organizationButtonRef.current?.focus());
  }

  return (
    <aside
      className={'sidebar' + (closed ? ' sidebar--closed' : '')}
      aria-label="Workspace navigation"
      aria-hidden={closed}
      inert={closed}
    >
      <div className="sidebar-content">
        <div className="sidebar-main">
          <div className="organization-wrap" ref={organizationRef}>
            <button
              ref={organizationButtonRef}
              className="organization-switcher material-interactive"
              type="button"
              aria-haspopup="menu"
              aria-expanded={organizationMenuOpen}
              aria-label={'Change displayed organization. Current: ' + organization.name}
              onClick={() => setOrganizationMenuOpen((open) => !open)}
            >
              <span className="organization-avatar" aria-hidden="true">{organization.monogram}</span>
              <span className="organization-name">{organization.name}</span>
              <ChevronIcon
                className={'icon organization-chevron' + (organizationMenuOpen ? ' is-open' : '')}
              />
            </button>
            {organizationMenuOpen && (
              <div
                className="organization-menu material-floating"
                role="menu"
                aria-label="Choose displayed organization"
                ref={organizationMenuRef}
                onKeyDown={(event) => moveMenuFocus(event, closeOrganizationMenu)}
              >
                {organizations.map((option) => (
                  <button
                    className="organization-option"
                    key={option.name}
                    type="button"
                    role="menuitemradio"
                    aria-checked={organization.name === option.name}
                    onClick={() => {
                      onOrganizationChange(option);
                      closeOrganizationMenu();
                    }}
                  >
                    <span className="organization-avatar organization-avatar--small" aria-hidden="true">
                      {option.monogram}
                    </span>
                    <span className="organization-option__name">{option.name}</span>
                    {organization.name === option.name && (
                      <CheckIcon className="icon organization-check" />
                    )}
                  </button>
                ))}
              </div>
            )}
          </div>

          <button
            className="new-conversation"
            type="button"
            onClick={onNewConversation}
            title="Start a new conversation"
          >
            <PlusIcon className="icon" />
            <span>New conversation</span>
            <kbd aria-hidden="true">Ctrl K</kbd>
          </button>

          <nav className="primary-nav" aria-label="Main navigation">
            <button className="nav-item nav-item--active" type="button" aria-current="page">
              <HomeIcon className="icon" />
              <span>Home</span>
            </button>
          </nav>

          <section className="history-section" aria-label="Conversation history">
            <div className="nav-section-label">Recent</div>
          </section>
        </div>

        <div className="sidebar-bottom">
          <BackendIndicator />
          <button
            ref={settingsTriggerRef}
            className="nav-item settings-trigger"
            type="button"
            onClick={onOpenSettings}
            title="Appearance settings"
          >
            <SettingsIcon className="icon" />
            <span>Settings</span>
          </button>
        </div>
      </div>
    </aside>
  );
}
