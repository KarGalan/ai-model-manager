import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import './chatStudio.css';

type API = NonNullable<Window['nexusAPI']>;
type Model = Awaited<ReturnType<API['listModels']>>[number];
type Runtime = Awaited<ReturnType<API['runtimeStatus']>>;
type Hardware = Awaited<ReturnType<API['getHardware']>>;
type Compatibility = Awaited<ReturnType<API['checkCompatibility']>>;
type SavedChat = Awaited<ReturnType<API['listChats']>>[number];
type Message = Awaited<ReturnType<API['getChatMessages']>>['messages'][number];

interface ChatStudioProps {
  newChatSignal?: number;
}

function describeError(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

function ChatStudio({ newChatSignal = 0 }: ChatStudioProps) {
  const [models, setModels] = useState<Model[]>([]);
  const [selectedId, setSelectedId] = useState('');
  const [connected, setConnected] = useState(false);
  const [connectionError, setConnectionError] = useState('Connecting...');
  const [runtime, setRuntime] = useState<Runtime | null>(null);
  const [hardware, setHardware] = useState<Hardware | null>(null);
  const [compatibility, setCompatibility] = useState<Compatibility | null>(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState('');

  const [savedChats, setSavedChats] = useState<SavedChat[]>([]);
  const [historyChoice, setHistoryChoice] = useState('');
  const [chatId, setChatId] = useState<number | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState('');
  const [sending, setSending] = useState(false);
  const [chatError, setChatError] = useState('');
  const messagesEndRef = useRef<HTMLDivElement | null>(null);

  const selectedModel = useMemo(
    () => models.find(model => model.id === selectedId),
    [models, selectedId],
  );

  const loadChats = useCallback(async () => {
    const api = window.nexusAPI;
    if (!api) return;
    try {
      setSavedChats(await api.listChats());
    } catch (error) {
      setChatError(describeError(error));
    }
  }, []);

  const refresh = useCallback(async () => {
    const api = window.nexusAPI;
    if (!api) {
      setConnected(false);
      setConnectionError('Open Nexus-AI in Electron (not in a browser)');
      return;
    }

    try {
      const status = await api.backendStatus();
      setConnected(status.connected);
      if (!status.connected) {
        setConnectionError(status.error ?? 'Backend is unavailable');
        setModels([]);
        setRuntime(null);
        return;
      }

      setConnectionError('');
      const [newModels, newRuntime] = await Promise.all([
        api.listModels(),
        api.runtimeStatus(),
      ]);
      setModels(newModels);
      setRuntime(newRuntime);
      setSelectedId(previous =>
        newModels.some(item => item.id === previous) ? previous : newModels[0]?.id ?? '',
      );
    } catch (error) {
      setConnected(false);
      setConnectionError(describeError(error));
    }
  }, []);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => void refresh(), 2500);
    return () => window.clearInterval(timer);
  }, [refresh]);

  useEffect(() => {
    if (!connected || !window.nexusAPI) return;
    let cancelled = false;
    window.nexusAPI.getHardware()
      .then(info => { if (!cancelled) setHardware(info); })
      .catch(error => { if (!cancelled) setActionError(describeError(error)); });
    return () => { cancelled = true; };
  }, [connected]);

  useEffect(() => {
    if (connected) void loadChats();
  }, [connected, loadChats]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, sending]);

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

  // The sidebar's New chat button sends this signal via App/Workspace.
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
    // Only a new explicit sidebar command should reset this conversation.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [newChatSignal]);

  async function perform(kind: 'install' | 'launch') {
    const api = window.nexusAPI;
    if (!api || !selectedModel || busy || sending) return;

    setBusy(true);
    setActionError('');
    try {
      const action = kind === 'launch' && selectedModel.status === 'Installed'
        ? 'run'
        : 'install';
      const verdict = await api.checkCompatibility(selectedModel.id, action);
      setCompatibility(verdict);

      if (verdict.status === 'Incompatible') {
        setActionError(`Model is incompatible: ${verdict.errors.join('; ')}`);
        return;
      }

      const allowWarnings = verdict.status === 'Warning';
      if (allowWarnings && !window.confirm(
        `Compatibility warnings:\n\n${verdict.warnings.join('\n')}\n\nContinue?`,
      )) return;

      const response = kind === 'install'
        ? await api.installModel(selectedModel.id, allowWarnings)
        : await api.launchModel(selectedModel.id, allowWarnings);
      setRuntime(response);
      await refresh();
    } catch (error) {
      setActionError(describeError(error));
    } finally {
      setBusy(false);
    }
  }

  async function stopModel() {
    if (!window.nexusAPI || busy || sending || runtime?.chat_busy) return;
    setBusy(true);
    setActionError('');
    try {
      const response = await window.nexusAPI.stopModel();
      setRuntime(response);
      await refresh();
    } catch (error) {
      setActionError(describeError(error));
    } finally {
      setBusy(false);
    }
  }

  async function openSavedChat() {
    const api = window.nexusAPI;
    if (!api || sending || busy || !historyChoice) return;
    const id = Number(historyChoice);
    setChatError('');
    try {
      const result = await api.getChatMessages(id);
      const otherRunningModel = runtime?.phase === 'running' &&
        runtime.model_id !== result.chat.model_id;
      if (otherRunningModel) {
        throw new Error('Stop the current model before opening a chat with a different model');
      }
      if (!models.some(model => model.id === result.chat.model_id)) {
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
    const api = window.nexusAPI;
    const content = draft.trim();
    if (!api || !content || !connected || !running || !sameRunningModel ||
        sending || busy || runtime?.chat_busy) return;

    setSending(true);
    setChatError('');
    setDraft('');
    setMessages(previous => [...previous, { role: 'user', content }]);

    try {
      const result = await api.sendMessage(chatId, content);
      setChatId(result.chat_id);
      setMessages(previous => [...previous, result.assistant]);
      await loadChats();
    } catch (error) {
      // The user can retry without losing what they typed.
      setMessages(previous => previous.slice(0, -1));
      setDraft(content);
      setChatError(describeError(error));
    } finally {
      setSending(false);
      await refresh();
    }
  }

  const phase = runtime?.phase ?? 'idle';
  const operationActive = busy || sending || phase === 'installing' ||
    phase === 'starting' || phase === 'stopping';
  const running = phase === 'running';
  const sameRunningModel = runtime?.model_id === selectedId;
  const canSend = connected && running && sameRunningModel &&
    !operationActive && !runtime?.chat_busy;

  return (
    <div className="chat-studio">
      <section className="model-selector" aria-label="LLM model management">
        <div className="nexus-topline">
          <div className="model-badge">
            <span className="dot" style={{ background: connected ? '#22c55e' : '#f59e0b' }} />
            <span>{connected ? 'Python Backend connected' : 'Python Backend offline'}</span>
          </div>
          <button className="nexus-btn secondary" onClick={() => void refresh()}>Refresh</button>
        </div>

        {!connected && <p className="nexus-error">{connectionError}</p>}

        {connected && (
          <>
            <div className="nexus-model-row">
              <label htmlFor="nexus-model-select">Language model</label>
              <select
                id="nexus-model-select"
                value={selectedId}
                onChange={event => {
                  setSelectedId(event.target.value);
                  setCompatibility(null);
                  newChat();
                }}
                disabled={operationActive || running}
              >
                {models.map(model => (
                  <option value={model.id} key={model.id}>
                    {model.name} — {model.status}
                  </option>
                ))}
              </select>
            </div>

            {hardware && (
              <div className="nexus-hardware">
                <strong>Computer:</strong> {hardware.os} · RAM {hardware.memory.total_gib} GiB
                {hardware.gpus.length > 0 && ` · GPU: ${hardware.gpus.map(gpu => gpu.name).join(', ')}`}
              </div>
            )}

            <div className="nexus-actions">
              <button className="nexus-btn secondary" onClick={() => void perform('install')}
                disabled={!selectedModel || operationActive || running || selectedModel?.status === 'Installed'}>
                Install
              </button>
              <button className="nexus-btn primary" onClick={() => void perform('launch')}
                disabled={!selectedModel || operationActive || running}>
                Install &amp; Run
              </button>
              <button className="nexus-btn danger" onClick={() => void stopModel()}
                disabled={!running || operationActive || runtime?.chat_busy}>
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
                {compatibility.errors.map((message, index) => (
                  <p key={`error-${index}`}>{message}</p>
                ))}
                {compatibility.warnings.map((message, index) => (
                  <p key={`warning-${index}`}>{message}</p>
                ))}
              </div>
            )}
            {(actionError || runtime?.error) && (
              <div className="nexus-error" role="alert">{actionError || runtime?.error}</div>
            )}
          </>
        )}
      </section>

      <div className="nexus-history-actions">
        <button className="nexus-btn secondary" onClick={newChat} disabled={sending}>
          + New chat
        </button>
        <select aria-label="Saved chats" value={historyChoice}
          onChange={event => setHistoryChoice(event.target.value)} disabled={!connected || sending}>
          <option value="">Saved chats…</option>
          {savedChats.map(chat => (
            <option key={chat.id} value={chat.id}>
              #{chat.id} · {chat.title} ({chat.model_id})
            </option>
          ))}
        </select>
        <button className="nexus-btn secondary" onClick={() => void openSavedChat()}
          disabled={!historyChoice || sending || !connected}>
          Open chat
        </button>
      </div>
      {chatId !== null && <p className="nexus-chat-caption">Chat #{chatId} · Saved in SQLite</p>}

      <div className="messages-area" role="log" aria-live="polite">
        {messages.length === 0 && (
          <div className="message assistant">
            <div className="assistant-header">Nexus-AI</div>
            <p>{running ? 'Qwen is ready. Send your first message.' :
              'Select an LLM and click Install & Run to start chatting.'}</p>
          </div>
        )}
        {messages.map((message, index) => (
          <div key={`${chatId ?? 'new'}-${index}`} className={`message ${message.role}`}>
            {message.role === 'assistant' && <div className="assistant-header">Nexus-AI</div>}
            <p>{message.content}</p>
          </div>
        ))}
        {sending && <div className="message assistant nexus-typing">Nexus-AI is generating a reply…</div>}
        <div ref={messagesEndRef} />
      </div>

      {chatError && <p className="nexus-error" role="alert">{chatError}</p>}
      <form className="input-area" onSubmit={event => { event.preventDefault(); void sendMessage(); }}>
        <div className="input-wrapper">
          <input
            type="text"
            placeholder={canSend ? 'Message Qwen…' : 'Start a model to send a message'}
            value={draft}
            maxLength={4000}
            onChange={event => setDraft(event.target.value)}
            disabled={!canSend}
            aria-label="Message to LLM"
          />
          <span className="hint">Enter to send</span>
          <button type="submit" className="send-btn" disabled={!canSend || !draft.trim()}>
            {sending ? 'Generating…' : 'Send message'}
          </button>
        </div>
      </form>
    </div>
  );
}

export default ChatStudio;
