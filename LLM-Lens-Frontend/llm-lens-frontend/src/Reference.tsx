import { ArrowUpRight } from 'lucide-react';
import { API_BASE } from './api';
import { CopyButton } from './components';
const endpoints = [
  { method: 'GET', path: '/health', description: 'Check API availability, version and demo/live mode.' },
  { method: 'GET', path: '/models', description: 'Discover supported models and the backend default.' },
  { method: 'GET', path: '/auth/check', description: 'Verify the app API key without generating a response.' },
  { method: 'POST', path: '/chat', description: 'Generate one complete response with metrics.' },
  { method: 'POST', path: '/chat/stream', description: 'Receive incremental text as server-sent events, followed by final metrics.' },
  { method: 'POST', path: '/compare', description: 'Run two independent configurations against the same messages.' },
];
const sample = JSON.stringify({ messages: [{ role: 'user', content: 'Explain caching in two sentences.' }], a: { model: 'gpt-4o-mini', temperature: 0.2, max_output_tokens: 512 }, b: { model: 'gpt-4o-mini', temperature: 1.2, max_output_tokens: 512 } }, null, 2);
export default function Reference() {
  return <><div className="heading"><div><h1>API reference</h1><p>Understand the contract behind every request.</p></div><a className="quiet" href={API_BASE + '/docs'} target="_blank" rel="noreferrer">Open Swagger UI <ArrowUpRight size={15}/></a></div>
    <div className="reference-grid"><section className="setup"><h2>Endpoints</h2><p className="sub">FastAPI · REST and streaming</p><div className="endpoints">{endpoints.map(e => <article key={e.path}><div><span className={`method ${e.method.toLowerCase()}`}>{e.method}</span><code>{e.path}</code></div><p>{e.description}</p></article>)}</div></section>
    <section className="setup"><div className="inspection-top"><h2>Example comparison</h2><CopyButton text={sample} label="Copy JSON"/></div><p className="sub">POST /compare · Content-Type: application/json</p><pre>{sample}</pre><h3>Authentication</h3><p className="muted">POST requests require the <code>X-API-Key</code> header. Use your backend app key, not your provider key. Public health and model endpoints require no key.</p><h3>Response metrics</h3><p className="muted">Latency, tokens, time to first token, generation speed and execution trace. Missing metrics are displayed as unavailable, not zero.</p><h3>Streaming protocol</h3><p className="muted">The stream returns JSON SSE events: <code>delta</code>, <code>done</code> or <code>error</code>.</p></section></div></>;
}
