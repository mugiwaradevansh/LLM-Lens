import { useEffect, useState } from 'react';
import { RefreshCw, Settings2, X } from 'lucide-react';
import { api, ApiError, API_BASE, describeError } from './api';
import Compare from './Compare';
import Playground from './Playground';
import Reference from './Reference';
import type { Health, ModelList, Model } from './types';

type Page = 'compare' | 'playground' | 'reference';
const EMPTY_MODELS: Model[] = [];
const DEMO_KEY = 'demo-local-key';
type KeyCheck = { server: Health; key: string; error?: string };
const pages: { id: Page; name: string }[] = [{ id: 'compare', name: 'Compare' }, { id: 'playground', name: 'Playground' }, { id: 'reference', name: 'API reference' }];
const currentPage = (): Page => pages.find(p => '#' + p.id === location.hash)?.id ?? 'compare';

export default function App() {
  const [page, setPage] = useState<Page>(currentPage);
  const [health, setHealth] = useState<Health | null>(null);
  const [catalog, setCatalog] = useState<ModelList | null>(null);
  const [connection, setConnection] = useState<'checking' | 'online' | 'offline'>('checking');
  const [connectionError, setConnectionError] = useState('');
  const [refresh, setRefresh] = useState(0);
  const [key, setKey] = useState('');
  const [keyCheck, setKeyCheck] = useState<KeyCheck | null>(null);
  const [showSettings, setShowSettings] = useState(false);
  useEffect(() => { const change = () => setPage(currentPage()); window.addEventListener('hashchange', change); return () => window.removeEventListener('hashchange', change); }, []);
  useEffect(() => {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 10000);
    let active = true;
    setConnection('checking'); setConnectionError('');
    Promise.all([api.health(controller.signal), api.models(controller.signal)]).then(([health, models]) => {
      if (!active) return;
      if (health?.service !== 'llm-lens' || health.status !== 'healthy'
          || !['demo', 'live'].includes(health.mode) || health.mode !== models?.mode
          || !Array.isArray(models.models)
          || !models.models.every(model => typeof model?.id === 'string' && typeof model.name === 'string')
          || !models.models.some(model => model.id === models.default_model)) {
        throw new Error('Check the backend URL. The server did not return the expected LLM Lens health and model data.');
      }
      setHealth(health); setCatalog(models); setConnection('online');
    }).catch(e => {
      if (!active) return;
      setConnection('offline'); setHealth(null); setConnectionError(controller.signal.aborted ? 'Connection timed out. Check the backend and try again.' : describeError(e));
    }).finally(() => clearTimeout(timeout));
    return () => { active = false; clearTimeout(timeout); controller.abort(); };
  }, [refresh]);
  const mode = health?.mode ?? null;
  const apiKey = key.trim() || (mode === 'demo' ? DEMO_KEY : '');
  const needsLiveKey = mode === 'live' && (!apiKey || apiKey === DEMO_KEY);
  useEffect(() => {
    if (connection !== 'online' || !health || !apiKey || needsLiveKey) return;
    const controller = new AbortController();
    let active = true;
    const timeout = setTimeout(() => controller.abort(), 10000);
    const debounce = setTimeout(async () => {
      try {
        await api.checkKey(apiKey, controller.signal);
        if (active) setKeyCheck({ server: health, key: apiKey });
      } catch (error) {
        if (!active) return;
        const message = controller.signal.aborted ? 'App key check timed out. Check the connection and try again.'
          : error instanceof ApiError && error.status === 404 ? 'The backend is missing /auth/check. Restart the updated LLM Lens backend and check the connection again.'
          : describeError(error);
        setKeyCheck({ server: health, key: apiKey, error: message });
      } finally {
        clearTimeout(timeout);
      }
    }, 300);
    return () => { active = false; clearTimeout(debounce); clearTimeout(timeout); controller.abort(); };
  }, [connection, health, apiKey, needsLiveKey]);
  const checked = keyCheck?.key === apiKey && keyCheck.server === health ? keyCheck : null;
  const canRun = connection === 'online' && !needsLiveKey && !!checked && !checked.error;
  const keyIssue = connection !== 'online' ? '' : needsLiveKey ? 'Live mode requires the private APP_API_KEY from the backend. Enter it in Connection settings.' : checked?.error || '';
  const connectionHint = {
    checking: 'Checking backend connection…',
    offline: 'Connect the backend to run a query.',
    online: keyIssue || 'Checking app key…',
  }[connection];
  const badge = {
    checking: 'Connecting',
    offline: 'API offline',
    online: canRun ? `${mode === 'demo' ? 'Demo' : 'Live'} API online` : keyIssue ? 'Connection issue' : 'Checking app key',
  }[connection];
  function checkConnection() {
    setRefresh(n => n + 1);
  }
  const props = { models: catalog?.models ?? EMPTY_MODELS, defaultModel: catalog?.default_model ?? '', apiKey, canRun, connectionHint, mode, onKeyRejected: checkConnection };
  return <main className="shell">
    <a className="skip" href="#main-content" onClick={e => { e.preventDefault(); document.getElementById("main-content")?.focus(); }}>Skip to content</a>
    <header className="topbar">
      <a className="brand" href="#compare" aria-label="LLM Lens home"><img src="/lens.svg" width="36" height="36" alt=""/>llm lens</a>
      <nav className="nav" aria-label="Main navigation">{pages.map(p => <a key={p.id} href={'#' + p.id} className={p.id === page ? 'active' : ''} aria-current={p.id === page ? 'page' : undefined}>{p.name}</a>)}</nav>
      <div className="header-actions">
        <button className={`badge ${connection === 'offline' || keyIssue ? 'offline' : ''}`} onClick={checkConnection} disabled={connection === 'checking'} title="Refresh backend status">
          <i className={`dot ${connection === 'checking' ? 'pulse' : ''}`}/>{badge}
        </button>
        <button className="icon-button" aria-label="Connection settings" aria-expanded={showSettings} onClick={() => setShowSettings(s => !s)}><Settings2 size={19}/></button>
      </div>
    </header>
    {showSettings && <section className="connection-panel" aria-label="Connection settings">
      <div className="inspection-top"><h2>Connection settings</h2><button className="icon-button" onClick={() => setShowSettings(false)} aria-label="Close connection settings"><X size={18}/></button></div>
      <div className="connection-grid">
        <div>
          <label className="label" htmlFor="api-key">App API key</label>
          <input id="api-key" type="password" autoComplete="off" value={key} placeholder={mode === 'demo' ? DEMO_KEY : 'Enter your backend app key'} onChange={e => setKey(e.target.value)}/>
          <p className="muted">{mode === 'demo' ? 'Leave blank to use demo-local-key, or enter your backend’s APP_API_KEY.' : 'Use APP_API_KEY from the backend. Keep OPENAI_API_KEY on the server.'}</p>
        </div>
        <div>
          <label className="label">API connection</label><code className="api-address">{API_BASE}</code>
          <button className="quiet" disabled={connection === 'checking'} onClick={checkConnection}><RefreshCw size={14}/> Check connection</button>
        </div>
      </div>
    </section>}
    {(connectionError || keyIssue) && <div className="connection-warning" role="alert">
      <span>{connectionError || keyIssue}</span>
      {keyIssue && !showSettings
        ? <button className="quiet" onClick={() => setShowSettings(true)}>Edit connection</button>
        : <button className="quiet" onClick={checkConnection}><RefreshCw size={14}/> Retry</button>}
    </div>}
    <div id="main-content" tabIndex={-1}>
      <div hidden={page !== 'compare'}><Compare {...props}/></div>
      <div hidden={page !== 'playground'}><Playground {...props}/></div>
      {page === 'reference' && <Reference/>}
    </div>
    <footer className="foot"><span>{mode === 'demo' ? 'Demo responses are simulated. Latency is local; provider token metrics are unavailable.' : mode === 'live' ? 'Live API · metrics reflect individual requests, not benchmarks.' : 'Start the FastAPI backend to run experiments.'}</span><span>LLM Lens · Milestone 01</span></footer>
  </main>;
}
