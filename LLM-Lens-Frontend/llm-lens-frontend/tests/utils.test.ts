import { expect, it } from 'vitest';
import { formatNumber, validateGeneration, validateMessages } from '../src/utils';
it('rejects empty and whitespace-only prompts', () => {
  expect(validateMessages([])).toBeTruthy();
  expect(validateMessages([{ role: 'user', content: '   ' }])).toBeTruthy();
});
it('accepts valid user messages', () => {
  expect(validateMessages([{ role: 'user', content: 'Hello' }])).toBeNull();
});
it('rejects oversized conversations', () => {
  expect(validateMessages(Array.from({ length: 51 }, () => ({ role: 'user' as const, content: 'x' })))).toBeTruthy();
  expect(validateMessages(Array.from({ length: 6 }, () => ({ role: 'user' as const, content: 'x'.repeat(10000) })))).toBeTruthy();
});
it('validates temperature and token ranges', () => {
  expect(validateGeneration({ model: 'gpt-4o-mini', temperature: 2, max_output_tokens: 2048 })).toBeNull();
  expect(validateGeneration({ model: 'gpt-4o-mini', temperature: 3, max_output_tokens: 512 })).toBeTruthy();
  expect(validateGeneration({ model: 'gpt-4o-mini', temperature: 1, max_output_tokens: NaN })).toBeTruthy();
});
it('distinguishes missing metrics from zero', () => {
  expect(formatNumber(null)).toBe('—'); expect(formatNumber(0)).toBe('0');
});
