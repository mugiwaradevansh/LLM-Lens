import type { ChatRequest, ChatResponse, CompareRequest, CompareResponse, Health, ModelList, StreamEvent } from './types';

export const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '');
export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); this.name = 'ApiError'; }
}
function errorMessage(data: unknown, status: number): string {
  if (status === 401) return 'The backend rejected the app key. Enter the running backend’s APP_API_KEY in Connection settings.';
  if (typeof data === 'object' && data !== null && 'detail' in data) {
    const detail = data.detail;
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail)) return detail.map(item => String(item.msg || 'Invalid field')).join('; ');
  }
  return `Request failed (HTTP ${status}).`;
}
async function request(path: string, options?: RequestInit): Promise<Response> {
  const response = await fetch(API_BASE + path, { ...options, cache: 'no-store' });
  if (!response.ok) {
    const data: unknown = await response.json().catch(() => null);
    throw new ApiError(response.status, errorMessage(data, response.status));
  }
  return response;
}
async function requestJson<T>(path: string, options: RequestInit): Promise<T> {
  const response = await request(path, options);
  try {
    return await response.json();
  } catch (error) {
    if (error instanceof SyntaxError) throw new Error('Expected JSON from LLM Lens. Check the backend URL and the /api proxy.');
    throw error;
  }
}
function post(body: unknown, key: string, signal?: AbortSignal): RequestInit {
  return { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-API-Key': key }, body: JSON.stringify(body), signal };
}
export const api = {
  health: (signal?: AbortSignal) => requestJson<Health>('/health', { signal }),
  models: (signal?: AbortSignal) => requestJson<ModelList>('/models', { signal }),
  checkKey: async (key: string, signal?: AbortSignal): Promise<void> => {
    const response = await request('/auth/check', { headers: { 'X-API-Key': key }, signal });
    if (response.status !== 204) throw new Error('Unexpected key check response. Check the backend URL and the /api proxy.');
  },
  compare: (body: CompareRequest, key: string, signal?: AbortSignal) => requestJson<CompareResponse>('/compare', post(body, key, signal)),
  chat: (body: ChatRequest, key: string, signal?: AbortSignal) => requestJson<ChatResponse>('/chat', post(body, key, signal)),
  stream: async (body: ChatRequest, key: string, onDelta: (text: string) => void, signal?: AbortSignal): Promise<ChatResponse> => {
    const response = await request('/chat/stream', post(body, key, signal));
    if (!response.body) throw new Error('The response has no stream.');
    if (!response.headers.get('content-type')?.includes('text/event-stream')) throw new Error('Expected an event stream from the backend.');
    return readStream(response.body, onDelta);
  },
};

/** Decode UTF-8 incrementally and preserve frames split across arbitrary network chunks. */
export async function readStream(body: ReadableStream<Uint8Array>, onDelta: (text: string) => void): Promise<ChatResponse> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  function consume(frame: string): ChatResponse | undefined {
    const data = frame.split(/\r?\n/).filter(line => line.startsWith('data:')).map(line => line.slice(5).replace(/^ /, '')).join('\n');
    if (!data) return;
    const event = JSON.parse(data) as StreamEvent;
    if (event.type === 'delta') onDelta(event.text);
    else if (event.type === 'error') throw new ApiError(event.error.status_code, event.error.message);
    else if (event.type === 'done') return event.response;
  }
  try {
    while (true) {
      const { value, done } = await reader.read();
      buffer += done ? decoder.decode() : decoder.decode(value, { stream: true });
      let match: RegExpExecArray | null;
      while ((match = /\r?\n\r?\n/.exec(buffer))) {
        const frame = buffer.slice(0, match.index);
        buffer = buffer.slice(match.index + match[0].length);
        const result = consume(frame);
        if (result) return result;
      }
      if (done) {
        const result = buffer.trim() ? consume(buffer) : undefined;
        if (result) return result;
        throw new Error('The stream ended before a complete response arrived. Try again.');
      }
    }
  } finally {
    await reader.cancel().catch(() => undefined);
    reader.releaseLock();
  }
}
export function describeError(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof TypeError) return 'Could not connect to the backend. Check that it is running and the API URL is correct.';
  return error instanceof Error ? error.message : 'Something went wrong. Try again.';
}
