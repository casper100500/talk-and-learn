import { fetch as expoFetch } from 'expo/fetch';

import { serverAddress } from './serverAddress';

const API_URL = serverAddress(process.env.EXPO_PUBLIC_API_URL ?? 'http://10.0.2.2:8000/api');

export function apiUrl(path: string): string {
  return `${API_URL}${path}`;
}

function readError(data: unknown): string {
  if (!data || typeof data !== 'object') return 'Something went wrong.';
  const values = Object.values(data as Record<string, unknown>).flat();
  const first = values[0];
  return typeof first === 'string' ? first : 'Something went wrong.';
}

export async function api<T>(path: string, options: RequestInit = {}, token?: string): Promise<T> {
  const response = await expoFetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Token ${token}` } : {}),
      ...options.headers,
    },
  });
  const data = response.status === 204 ? null : await response.json();
  if (!response.ok) throw new Error(readError(data));
  return data as T;
}

export async function apiForm<T>(path: string, body: FormData, token: string): Promise<T> {
  const response = await expoFetch(`${API_URL}${path}`, {
    method: 'POST',
    headers: { Authorization: `Token ${token}` },
    body,
  });
  const data = await response.json();
  if (!response.ok) throw new Error(readError(data));
  return data as T;
}


/**
 * POST whose answer arrives as lines of JSON while the server is still working:
 * onEvent gets each line at once. An {"type": "error"} line ends it with that error.
 */
export async function apiStream<T extends { type: string }>(
  path: string,
  body: unknown,
  token: string,
  onEvent: (event: T) => void,
): Promise<void> {
  const response = await expoFetch(`${API_URL}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Token ${token}` },
    body: JSON.stringify(body),
  });
  if (!response.ok) throw new Error(readError(await response.json()));
  if (!response.body) throw new Error('Something went wrong.');
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let waiting = '';
  const read = (line: string) => {
    if (!line.trim()) return;
    const event = JSON.parse(line) as T & { detail?: string };
    if (event.type === 'error') throw new Error(event.detail || 'Something went wrong.');
    onEvent(event);
  };
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    const lines = (waiting + decoder.decode(value, { stream: true })).split('\n');
    waiting = lines.pop() ?? '';
    lines.forEach(read);
  }
  read(waiting);
}
