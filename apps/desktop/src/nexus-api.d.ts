export {};

type BackendStatus = {
  connected: boolean;
  service?: string;
  error?: string;
};

type BackendModel = {
  id: string;
  name: string;
  status: string;
  task: string;
  runtime: string;
};

type HardwareInfo = {
  os: string;
  os_version: string;
  architecture: string;
  cpu: { name: string; physical_cores: number | null; logical_cores: number | null };
  memory: { total_gib: number; available_gib: number };
  disk: { total_gib: number; free_gib: number };
  gpus: { name: string; vram_gib: number | null }[];
};

type CompatibilityResult = {
  model_id: string;
  action: 'install' | 'run';
  status: 'Compatible' | 'Warning' | 'Incompatible';
  errors: string[];
  warnings: string[];
};

type RuntimeStatus = {
  phase: 'idle' | 'installing' | 'starting' | 'running' | 'stopping' | 'error';
  model_id: string | null;
  task: 'install' | 'launch' | null;
  backend: string | null;
  device: string | null;
  message: string;
  error: string | null;
};

declare global {
  interface Window {
    nexusAPI?: {
      backendStatus: () => Promise<BackendStatus>;
      listModels: () => Promise<BackendModel[]>;
      getHardware: () => Promise<HardwareInfo>;
      checkCompatibility: (modelId: string, action: 'install' | 'run') => Promise<CompatibilityResult>;
      runtimeStatus: () => Promise<RuntimeStatus>;
      installModel: (modelId: string, allowWarnings?: boolean) => Promise<RuntimeStatus>;
      launchModel: (modelId: string, allowWarnings?: boolean) => Promise<RuntimeStatus>;
      stopModel: () => Promise<RuntimeStatus>;
    };
  }
}
