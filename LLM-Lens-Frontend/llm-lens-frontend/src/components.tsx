import { Check, Copy, GitBranch, SlidersHorizontal } from 'lucide-react';
import { useId, useState } from 'react';
import Markdown from 'react-markdown';
import type { ChatResponse, Generation, Metrics, Model } from './types';
import { formatNumber } from './utils';

export function CopyButton({ text, label = 'Copy' }: { text: string; label?: string }) {
  const [status, setStatus] = useState('');
  async function copy() {
    try { await navigator.clipboard.writeText(text); setStatus('Copied'); }
    catch { setStatus('Copy failed — select text manually'); }
  }
  return <button type="button" className="quiet copy" onClick={copy} title={status || label}>{status === 'Copied' ? <Check size={14}/> : <Copy size={14}/>} <span aria-live="polite">{status || label}</span></button>;
}
export function Branch() {
  return <div className="signal" aria-hidden="true"><svg viewBox="0 0 280 80" preserveAspectRatio="none" fill="none"><path d="M140 0V25Q140 40 126 40H83Q70 40 70 54V80" stroke="#9b8cdf" strokeWidth="1.4"/><path d="M140 0V25Q140 40 154 40H197Q210 40 210 54V80" stroke="#70aaa0" strokeWidth="1.4"/><circle cx="70" cy="76" r="3" fill="#6b59c8"/><circle cx="210" cy="76" r="3" fill="#398376"/></svg><span><GitBranch size={17}/></span></div>;
}
export function ConfigCard({ variant, value, onChange, models, disabled }: { variant: 'a' | 'b' | 'single'; value: Generation; onChange: (value: Generation) => void; models: Model[]; disabled: boolean }) {
  const id = useId(), title = variant === 'a' ? 'Baseline' : variant === 'b' ? 'Variant' : 'Generation settings';
  const update = (patch: Partial<Generation>) => onChange({ ...value, ...patch });
  return <fieldset className={`config ${variant === 'b' ? 'b' : 'a'}`} disabled={disabled}>
    <legend className="sr">{title}</legend>
    <div className="config-title"><span className="letter">{variant === 'single' ? <SlidersHorizontal size={14}/> : variant.toUpperCase()}</span>{title}</div>
    <label className="small-label" htmlFor={id + '-model'}>Model</label>
    <select id={id + '-model'} value={value.model} onChange={e => update({ model: e.target.value })}>
      {!value.model && <option value="">Choose model</option>}
      {models.map(model => <option key={model.id} value={model.id}>{model.name}</option>)}
    </select>
    <div className="dial-line"><output className="dial" htmlFor={id + '-temp'}>{value.temperature.toFixed(1)}</output></div>
    <label className="temp-label" htmlFor={id + '-temp'}>Temperature</label>
    <input className="range" type="range" id={id + '-temp'} min="0" max="2" step="0.1" value={value.temperature} onChange={e => update({ temperature: Number(e.target.value) })} style={{ background: `linear-gradient(to right, var(--accent) ${value.temperature * 50}%, #e9e9f1 ${value.temperature * 50}%)` }}/>
    <label className="small-label" htmlFor={id + '-tokens'}>Max output tokens</label>
    <input id={id + '-tokens'} type="number" min="1" max="2048" step="1" value={Number.isNaN(value.max_output_tokens) ? '' : value.max_output_tokens} onChange={e => update({ max_output_tokens: e.target.valueAsNumber })}/>
  </fieldset>;
}
const metricDefs = [
  { key: 'latency_ms', label: 'Latency', unit: 'ms', digits: 0 },
  { key: 'output_tokens', label: 'Output', unit: 'tok', digits: 0 },
  { key: 'tokens_per_second', label: 'Speed', unit: 't/s', digits: 1 },
] as const;
export function MetricPanel({ metrics, counterpart }: { metrics?: Metrics; counterpart?: Metrics }) {
  return <div className="metric-panel"><div className="metric-row">{metricDefs.map(({ key, label, unit, digits }) => {
    const value = metrics?.[key];
    const max = Math.max(value ?? 0, counterpart?.[key] ?? 0);
    return <div className="metric" key={key}><span>{label}</span><strong>{formatNumber(value, digits)} <small>{value != null && unit}</small></strong><div className="meter" aria-hidden="true"><i style={{ width: value == null || max === 0 ? '0%' : `${value / max * 100}%` }}/></div></div>;
  })}</div></div>;
}
export function ResponseInspector({ response }: { response: ChatResponse }) {
  const info = response.inspector;
  return <div className="inspection-card">
    <div className="inspection-top"><strong>{response.model_used}</strong><span className="mini-tag">{response.mode} mode</span></div>
    <dl className="detail-grid"><div><dt>Input tokens</dt><dd>{formatNumber(response.metrics.input_tokens)}</dd></div><div><dt>Total tokens</dt><dd>{formatNumber(response.metrics.total_tokens)}</dd></div><div><dt>First token</dt><dd>{formatNumber(response.metrics.time_to_first_token_ms, 1)}{response.metrics.time_to_first_token_ms != null ? ' ms' : ''}</dd></div><div><dt>Finish reason</dt><dd>{response.finish_reason ?? '—'}</dd></div></dl>
    {info ? <><dl className="detail-grid"><div><dt>Request ID</dt><dd className="break">{info.request_id}</dd></div><div><dt>Endpoint</dt><dd>{info.endpoint}</dd></div><div><dt>Provider</dt><dd>{info.provider}</dd></div><div><dt>HTTP status</dt><dd>{info.status_code ?? '—'}</dd></div></dl>
      <h3>Execution trace</h3><ol className="trace">{info.trace.map((event, i) => <li key={i}><span>{event.stage.replaceAll('_', ' ')}</span><strong>{formatNumber(event.elapsed_ms, 1)} ms</strong></li>)}</ol>
      <details><summary>Backend request payload</summary><pre>{JSON.stringify(info.payload, null, 2)}</pre></details>
    </> : <p className="muted">No request inspector was returned.</p>}
  </div>;
}
export function ErrorNotice({ message }: { message: string }) {
  return <div className="error-notice" role="alert">{message}</div>;
}

/** Markdown is rendered without raw HTML or remote images. */
export function ResponseContent({ text }: { text: string }) {
  return <div className="response-text markdown"><Markdown skipHtml disallowedElements={['img']} components={{ a: ({children, ...props}) => <a {...props} target="_blank" rel="noopener noreferrer">{children}</a> }}>{text}</Markdown></div>;
}
