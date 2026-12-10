import { useCallback, useEffect, useMemo, useState } from 'react';
import './chatStudio.css';

type API = NonNullable<Window['nexusAPI']>;
type Model = Awaited<ReturnType<API['listModels']>>[number];
type Runtime = Awaited<ReturnType<API['runtimeStatus']>>;
type Hardware = Awaited<ReturnType<API['getHardware']>>;
type Compatibility = Awaited<ReturnType<API['checkCompatibility']>>;

function describeError(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

function ChatStudio() {
  const [models, setModels] = useState<Model[]>([]);
  const [selectedId, setSelectedId] = useState('');
  const [connected, setConnected] = useState(false);
  const [connectionError, setConnectionError] = useState('Connecting...');
  const [runtime, setRuntime] = useState<Runtime | null>(null);
  const [hardware, setHardware] = useState<Hardware | null>(null);
  const [compatibility, setCompatibility] = useState<Compatibility | null>(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState('');

  const selectedModel = useMemo(
    () => models.find(model => model.id === selectedId),
    [models, selectedId],
  );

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

  async function perform(kind: 'install' | 'launch') {
    const api = window.nexusAPI;
    if (!api || !selectedModel || busy) return;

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
      )) {
        return;
      }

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
    if (!window.nexusAPI || busy) return;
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

  const phase = runtime?.phase ?? 'idle';
  const operationActive = busy || phase === 'installing' || phase === 'starting' || phase === 'stopping';
  const running = phase === 'running';

  return (
    <div className="chat-studio">
      <section className="model-selector" aria-label="LLM model management">
        <div className="nexus-topline">
          <div className="model-badge">
            <span className="dot" style={{ background: connected ? '#22c55e' : '#f59e0b' }} />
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
                onChange={event => {
                  setSelectedId(event.target.value);
                  setCompatibility(null);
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
              <button
                className="nexus-btn secondary"
                onClick={() => void perform('install')}
                disabled={!selectedModel || operationActive || running || selectedModel?.status === 'Installed'}
              >
                Install
              </button>
              <button
                className="nexus-btn primary"
                onClick={() => void perform('launch')}
                disabled={!selectedModel || operationActive || running}
              >
                Install &amp; Run
              </button>
              <button
                className="nexus-btn danger"
                onClick={() => void stopModel()}
                disabled={!running || busy}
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

      <div className="messages-area">
        <div className="message assistant">
          <div className="assistant-header">Nexus-AI</div>
          <p>
            {running
              ? 'Model is running. The next integration step will connect this chat input to llama.cpp.'
              : 'Select an LLM and start it. Chat messages will be connected in the next step.'}
          </p>
        </div>
      </div>

      <div className="input-area">
        <div className="input-wrapper">
          <button className="attach-btn" disabled title="Attachments will be added later">+</button>
          <input type="text" disabled placeholder="Chat integration is the next step" />
          <span className="hint">LLM management</span>
          <button className="send-btn" disabled>Send message</button>
        </div>
      </div>
    </div>
  );
}

export default ChatStudio;
