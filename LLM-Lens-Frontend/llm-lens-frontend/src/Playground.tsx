import { useEffect, useRef, useState } from 'react';
import { ArrowUp, Braces, MessageSquare, Plus, Square } from 'lucide-react';
import { api, ApiError, describeError } from './api';
import { ConfigCard, CopyButton, ErrorNotice, MetricPanel, ResponseContent, ResponseInspector } from './components';
import type { ChatResponse, Generation, Message, QueryProps } from './types';
import { PROMPTS, validateGeneration, validateMessages } from './utils';

export default function Playground({ models, defaultModel, apiKey, canRun, connectionHint, mode, onKeyRejected }: QueryProps) {
  const [config, setConfig] = useState<Generation>({ model: defaultModel, temperature: 0.7, max_output_tokens: 512 });
  const [messages, setMessages] = useState<Message[]>([]);
  const [prompt, setPrompt] = useState('');
  const [system, setSystem] = useState('');
  const [stream, setStream] = useState(true);
  const [partial, setPartial] = useState('');
  const [pending, setPending] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [last, setLast] = useState<ChatResponse | null>(null);
  const [inspect, setInspect] = useState(false);
  const current = useRef<AbortController | null>(null);
  const conversation = useRef<HTMLDivElement>(null);
  const follow = useRef(true);
  useEffect(() => { if (follow.current && conversation.current) conversation.current.scrollTop = conversation.current.scrollHeight; }, [partial, pending, messages]);
  useEffect(() => { setConfig(c => models.some(m => m.id === c.model) ? c : { ...c, model: defaultModel }); }, [models, defaultModel]);
  useEffect(() => () => current.current?.abort(), []);
  async function send() {
    if (current.current || !prompt.trim() || !canRun) return;
    const turn: Message = { role: 'user', content: prompt };
    const next = [...messages, turn];
    const request = { ...config, messages: [...(system.trim() ? [{ role: 'system' as const, content: system }] : []), ...next] };
    const invalid = validateMessages(request.messages) || validateGeneration(config);
    if (invalid) { setError(invalid); return; }
    if (request.messages.length === 50) { setError('Leave room for the next assistant message. Start a new chat.'); return; }
    const controller = new AbortController(); current.current = controller;
    follow.current = true; setBusy(true); setPending(prompt); setPrompt(''); setPartial(''); setError(''); setInspect(false);
    try {
      const response = stream ? await api.stream(request, apiKey, text => { if (!controller.signal.aborted) setPartial(p => p + text); }, controller.signal) : await api.chat(request, apiKey, controller.signal);
      if (controller.signal.aborted) { setPrompt(turn.content); setError('Request stopped. Your prompt is ready to retry.'); return; }
      setMessages([...next, { role: 'assistant', content: response.reply }]); setLast(response);
    } catch (e) {
      setPrompt(turn.content);
      setError(controller.signal.aborted ? 'Request stopped. Your prompt is ready to retry.' : describeError(e));
      if (!controller.signal.aborted && e instanceof ApiError && e.status === 401) onKeyRejected();
    } finally {
      if (current.current === controller) { current.current = null; setBusy(false); setPending(''); setPartial(''); }
    }
  }
  function clear() { setMessages([]); setPrompt(''); setError(''); setLast(null); setInspect(false); }
  return <>
    <div className="heading"><div><h1>Playground</h1><p>Explore a model, one conversation at a time.</p></div><button className="quiet" disabled={busy} onClick={clear}><Plus size={16}/> New chat</button></div>
    <div className="layout">
      <aside className="setup"><h2>Model settings</h2><p className="sub">Choose how your model generates a response.</p><ConfigCard variant="single" value={config} onChange={setConfig} models={models} disabled={busy}/>
        <label className="label system-label" htmlFor="system">System instruction <small>Optional</small></label><textarea className="system-box" id="system" rows={4} maxLength={10000} placeholder="You are a helpful assistant…" value={system} disabled={busy} onChange={e => setSystem(e.target.value)}/>
        <label className="toggle-row"><span><strong>Stream responses</strong><small>Watch the answer arrive as it generates.</small></span><input type="checkbox" role="switch" checked={stream} disabled={busy} onChange={e => setStream(e.target.checked)}/></label>
        <p className="setup-note">{mode === 'demo' ? 'Demo mode · no provider charges' : mode === 'live' ? 'Live mode · provider usage applies' : 'Backend not connected'}</p>
      </aside>
      <section className="results chat-panel">
        <div className="result-top"><div><h2>Conversation</h2><p className="sub">{config.model || 'Choose a model'} · {stream ? 'Streaming' : 'Standard response'}</p></div><span className="status" role="status"><i className={`dot ${busy ? 'pulse' : ''}`}/>{busy ? 'Generating…' : 'Ready'}</span></div>
        <div className="conversation" ref={conversation} onScroll={e => { const el = e.currentTarget; follow.current = el.scrollHeight - el.scrollTop - el.clientHeight < 90; }}>
          {!messages.length && !pending && <div className="chat-empty"><div className="chat-symbol"><MessageSquare size={28} strokeWidth={1.4}/></div><h2>Every answer starts with a question.</h2><p>Try a prompt or make up your own.</p><div className="suggestions">{PROMPTS.slice(0,3).map(p => <button className="quiet" key={p.name} onClick={() => setPrompt(p.text)}>{p.name}<span>↗</span></button>)}</div></div>}
          {messages.map((m, i) => <MessageBubble key={i} role={m.role} content={m.content}/>)}
          {pending && <><MessageBubble role="user" content={pending}/><MessageBubble role="assistant" content={partial || 'Waiting for the model…'} streaming/></>}
        </div>
        {error && <div className="chat-alert"><ErrorNotice message={error}/></div>}
        <form className="composer" onSubmit={e => { e.preventDefault(); void send(); }}>
          <textarea aria-label="Chat message" rows={3} maxLength={10000} value={prompt} disabled={busy} placeholder="Ask anything…" onChange={e => setPrompt(e.target.value)} onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); void send(); } }}/>
          <div className="compose-foot"><span>{!canRun ? connectionHint : 'Enter to send · Shift + Enter for a new line'}</span>{busy ? <button key="stop" type="button" className="send cancel" onClick={e => { e.preventDefault(); current.current?.abort(); }} aria-label="Stop generation"><Square size={18}/></button> : <button key="send" type="submit" aria-label="Send message" className="send" disabled={!canRun || !prompt.trim()}><ArrowUp size={21}/></button>}</div>
        </form>
        {last && <><div className="play-metrics"><div className="inspection-top"><strong>Latest completed response</strong><button className="quiet" aria-expanded={inspect} onClick={() => setInspect(!inspect)}><Braces size={15}/> {inspect ? 'Hide inspector' : 'Inspect request'}</button></div><MetricPanel metrics={last.metrics}/></div>{inspect && <div className="inspector"><ResponseInspector response={last}/></div>}</>}
      </section>
    </div>
  </>;
}
function MessageBubble({ role, content, streaming = false }: { role: Message['role']; content: string; streaming?: boolean }) {
  return <article className={`message ${role}`}><div className="message-head"><span className="message-avatar">{role === 'user' ? 'You' : <img src="/lens.svg" alt="" width="25" height="25"/>}</span><strong>{role === 'user' ? 'You' : 'LLM Lens'}</strong>{!streaming && <CopyButton text={content}/>}</div>{role === "assistant" && !streaming ? <ResponseContent text={content}/> : <div className="response-text">{content}{streaming && <span className="typing-caret"/>}</div>}</article>;
}
