import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import type { KeyboardEvent as ReactKeyboardEvent } from 'react';
import {
  ArrowUpIcon,
  ChevronIcon,
  ModelIcon,
  PaperclipIcon,
} from '../icons';

const models = ['Cloud model', 'Local model'];

function moveModelMenuFocus(event: ReactKeyboardEvent<HTMLDivElement>, close: () => void) {
  if (event.key === 'Escape') {
    event.preventDefault();
    close();
    return;
  }

  if (!['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key)) return;
  const items = Array.from(
    event.currentTarget.querySelectorAll<HTMLButtonElement>('[role="menuitem"]'),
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

export function Composer({ onNotice }: { onNotice: (message: string) => void }) {
  const [draft, setDraft] = useState('');
  const [modelMenuOpen, setModelMenuOpen] = useState(false);
  const [selectedModel, setSelectedModel] = useState('Model');
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const modelButtonRef = useRef<HTMLButtonElement>(null);
  const modelMenuRef = useRef<HTMLDivElement>(null);

  const resizeTextarea = useCallback(() => {
    const textarea = textareaRef.current;
    if (!textarea) return;

    textarea.style.height = 'auto';
    const maxHeight = Math.max(52, Math.min(window.innerHeight * 0.42, 320));
    const requiredHeight = textarea.scrollHeight;
    textarea.style.height = Math.min(requiredHeight, maxHeight) + 'px';
    textarea.style.overflowY = requiredHeight > maxHeight + 1 ? 'auto' : 'hidden';
  }, []);

  useLayoutEffect(() => {
    resizeTextarea();
  }, [draft, resizeTextarea]);

  useEffect(() => {
    window.addEventListener('resize', resizeTextarea);
    return () => window.removeEventListener('resize', resizeTextarea);
  }, [resizeTextarea]);

  useEffect(() => {
    if (!modelMenuOpen) return;

    modelMenuRef.current?.querySelector<HTMLButtonElement>('[role="menuitem"]')?.focus();

    function closeOnOutsidePointer(event: PointerEvent) {
      if (
        event.target instanceof Node &&
        !modelMenuRef.current?.contains(event.target) &&
        !modelButtonRef.current?.contains(event.target)
      ) {
        setModelMenuOpen(false);
      }
    }

    document.addEventListener('pointerdown', closeOnOutsidePointer);
    return () => document.removeEventListener('pointerdown', closeOnOutsidePointer);
  }, [modelMenuOpen]);

  function closeModelMenu() {
    setModelMenuOpen(false);
    window.requestAnimationFrame(() => modelButtonRef.current?.focus());
  }

  function submitPreview() {
    if (!draft.trim()) return;
    onNotice('AI is not connected. Your draft stayed in the composer and was not sent.');
  }

  function handleInputKeyDown(event: ReactKeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      if (draft.trim()) {
        event.preventDefault();
        submitPreview();
      }
    }
  }

  return (
    <section className="composer-region" aria-label="Conversation composer">
      <div className="composer material-interactive">
        <label className="sr-only" htmlFor="message-draft">Message</label>
        <textarea
          id="message-draft"
          ref={textareaRef}
          rows={1}
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={handleInputKeyDown}
          placeholder="Ask anything"
          aria-label="Message"
          autoComplete="off"
          spellCheck
        />
        <div className="composer-controls">
          <div className="composer-control-group">
            <button
              className="composer-tool"
              type="button"
              onClick={() => onNotice('Attachments are not available. No file was opened or sent.')}
              aria-label="Add attachment"
              title="Add attachment"
            >
              <PaperclipIcon className="icon" />
            </button>
            <div className="model-wrap">
              <button
                ref={modelButtonRef}
                className="model-button"
                type="button"
                aria-haspopup="menu"
                aria-expanded={modelMenuOpen}
                onClick={() => setModelMenuOpen((open) => !open)}
              >
                <ModelIcon className="icon" />
                <span>{selectedModel}</span>
                <ChevronIcon
                  className={'icon model-chevron' + (modelMenuOpen ? ' is-open' : '')}
                />
              </button>
              {modelMenuOpen && (
                <div
                  className="model-menu material-floating"
                  role="menu"
                  aria-label="Choose a model"
                  ref={modelMenuRef}
                  onKeyDown={(event) => moveModelMenuFocus(event, closeModelMenu)}
                >
                  {models.map((model) => (
                    <button
                      className="model-option"
                      type="button"
                      role="menuitem"
                      key={model}
                      onClick={() => {
                        setSelectedModel(model);
                        closeModelMenu();
                        onNotice(model + ' is not connected. This selection is visual only.');
                      }}
                    >
                      <span>{model}</span>
                      {selectedModel === model && <span className="model-option__selected" aria-hidden="true" />}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>

          <button
            className="submit-button"
            type="button"
            onClick={submitPreview}
            disabled={!draft.trim()}
            aria-label="Send message"
            title={draft.trim() ? 'Send message' : 'Write a message first'}
          >
            <ArrowUpIcon className="icon" />
          </button>
        </div>
      </div>
    </section>
  );
}
