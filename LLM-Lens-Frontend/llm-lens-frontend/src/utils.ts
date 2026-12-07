import type { CompareResponse, Generation, Message } from './types';
export const PROMPTS = [
  { name: 'Caching', text: 'Explain caching in two sentences.' },
  { name: 'Backup vs. sync', text: 'Explain backup vs. sync in two sentences.' },
  { name: 'Code review', text: 'Explain why mutable default arguments in Python can cause bugs. Include a small example.' },
  { name: 'Creative reasoning', text: 'Describe the concept of an API using an analogy from everyday life.' },
];
export function validateMessages(messages: Message[]): string | null {
  if (!messages.some(m => m.role === 'user')) return 'Enter a prompt first.';
  if (messages.length > 50) return 'This conversation has reached 50 messages. Start a new chat.';
  if (messages.some(m => !m.content.trim() || Array.from(m.content).length > 10000)) return 'Each message must contain 1–10,000 characters.';
  if (messages.reduce((total, m) => total + Array.from(m.content).length, 0) > 50000) return 'The conversation exceeds 50,000 characters. Start a new chat.';
  return null;
}
export function validateGeneration(config: Generation): string | null {
  if (!config.model) return 'Choose a model.';
  if (!Number.isFinite(config.temperature) || config.temperature < 0 || config.temperature > 2) return 'Temperature must be between 0 and 2.';
  if (!Number.isInteger(config.max_output_tokens) || config.max_output_tokens < 1 || config.max_output_tokens > 2048) return 'Output token limit must be between 1 and 2,048.';
  return null;
}
export function formatNumber(value: number | null | undefined, digits = 0) {
  return value == null ? '—' : new Intl.NumberFormat('en-US', { maximumFractionDigits: digits }).format(value);
}
export function describeDifference(result: CompareResponse): string {
  const a = result.a.response?.metrics, b = result.b.response?.metrics;
  if (!a || !b) return 'Both variants need successful responses to compare metrics.';
  const diff = b.latency_ms - a.latency_ms;
  const latency = Math.abs(diff) < 0.5 ? 'Both had approximately the same latency' : `B took ${formatNumber(Math.abs(diff))} ms ${diff > 0 ? 'longer' : 'less'}`;
  const tokens = a.output_tokens == null || b.output_tokens == null ? '' : b.output_tokens === a.output_tokens ? ' and used the same number of output tokens' : ` and used ${Math.abs(b.output_tokens - a.output_tokens)} ${b.output_tokens > a.output_tokens ? 'more' : 'fewer'} output tokens`;
  return latency + tokens + '. A single run is not a benchmark.';
}
