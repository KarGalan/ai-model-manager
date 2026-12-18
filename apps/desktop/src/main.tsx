import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import { NexusProvider } from './context/NexusContext';
import './index.css';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <NexusProvider>
      <App />
    </NexusProvider>
  </StrictMode>
);