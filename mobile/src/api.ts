import { fetch as expoFetch } from 'expo/fetch';

const API_URL = process.env.EXPO_PUBLIC_API_URL ?? 'http://10.0.2.2:8000/api';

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

