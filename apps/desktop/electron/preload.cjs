const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('electronAPI', {
  ping: () => ipcRenderer.invoke('ping'),
  getAppVersion: () => ipcRenderer.invoke('get-app-version'),
});

// Fixed, narrowly scoped operations. No general-purpose Node.js or HTTP access.
contextBridge.exposeInMainWorld('nexusAPI', {
  backendStatus: () => ipcRenderer.invoke('backend:status'),
  listModels: () => ipcRenderer.invoke('backend:models'),
  getHardware: () => ipcRenderer.invoke('backend:hardware'),
  checkCompatibility: (modelId, action) => ipcRenderer.invoke('backend:compatibility', modelId, action),
  runtimeStatus: () => ipcRenderer.invoke('backend:runtime'),
  installModel: (modelId, allowWarnings = false) => ipcRenderer.invoke('backend:install', modelId, allowWarnings),
  launchModel: (modelId, allowWarnings = false) => ipcRenderer.invoke('backend:launch', modelId, allowWarnings),
  stopModel: () => ipcRenderer.invoke('backend:stop'),
  listChats: () => ipcRenderer.invoke('backend:chats'),
  getChatMessages: (chatId) => ipcRenderer.invoke('backend:chat-messages', chatId),
  sendMessage: (chatId, content) => ipcRenderer.invoke('backend:chat-send', chatId, content),
});
