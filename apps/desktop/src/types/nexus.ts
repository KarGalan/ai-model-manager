export type BackendStatus = {
  connected: boolean;
  service?: string;
  error?: string;
};

export type BackendModel = {
  id: string;
  name: string;
  status: string;
  task: string;
  runtime: string;
};

export type HardwareInfo = {
  os: string;
  os_version: string;
  architecture: string;
  cpu: {
    name: string;
    physical_cores: number | null;
    logical_cores: number | null;
  };
  memory: {
    total_gib: number;
    available_gib: number;
  };
  disk: {
    total_gib: number;
    free_gib: number;
  };
  gpus: {
    name: string;
    vram_gib: number | null;
  }[];
};

export type CompatibilityResult = {
  model_id: string;
  action: 'install' | 'run';
  status: 'Compatible' | 'Warning' | 'Incompatible';
  errors: string[];
  warnings: string[];
};

export type RuntimeStatus = {
  phase: 'idle' | 'installing' | 'starting' | 'running' | 'stopping' | 'error';
  model_id: string | null;
  task: 'install' | 'launch' | null;
  backend: string | null;
  device: string | null;
  message: string;
  error: string | null;
  chat_busy: boolean;
};

export type SavedChat = {
  id: number;
  model_id: string;
  title: string;
  created_at: string;
};

export type ChatMessage = {
  role: 'user' | 'assistant';
  content: string;
};

export type ChatHistoryResponse = {
  chat: SavedChat;
  messages: ChatMessage[];
};

export type SendMessageResponse = {
  chat_id: number;
  model_id: string;
  user: ChatMessage;
  assistant: ChatMessage;
};

export type NexusAPI = {
  backendStatus: () => Promise<BackendStatus>;
  listModels: () => Promise<BackendModel[]>;
  getHardware: () => Promise<HardwareInfo>;
  checkCompatibility: (modelId: string, action: 'install' | 'run') => Promise<CompatibilityResult>;
  runtimeStatus: () => Promise<RuntimeStatus>;
  installModel: (modelId: string, allowWarnings?: boolean) => Promise<RuntimeStatus>;
  launchModel: (modelId: string, allowWarnings?: boolean) => Promise<RuntimeStatus>;
  stopModel: () => Promise<RuntimeStatus>;
  listChats: () => Promise<SavedChat[]>;
  getChatMessages: (chatId: number) => Promise<ChatHistoryResponse>;
  sendMessage: (chatId: number | null, content: string) => Promise<SendMessageResponse>;
};

declare global {
  interface Window {
    nexusAPI?: NexusAPI;
  }
}

export {};