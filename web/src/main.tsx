import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import './styles/index.css';

async function bootstrap(): Promise<void> {
  if (import.meta.env.VITE_USE_MOCKS === 'true') {
    const { installMocks } = await import('./mocks/install');
    installMocks();
  }
  createRoot(document.getElementById('root')!).render(
    <StrictMode>
      <App />
    </StrictMode>,
  );
}

void bootstrap();
