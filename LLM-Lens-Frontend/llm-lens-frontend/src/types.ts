export type Mode = 'demo' | 'live';
export type Health = { status: string; service: string; version: string; mode: Mode };
export type Model = { id: string; name: string; supports_temperature: boolean };
export type ModelList = { default_model: string; models: Model[]; mode: Mode };
export type QueryProps = {
  models: Model[];
  defaultModel: string;
  apiKey: string;
  canRun: boolean;
  connectionHint: string;
  mode: Mode | null;
  onKeyRejected: () => void;
};
export type Message = { role: 'system' | 'user' | 'assistant'; content: string };
export type Generation = { model: string; temperature: number; max_output_tokens: number };
export type ChatRequest = Generation & { messages: Message[] };
export type CompareRequest = { messages: Message[]; a: Generation; b: Generation };
export type Metrics = {
  input_tokens: number | null; output_tokens: number | null; total_tokens: number | null;
  latency_ms: number; time_to_first_token_ms: number | null; tokens_per_second: number | null;
};
export type Inspector = {
  request_id: string; endpoint: string; provider: string; mode: Mode;
  payload: Record<string, unknown>; status_code: number | null;
  trace: { stage: string; elapsed_ms: number }[];
};
export type ChatResponse = {
  reply: string; model_used: string; metrics: Metrics; mode: Mode;
  inspector: Inspector | null; finish_reason: string | null;
};
export type ErrorDetail = { code: string; message: string; status_code: number };
export type CompareResult = { response: ChatResponse | null; error: ErrorDetail | null };
export type CompareResponse = { a: CompareResult; b: CompareResult; elapsed_ms: number };
export type StreamEvent =
  | { type: 'delta'; text: string }
  | { type: 'done'; response: ChatResponse }
  | { type: 'error'; error: ErrorDetail };
