const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('nexusAPI', {
  // Статус
  backendStatus: () => ipcRenderer.invoke('backend:status'),

  // Модели
  listModels: () => ipcRenderer.invoke('backend:models'),
  getHardware: () => ipcRenderer.invoke('backend:hardware'),
  checkCompatibility: (modelId, action) =>
    ipcRenderer.invoke('backend:compatibility', modelId, action),
  runtimeStatus: () => ipcRenderer.invoke('backend:runtime'),

  // Действия с моделями
  installModel: (modelId, allowWarnings = false) =>
    ipcRenderer.invoke('backend:install', modelId, allowWarnings),
  launchModel: (modelId, allowWarnings = false) =>
    ipcRenderer.invoke('backend:launch', modelId, allowWarnings),
  stopModel: () => ipcRenderer.invoke('backend:stop'),

  // Чаты
  listChats: () => ipcRenderer.invoke('backend:chats'),
  getChatMessages: (chatId) => ipcRenderer.invoke('backend:chat-messages', chatId),
  sendMessage: (chatId, content) =>
    ipcRenderer.invoke('backend:chat-send', chatId, content),
});