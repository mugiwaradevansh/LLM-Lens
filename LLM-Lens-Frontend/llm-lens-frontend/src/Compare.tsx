import { useEffect, useRef, useState } from 'react';
import { ArrowRight, Braces, Play, RotateCcw, Square, TrendingUp } from 'lucide-react';
import { api, ApiError, describeError } from './api';
import { Branch, ConfigCard, CopyButton, ErrorNotice, MetricPanel, ResponseContent, ResponseInspector } from './components';
import type { CompareRequest, CompareResponse, CompareResult, Generation, QueryProps } from './types';
import { describeDifference, formatNumber, PROMPTS, validateGeneration, validateMessages } from './utils';

const defaults = (model: string, temperature: number): Generation => ({ model, temperature, max_output_tokens: 512 });

export default function Compare({ models, defaultModel, apiKey, canRun, connectionHint, mode, onKeyRejected }: QueryProps) {
  const [prompt, setPrompt] = useState(PROMPTS[0].text);
  const [a, setA] = useState(defaults(defaultModel, 0.2));
  const [b, setB] = useState(defaults(defaultModel, 1.2));
  const [result, setResult] = useState<CompareResponse | null>(null);
  const [submitted, setSubmitted] = useState<CompareRequest | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [inspect, setInspect] = useState(false);
  const [cancelled, setCancelled] = useState(false);
  const current = useRef<AbortController | null>(null);
  useEffect(() => { setA(c => models.some(m => m.id === c.model) ? c : { ...c, model: defaultModel }); setB(c => models.some(m => m.id === c.model) ? c : { ...c, model: defaultModel }); }, [defaultModel, models]);
  useEffect(() => () => current.current?.abort(), []);
  const payload: CompareRequest = { messages: [{ role: 'user', content: prompt }], a, b };
  const stale = !!submitted && JSON.stringify(payload) !== JSON.stringify(submitted);
  async function run() {
    if (current.current || !canRun) return;
    const invalid = validateMessages(payload.messages) || validateGeneration(a) || validateGeneration(b);
    if (invalid) { setError(invalid); return; }
    const controller = new AbortController(); current.current = controller;
    setError(''); setBusy(true); setCancelled(false); setResult(null); setInspect(false); setSubmitted(payload);
    try { const data = await api.compare(payload, apiKey, controller.signal); if (!controller.signal.aborted) setResult(data); else setCancelled(true); }
    catch (e) {
      if (controller.signal.aborted) setCancelled(true);
      else {
        setError(describeError(e));
        if (e instanceof ApiError && e.status === 401) onKeyRejected();
      }
    }
    finally { if (current.current === controller) { current.current = null; setBusy(false); } }
  }
  function reset() {
    setPrompt(PROMPTS[0].text); setA(defaults(defaultModel, 0.2)); setB(defaults(defaultModel, 1.2));
    setResult(null); setSubmitted(null); setError(''); setCancelled(false); setInspect(false);
  }
  const displayed = submitted ?? payload;
  const complete = result && result.a.response && result.b.response;
  const status = busy ? 'Running comparison…' : result ? complete ? 'Comparison complete' : result.a.response || result.b.response ? 'Partial result' : 'Both requests failed' : cancelled ? 'Cancelled' : error ? 'Run failed' : 'Ready to run';
  return <>
    <div className="heading"><div><h1>Compare responses</h1><p>Find out how changing one parameter shapes an LLM's response.</p></div><button className="quiet" onClick={reset} disabled={busy}><RotateCcw size={15}/> Reset experiment</button></div>
    <div className="layout">
      <form className="setup" onSubmit={event => { event.preventDefault(); void run(); }}>
        <h2>Experiment setup</h2><p className="sub">Send identical inputs to two configurations.</p>
        <label className="label" htmlFor="preset">Shared prompt</label>
        <select id="preset" className="prompt-select" value={PROMPTS.find(p => p.text === prompt)?.name ?? ''} disabled={busy} onChange={e => { const preset = PROMPTS.find(p => p.name === e.target.value); if (preset) setPrompt(preset.text); }}><option value="">Custom prompt</option>{PROMPTS.map(p => <option key={p.name} value={p.name}>{p.name} · example</option>)}</select>
        <div className="prompt-box"><textarea aria-label="Shared prompt text" value={prompt} onChange={e => setPrompt(e.target.value)} maxLength={10000} rows={4} disabled={busy} placeholder="Ask both models the same question…"/><span className="count">{formatNumber(prompt.length)} / 10,000 characters</span></div>
        <Branch/>
        <div className="config-pair"><ConfigCard variant="a" value={a} onChange={setA} models={models} disabled={busy}/><ConfigCard variant="b" value={b} onChange={setB} models={models} disabled={busy}/></div>
        {busy ? <button key="stop" type="button" className="run cancel" onClick={e => { e.preventDefault(); current.current?.abort(); }}><Square size={15}/> Stop comparison</button> : <button key="run" className="run" type="submit" disabled={!canRun || !prompt.trim()}><Play size={16}/> Run comparison</button>}
        <p className="setup-note">{!canRun ? connectionHint : mode === 'demo' ? 'Demo mode · no provider charges' : 'Live mode · two provider requests'}</p>
      </form>
      <section className="results" aria-busy={busy}>
        <div className="result-top"><div><h2>Side-by-side results</h2><p className="sub">{displayed.a.model === displayed.b.model ? 'Same model, independent configurations' : 'Two models, one shared prompt'}</p></div><span className={`status ${error || (result && !complete) ? 'warn' : ''}`} role="status"><i className={`dot ${busy ? 'pulse' : ''}`}/>{status}</span></div>
        {stale && result && <div className="stale-note">Settings changed. Results below belong to the previous experiment.</div>}
        {error && <ErrorNotice message={error}/>}
        {(!error || result) && <div className="comparison">
          <Variant letter="A" config={displayed.a} result={result?.a} other={result?.b} busy={busy}/>
          <Variant letter="B" config={displayed.b} result={result?.b} other={result?.a} busy={busy}/>
        </div>}
        <div className="summary"><div className="summary-text"><span className="summary-icon"><TrendingUp size={17}/></span><div><strong>Observed difference</strong><p>{result ? describeDifference(result) : 'Run your experiment to compare latency, tokens and generation speed.'}</p>{result && <p>Combined elapsed time: {formatNumber(result.elapsed_ms, 1)} ms · {(result.a.response ?? result.b.response)?.mode === 'demo' ? 'Demo measurements' : 'Backend measurements'}</p>}</div></div>
          <button className="quiet" onClick={() => setInspect(!inspect)} aria-expanded={inspect} aria-controls="compare-inspector" disabled={!submitted || busy}><Braces size={15}/> {inspect ? 'Hide inspector' : 'Inspect request'}</button>
        </div>
        {inspect && <div className="inspector" id="compare-inspector"><div className="inspection-top"><strong>POST /compare</strong><CopyButton text={JSON.stringify(submitted, null, 2)} label="Copy JSON"/></div><pre>{JSON.stringify(submitted, null, 2)}</pre><div className="inspection-grid">{(['a','b'] as const).map(key => result?.[key].response ? <ResponseInspector key={key} response={result[key].response!}/> : null)}</div></div>}
      </section>
    </div>
  </>;
}
function Variant({ letter, config, result, other, busy }: { letter: 'A' | 'B'; config: Generation; result?: CompareResult; other?: CompareResult; busy: boolean }) {
  const response = result?.response;
  return <article className={`variant ${letter.toLowerCase()}`}>
    <div className="variant-head"><span className="letter">{letter}</span><div><strong>{letter === 'A' ? 'Baseline' : 'Variant'}</strong><small>{response?.model_used || config.model || 'Choose a model'}</small></div><span className="temp-pill">{config.temperature.toFixed(1)} temp</span></div>
    <div className="answer">{busy ? <div className="skeleton" aria-label="Waiting for response"><i/><i/><i/><i/></div> : response ? <><ResponseContent text={response.reply}/><div className="answer-actions"><span className="mini-tag">{response.mode === 'demo' ? 'Demo response' : 'Live response'}</span><CopyButton key={response.reply} text={response.reply}/></div></> : result?.error ? <ErrorNotice message={result.error.message}/> : <div className="empty-answer"><span className="empty-mark"><ArrowRight size={19}/></span><strong>Awaiting response</strong><p>This configuration’s answer will appear here after you run the experiment.</p></div>}</div>
    <MetricPanel metrics={response?.metrics} counterpart={other?.response?.metrics}/>
  </article>;
}
