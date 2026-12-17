import type { Room, Session } from './types';

export const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
export const WS_URL = API_URL.replace(/^http/, 'ws');

async function request<T>(path: string, body?: object): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, body && {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new Error(typeof error?.detail === 'string' ? error.detail : `Request failed (${response.status})`);
  }
  return response.json();
}

export const api = {
  createRoom: (username: string) => request<Session>('/rooms/create', { username }),
  joinRoom: (roomCode: string, username: string) => request<Session>('/rooms/join', { roomCode, username }),
  getRoom: (roomCode: string) => request<Room>(`/rooms/${encodeURIComponent(roomCode)}`),
  startGame: ({ roomCode, playerId, token }: Session) =>
    request<{ success: boolean }>(`/rooms/${encodeURIComponent(roomCode)}/start`, { playerId, token }),
};
