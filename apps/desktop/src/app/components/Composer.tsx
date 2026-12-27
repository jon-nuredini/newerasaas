import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import type { KeyboardEvent as ReactKeyboardEvent } from 'react';
import { ArrowUpIcon, ModelIcon, PaperclipIcon } from '../icons';
import {
  cancelIntelligenceTurn,
  listenIntelligenceEvents,
  readIntelligenceEvaluationLifecycle,
  startControlledEvaluationTurn,
  startIntelligenceTurn,
} from '../workspaceApi';
import type {
  IntelligenceEventEnvelope,
  IntelligenceFailureEnvelope,
  PreparedDevelopmentEvaluation,
  EvaluationLifecycleEvidence,
} from '../workspaceApi';

type ConversationMessage = { role: 'user' | 'assistant'; text: string };
type ConversationSignal = IntelligenceEventEnvelope | IntelligenceFailureEnvelope;

const SAFE_FAILURE_MESSAGES: Record<string, string> = {
  intelligence_unavailable: 'The intelligence service is unavailable.',
  evaluation_scenario_unavailable: 'This validation scenario is no longer enabled.',
  evaluation_activation_invalid: 'This validation request could not be validated.',
  unavailable: 'The provider is temporarily unavailable.',
  timeout: 'The response timed out.',
  invalid_response: 'The provider response could not be validated.',
  unsupported_capability: 'The provider cannot complete this request.',
  rate_limited: 'The request limit was reached.',
  internal: 'The response could not be completed.',
};

function safeFailureNotice(code: string | null | undefined, correlationId: string | null | undefined) {
  const message = code && Object.hasOwn(SAFE_FAILURE_MESSAGES, code)
    ? SAFE_FAILURE_MESSAGES[code]
    : undefined;
  const summary = message ?? 'The response could not be completed.';
  return correlationId
    ? `${summary} Reference ${correlationId.slice(0, 8)}.`
    : `${summary} Try again.`;
}

export function Composer({
  organizationId,
  onNotice,
  preparedEvaluation,
  onEvaluationConsumed,
  onLifecycleAvailable,
}: {
  organizationId: string;
  onNotice: (message: string) => void;
  preparedEvaluation?: PreparedDevelopmentEvaluation | null;
  onEvaluationConsumed?: () => void;
  onLifecycleAvailable?: (evidence: EvaluationLifecycleEvidence) => void;
}) {
  const [draft, setDraft] = useState('');
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [activeRequest, setActiveRequest] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  const [cloudEnabled, setCloudEnabled] = useState(false);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const requestRef = useRef<string | null>(null);
  const unlistenRef = useRef<(() => void) | null>(null);
  const organizationRef = useRef(organizationId);
  organizationRef.current = organizationId;
  const evaluationRunRef = useRef(false);
  const runContextRef = useRef<{ runId: string; correlationId: string } | null>(null);
  const [evaluationActivationId, setEvaluationActivationId] = useState<string | null>(null);

  useEffect(() => {
    if (!preparedEvaluation) return;
    setDraft(preparedEvaluation.prompt);
    setEvaluationActivationId(preparedEvaluation.activation_id);
  }, [preparedEvaluation]);

  const resizeTextarea = useCallback(() => {
    const textarea = textareaRef.current;
    if (!textarea) return;
    textarea.style.height = 'auto';
    const maxHeight = Math.max(52, Math.min(window.innerHeight * 0.42, 320));
    const requiredHeight = textarea.scrollHeight;
    textarea.style.height = Math.min(requiredHeight, maxHeight) + 'px';
    textarea.style.overflowY = requiredHeight > maxHeight + 1 ? 'auto' : 'hidden';
  }, []);

  useLayoutEffect(resizeTextarea, [draft, resizeTextarea]);

  useEffect(() => {
    window.addEventListener('resize', resizeTextarea);
    return () => window.removeEventListener('resize', resizeTextarea);
  }, [resizeTextarea]);

  useEffect(() => {
    setMessages([]);
    setDraft('');
    setCloudEnabled(false);
    setEvaluationActivationId(null);
    evaluationRunRef.current = false;
    runContextRef.current = null;
    setActiveRequest(null);
    requestRef.current = null;
    return () => {
      const request = requestRef.current;
      if (import.meta.env.DEV && request) {
        void cancelIntelligenceTurn(request).catch(() => undefined);
      }
      unlistenRef.current?.();
      unlistenRef.current = null;
    };
  }, [organizationId]);

  const appendDelta = useCallback((text: string) => {
    if (!text) return;
    setMessages((current) => {
      const last = current.at(-1);
      if (last?.role === 'assistant') {
        return [...current.slice(0, -1), { ...last, text: last.text + text }];
      }
      return [...current, { role: 'assistant', text }];
    });
  }, []);

  const finishRequest = useCallback(() => {
    requestRef.current = null;
    setActiveRequest(null);
    evaluationRunRef.current = false;
    runContextRef.current = null;
    unlistenRef.current?.();
    unlistenRef.current = null;
  }, []);

  function handleSignal(signal: ConversationSignal, expectedRequest: string) {
    if (signal.request_id !== expectedRequest) return;
    if ('event' in signal) {
      const event = signal.event;
      runContextRef.current = { runId: event.run_id, correlationId: event.correlation_id };
      if (event.kind === 'text_delta' && typeof event.text === 'string') {
        appendDelta(event.text);
      } else if (event.kind === 'terminal') {
        const shouldReadLifecycle = evaluationRunRef.current;
        const runId = event.run_id;
        const correlationId = event.correlation_id;
        finishRequest();
        if (shouldReadLifecycle) {
          const requestedOrganizationId = organizationId;
          void (async () => {
            let lastEvidence: EvaluationLifecycleEvidence | null = null;
            for (const delay of [80, 160, 320]) {
              await new Promise((resolve) => window.setTimeout(resolve, delay));
              if (organizationRef.current !== requestedOrganizationId) return;
              try {
                const evidence = await readIntelligenceEvaluationLifecycle(
                  requestedOrganizationId,
                  runId,
                  correlationId,
                );
                lastEvidence = evidence;
                if (evidence.backend_cleanup_completed) {
                  onLifecycleAvailable?.(evidence);
                  return;
                }
              } catch {
                // The authenticated, read-only lifecycle endpoint may lag stream closure.
              }
            }
            if (lastEvidence && organizationRef.current === requestedOrganizationId) {
              onLifecycleAvailable?.(lastEvidence);
            }
          })();
        }
        if (event.evaluation_scenario_id) {
          onNotice(event.evaluation_passed === true
            ? `Development evaluation ${event.evaluation_scenario_id}: PASS.`
            : `Development evaluation ${event.evaluation_scenario_id}: ${event.evaluation_outcome ?? 'BLOCKED'}.`);
        }
        if (event.status && event.status !== 'completed' && event.status !== 'cancelled') {
          onNotice(safeFailureNotice(event.error_code, event.correlation_id));
        }
      }
    } else {
      finishRequest();
      onNotice(safeFailureNotice(signal.code, signal.correlation_id));
    }
  }

  async function submitMessage() {
    const message = draft.trim();
    if (!message || starting || activeRequest) return;
    if (!import.meta.env.DEV) {
      onNotice('Cloud intelligence is unavailable in this build. Your message was not sent.');
      return;
    }
    if (!cloudEnabled) {
      onNotice('Cloud is off. Select Cloud before sending. Your message stayed here.');
      return;
    }
    setStarting(true);
    setDraft('');
    setMessages((current) => [...current, { role: 'user', text: message }]);
    let requestId: string | null = null;
    const queued: ConversationSignal[] = [];
    const requestedOrganizationId = organizationId;
    try {
      const unlisten = await listenIntelligenceEvents(
        (event) => {
          if (organizationRef.current !== requestedOrganizationId) return;
          if (requestId) handleSignal(event, requestId);
          else queued.push(event);
        },
        (failure) => {
          if (organizationRef.current !== requestedOrganizationId) return;
          if (requestId) handleSignal(failure, requestId);
          else queued.push(failure);
        },
      );
      unlistenRef.current = unlisten;
      requestId = evaluationActivationId
        ? await startControlledEvaluationTurn(organizationId, message, evaluationActivationId)
        : await startIntelligenceTurn(organizationId, message);
      if (evaluationActivationId) {
        evaluationRunRef.current = true;
        setEvaluationActivationId(null);
        onEvaluationConsumed?.();
      }
      if (organizationRef.current !== requestedOrganizationId) {
        void cancelIntelligenceTurn(requestId).catch(() => undefined);
        unlisten();
        return;
      }
      requestRef.current = requestId;
      setActiveRequest(requestId);
      for (const signal of queued) handleSignal(signal, requestId);
    } catch {
      unlistenRef.current?.();
      unlistenRef.current = null;
      requestRef.current = null;
      setMessages((current) => current.slice(0, -1));
      setDraft(message);
      onNotice('The message was not sent. Check the backend connection and try again.');
    } finally {
      setStarting(false);
    }
  }

  function stopResponse() {
    const request = requestRef.current;
    if (!import.meta.env.DEV || !request) return;
    if (evaluationRunRef.current) {
      const context = runContextRef.current;
      if (!context) return;
      void cancelIntelligenceTurn(request, {
        organizationId,
        runId: context.runId,
        correlationId: context.correlationId,
      }).catch(() => {
        finishRequest();
        onNotice('The evaluation could not confirm cancellation. Recovery remains unavailable.');
      });
      return;
    }
    void cancelIntelligenceTurn(request).catch(() => undefined);
    finishRequest();
  }

  function handleInputKeyDown(event: ReactKeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing && draft.trim()) {
      event.preventDefault();
      void submitMessage();
    }
  }

  return (
    <section className="composer-region" aria-label="Conversation composer">
      <div className="conversation-messages" aria-live="polite" aria-label="Conversation">
        {messages.map((message, index) => (
          <p className={`conversation-message conversation-message--${message.role}`} key={`${index}-${message.role}`}>
            {message.text}
          </p>
        ))}
        {(starting || activeRequest) && <p className="conversation-status" role="status">Generating response…</p>}
      </div>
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
          disabled={Boolean(activeRequest)}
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
                className={'model-button' + (cloudEnabled ? ' is-selected' : '')}
                type="button"
                aria-pressed={cloudEnabled}
                aria-label={cloudEnabled ? 'Disable Cloud requests' : 'Enable Cloud requests'}
                disabled={!import.meta.env.DEV}
                onClick={() => {
                  setCloudEnabled((enabled) => !enabled);
                  onNotice(cloudEnabled
                    ? 'Cloud requests are off for this conversation.'
                    : 'Cloud requests are on for this conversation. Keep validation input synthetic.');
                }}
              >
                <ModelIcon className="icon" />
                <span>{import.meta.env.DEV ? (cloudEnabled ? 'Cloud on' : 'Cloud off') : 'Unavailable'}</span>
              </button>
            </div>
          </div>
          <button
            className="submit-button"
            type="button"
            onClick={activeRequest ? stopResponse : () => void submitMessage()}
            disabled={!activeRequest && (!draft.trim() || starting || !cloudEnabled)}
            aria-label={activeRequest ? 'Stop response' : 'Send message'}
            title={activeRequest ? 'Stop response' : draft.trim() ? 'Send message' : 'Write a message first'}
          >
            {activeRequest ? 'Stop' : <ArrowUpIcon className="icon" />}
          </button>
        </div>
      </div>
    </section>
  );
}
