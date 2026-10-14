import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import './styles.css';

const exporter = import.meta.env.DEV && new URLSearchParams(window.location.search).get('export') === 'showcase';

async function start() {
  // dev-only page that renders the real sample boards into the landing-page textures
  const Root = exporter ? (await import('./dev/ExportShowcase')).default : App;
  createRoot(document.getElementById('root')!).render(
    <StrictMode>
      <Root />
    </StrictMode>,
  );
}
void start();
