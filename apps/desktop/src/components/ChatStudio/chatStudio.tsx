import { useEffect, useMemo, useRef, useState } from 'react';
import { useNexus } from '../../context/NexusContext';
import type { ChatMessage, CompatibilityResult } from '../../types/nexus';
import './ChatStudio.css';

interface ChatStudioProps {
  newChatSignal?: number;
}

function describeError(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

function ChatStudio({ newChatSignal = 0 }: ChatStudioProps) {
  const {
    api,
    connected,
    connectionError,
    models,
    runtime,
    hardware,
    savedChats,
    refresh,
    loadChats,
  } = useNexus();

  const [selectedId, setSelectedId] = useState('');
  const [compatibility, setCompatibility] = useState<CompatibilityResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState('');

  const [historyChoice, setHistoryChoice] = useState('');
  const [chatId, setChatId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState('');
  const [sending, setSending] = useState(false);
  const [chatError, setChatError] = useState('');
  const messagesEndRef = useRef<HTMLDivElement | null>(null);

  const selectedModel = useMemo(
    () => models.find((model) => model.id === selectedId),
    [models, selectedId]
  );

  // Автовыбор первой модели
  useEffect(() => {
    if (models.length > 0 && !selectedId) {
      setSelectedId(models[0].id);
    }
  }, [models, selectedId]);

  // Скролл вниз при новых сообщениях
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, sending]);

  // Сигнал "New chat" из сайдбара
  useEffect(() => {
    if (newChatSignal === 0) return;
    if (sending) {
      setChatError('Wait for the reply before creating a new chat');
      return;
    }
    setChatId(null);
    setMessages([]);
    setDraft('');
    setChatError('');
    setHistoryChoice('');
  }, [newChatSignal, sending]);

  function newChat() {
    if (sending) {
      setChatError('Wait for the current reply before creating a new chat');
      return;
    }
    setChatId(null);
    setMessages([]);
    setDraft('');
    setChatError('');
    setHistoryChoice('');
  }

  async function perform(kind: 'install' | 'launch') {
    if (!api || !selectedModel || busy || sending) return;

    setBusy(true);
    setActionError('');
    try {
      const action = kind === 'launch' && selectedModel.status === 'Installed' ? 'run' : 'install';
      const verdict = await api.checkCompatibility(selectedModel.id, action);
      setCompatibility(verdict);

      if (verdict.status === 'Incompatible') {
        setActionError(`Model is incompatible: ${verdict.errors.join('; ')}`);
        return;
      }

      const allowWarnings = verdict.status === 'Warning';
      if (
        allowWarnings &&
        !window.confirm(`Compatibility warnings:\n\n${verdict.warnings.join('\n')}\n\nContinue?`)
      ) {
        return;
      }

      if (kind === 'install') {
        await api.installModel(selectedModel.id, allowWarnings);
      } else {
        await api.launchModel(selectedModel.id, allowWarnings);
      }
      await refresh();
    } catch (error) {
      setActionError(describeError(error));
    } finally {
      setBusy(false);
    }
  }

  async function stopModel() {
    if (!api || busy || sending || runtime?.chat_busy) return;
    setBusy(true);
    setActionError('');
    try {
      await api.stopModel();
      await refresh();
    } catch (error) {
      setActionError(describeError(error));
    } finally {
      setBusy(false);
    }
  }

  async function openSavedChat() {
    if (!api || sending || busy || !historyChoice) return;
    const id = Number(historyChoice);
    setChatError('');
    try {
      const result = await api.getChatMessages(id);
      const otherRunningModel =
        runtime?.phase === 'running' && runtime.model_id !== result.chat.model_id;

      if (otherRunningModel) {
        throw new Error('Stop the current model before opening a chat with a different model');
      }
      if (!models.some((model) => model.id === result.chat.model_id)) {
        throw new Error('This chat belongs to a model no longer present in the catalog');
      }

      setSelectedId(result.chat.model_id);
      setChatId(result.chat.id);
      setMessages(result.messages);
      setDraft('');
    } catch (error) {
      setChatError(describeError(error));
    }
  }

  async function sendMessage() {
    if (!api) return;
    const content = draft.trim();
    if (!content || !connected || !running || !sameRunningModel || sending || busy || runtime?.chat_busy) {
      return;
    }

    setSending(true);
    setChatError('');
    setDraft('');
    setMessages((prev) => [...prev, { role: 'user', content }]);

    try {
      const result = await api.sendMessage(chatId, content);
      setChatId(result.chat_id);
      setMessages((prev) => [...prev, result.assistant]);
      await loadChats();
    } catch (error) {
      setMessages((prev) => prev.slice(0, -1));
      setDraft(content);
      setChatError(describeError(error));
    } finally {
      setSending(false);
      await refresh();
    }
  }

  const phase = runtime?.phase ?? 'idle';
  const operationActive =
    busy || sending || phase === 'installing' || phase === 'starting' || phase === 'stopping';
  const running = phase === 'running';
  const sameRunningModel = runtime?.model_id === selectedId;
  const canSend =
    connected && running && sameRunningModel && !operationActive && !runtime?.chat_busy;

  return (
    <div className="chat-studio">
      <section className="model-selector" aria-label="LLM model management">
        <div className="nexus-topline">
          <div className="model-badge">
            <span
              className="dot"
              style={{ background: connected ? '#22c55e' : '#f59e0b' }}
            />
            <span>{connected ? 'Python Backend connected' : 'Python Backend offline'}</span>
          </div>
          <button className="nexus-btn secondary" onClick={() => void refresh()}>
            Refresh
          </button>
        </div>

        {!connected && <p className="nexus-error">{connectionError}</p>}

        {connected && (
          <>
            <div className="nexus-model-row">
              <label htmlFor="nexus-model-select">Language model</label>
              <select
                id="nexus-model-select"
                value={selectedId}
                onChange={(e) => {
                  setSelectedId(e.target.value);
                  setCompatibility(null);
                  newChat();
                }}
                disabled={operationActive || running}
              >
                {models.map((model) => (
                  <option value={model.id} key={model.id}>
                    {model.name} — {model.status}
                  </option>
                ))}
              </select>
            </div>

            {hardware && (
              <div className="nexus-hardware">
                <strong>Computer:</strong> {hardware.os} · RAM {hardware.memory.total_gib} GiB
                {hardware.gpus.length > 0 &&
                  ` · GPU: ${hardware.gpus.map((g) => g.name).join(', ')}`}
              </div>
            )}

            <div className="nexus-actions">
              <button
                className="nexus-btn secondary"
                onClick={() => void perform('install')}
                disabled={
                  !selectedModel ||
                  operationActive ||
                  running ||
                  selectedModel?.status === 'Installed'
                }
              >
                Install
              </button>
              <button
                className="nexus-btn primary"
                onClick={() => void perform('launch')}
                disabled={!selectedModel || operationActive || running}
              >
                Install & Run
              </button>
              <button
                className="nexus-btn danger"
                onClick={() => void stopModel()}
                disabled={!running || operationActive || runtime?.chat_busy}
              >
                Stop model
              </button>
            </div>

            <div className="nexus-runtime-status" role="status">
              <strong>Runtime:</strong> {phase}
              {runtime?.message && ` · ${runtime.message}`}
              {running && runtime?.backend && ` · ${runtime.backend}`}
              {running && runtime?.device && ` · ${runtime.device}`}
              {runtime?.model_id && ` · ${runtime.model_id}`}
            </div>

            {compatibility && (
              <div className="nexus-compatibility">
                <strong>Compatibility: {compatibility.status}</strong>
                {compatibility.errors.map((msg, i) => (
                  <p key={`error-${i}`}>{msg}</p>
                ))}
                {compatibility.warnings.map((msg, i) => (
                  <p key={`warning-${i}`}>{msg}</p>
                ))}
              </div>
            )}

            {(actionError || runtime?.error) && (
              <div className="nexus-error" role="alert">
                {actionError || runtime?.error}
              </div>
            )}
          </>
        )}
      </section>

      <div className="nexus-history-actions">
        <button className="nexus-btn secondary" onClick={newChat} disabled={sending}>
          + New chat
        </button>
        <select
          aria-label="Saved chats"
          value={historyChoice}
          onChange={(e) => setHistoryChoice(e.target.value)}
          disabled={!connected || sending}
        >
          <option value="">Saved chats…</option>
          {savedChats.map((chat) => (
            <option key={chat.id} value={chat.id}>
              #{chat.id} · {chat.title} ({chat.model_id})
            </option>
          ))}
        </select>
        <button
          className="nexus-btn secondary"
          onClick={() => void openSavedChat()}
          disabled={!historyChoice || sending || !connected}
        >
          Open chat
        </button>
      </div>

      {chatId !== null && (
        <p className="nexus-chat-caption">Chat #{chatId} · Saved in SQLite</p>
      )}

      <div className="messages-area" role="log" aria-live="polite">
        {messages.length === 0 && (
          <div className="message assistant">
            <div className="assistant-header">Nexus-AI</div>
            <p>
              {running
                ? 'Model is ready. Send your first message.'
                : 'Select an LLM and click Install & Run to start chatting.'}
            </p>
          </div>
        )}

        {messages.map((message, index) => (
          <div key={`${chatId ?? 'new'}-${index}`} className={`message ${message.role}`}>
            {message.role === 'assistant' && (
              <div className="assistant-header">Nexus-AI</div>
            )}
            <p>{message.content}</p>
          </div>
        ))}

        {sending && (
          <div className="message assistant nexus-typing">
            Nexus-AI is generating a reply…
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {chatError && (
        <p className="nexus-error" role="alert">
          {chatError}
        </p>
      )}

      <form
        className="input-area"
        onSubmit={(e) => {
          e.preventDefault();
          void sendMessage();
        }}
      >
        <div className="input-wrapper">
          <input
            type="text"
            placeholder={canSend ? 'Message the model…' : 'Start a model to send a message'}
            value={draft}
            maxLength={4000}
            onChange={(e) => setDraft(e.target.value)}
            disabled={!canSend}
            aria-label="Message to LLM"
          />
          <span className="hint">Enter to send</span>
          <button
            type="submit"
            className="send-btn"
            disabled={!canSend || !draft.trim()}
          >
            {sending ? 'Generating…' : 'Send message'}
          </button>
        </div>
      </form>
    </div>
  );
}

export default ChatStudio;