import { describe, expect, it, vi } from 'vitest';
import { ApiError, api, readStream } from '../src/api';
import type { ChatResponse } from '../src/types';
const response: ChatResponse = {
  reply: 'Hello café 🌿', model_used: 'gpt-4o-mini', mode: 'demo',
  metrics: { input_tokens: 2, output_tokens: 3, total_tokens: 5, latency_ms: 90, tokens_per_second: 33.3, time_to_first_token_ms: 15 },
  inspector: null, finish_reason: 'stop',
};
function stream(text: string, chunk = 1) {
  const bytes = new TextEncoder().encode(text);
  return new ReadableStream<Uint8Array>({ start(c) { for (let i = 0; i < bytes.length; i += chunk) c.enqueue(bytes.slice(i, i + chunk)); c.close(); } });
}
describe('SSE parser', () => {
  it('preserves split UTF-8 characters and event frames', async () => {
    const onDelta = vi.fn();
    const events = 'data: ' + JSON.stringify({ type: 'delta', text: response.reply }) + '\n\ndata: ' + JSON.stringify({ type: 'done', response }) + '\n\n';
    expect(await readStream(stream(events), onDelta)).toEqual(response);
    expect(onDelta).toHaveBeenCalledWith(response.reply);
  });
  it('handles CRLF, multiple frames and comments', async () => {
    const onDelta = vi.fn();
    const events = ': comment\r\n\r\ndata: {"type":"delta","text":"a"}\r\n\r\ndata: ' + JSON.stringify({ type: 'done', response }) + '\r\n\r\n';
    expect(await readStream(stream(events, 13), onDelta)).toEqual(response);
    expect(onDelta).toHaveBeenCalledWith('a');
  });
  it('propagates in-stream errors', async () => {
    await expect(readStream(stream('data: {"type":"error","error":{"code":"timeout","message":"Timed out","status_code":504}}\n\n'), vi.fn())).rejects.toMatchObject({ status: 504, message: 'Timed out' });
  });
  it('rejects incomplete streams', async () => {
    await expect(readStream(stream('data: {"type":"delta","text":"abc"}\n\n'), vi.fn())).rejects.toThrow('ended before');
  });
  it('rejects malformed events', async () => {
    await expect(readStream(stream('data: not-json\n\n'), vi.fn())).rejects.toThrow();
  });
});
describe('HTTP client', () => {
  it('extracts validation details', async () => {
    const spy = vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(JSON.stringify({ detail: [{ msg: 'Invalid model' }] }), { status: 422 }));
    try { await expect(api.chat({ model: '', temperature: 1, max_output_tokens: 512, messages: [] }, 'test')).rejects.toThrow('Invalid model'); }
    finally { spy.mockRestore(); }
  });
  it('sends the app key and JSON payload', async () => {
    const spy = vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(JSON.stringify(response)));
    const payload = { model: 'gpt-4o-mini', temperature: 0.7, max_output_tokens: 512, messages: [{ role: 'user' as const, content: 'Hello' }] };
    try { expect(await api.chat(payload, 'test-key')).toEqual(response); expect(spy).toHaveBeenCalledWith('/api/chat', expect.objectContaining({ method: 'POST', body: JSON.stringify(payload), headers: { 'Content-Type': 'application/json', 'X-API-Key': 'test-key' } })); }
    finally { spy.mockRestore(); }
  });
  it('reports unauthorized requests as ApiError', async () => {
    const spy = vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response('{}', { status: 401 }));
    try { await expect(api.health()).rejects.toBeInstanceOf(ApiError); }
    finally { spy.mockRestore(); }
  });
  it('explains an HTML response from a misrouted API proxy', async () => {
    const spy = vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response('<html></html>'));
    try { await expect(api.health()).rejects.toThrow('Check the backend URL'); }
    finally { spy.mockRestore(); }
  });
});
