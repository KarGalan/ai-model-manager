import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import type {
  BackendModel,
  BackendStatus,
  HardwareInfo,
  NexusAPI,
  RuntimeStatus,
  SavedChat,
} from '../types/nexus';

type NexusContextValue = {
  api: NexusAPI | null;
  connected: boolean;
  connectionError: string;
  models: BackendModel[];
  runtime: RuntimeStatus | null;
  hardware: HardwareInfo | null;
  savedChats: SavedChat[];
  refresh: () => Promise<void>;
  loadChats: () => Promise<void>;
};

const NexusContext = createContext<NexusContextValue | null>(null);

export function NexusProvider({ children }: { children: ReactNode }) {
  const [connected, setConnected] = useState(false);
  const [connectionError, setConnectionError] = useState('Connecting...');
  const [models, setModels] = useState<BackendModel[]>([]);
  const [runtime, setRuntime] = useState<RuntimeStatus | null>(null);
  const [hardware, setHardware] = useState<HardwareInfo | null>(null);
  const [savedChats, setSavedChats] = useState<SavedChat[]>([]);

  const api = useMemo(() => window.nexusAPI ?? null, []);

  const refresh = useCallback(async () => {
    if (!api) {
      setConnected(false);
      setConnectionError('Open the app in Electron (not in a browser)');
      return;
    }

    try {
      const status: BackendStatus = await api.backendStatus();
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
    } catch (error) {
      setConnected(false);
      setConnectionError(error instanceof Error ? error.message : String(error));
    }
  }, [api]);

  const loadChats = useCallback(async () => {
    if (!api || !connected) return;
    try {
      const chats = await api.listChats();
      setSavedChats(chats);
    } catch (error) {
      console.error('Failed to load chats:', error);
    }
  }, [api, connected]);

  // Первичная загрузка + периодический опрос
  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => void refresh(), 2500);
    return () => window.clearInterval(timer);
  }, [refresh]);

  // Загрузка hardware один раз при подключении
  useEffect(() => {
    if (!connected || !api) return;

    let cancelled = false;
    api.getHardware()
      .then((info) => {
        if (!cancelled) setHardware(info);
      })
      .catch(console.error);

    return () => {
      cancelled = true;
    };
  }, [connected, api]);

  // Загрузка списка чатов при подключении
  useEffect(() => {
    if (connected) void loadChats();
  }, [connected, loadChats]);

  const value: NexusContextValue = {
    api,
    connected,
    connectionError,
    models,
    runtime,
    hardware,
    savedChats,
    refresh,
    loadChats,
  };

  return (
    <NexusContext.Provider value={value}>
      {children}
    </NexusContext.Provider>
  );
}

export function useNexus() {
  const context = useContext(NexusContext);
  if (!context) {
    throw new Error('useNexus must be used within NexusProvider');
  }
  return context;
}