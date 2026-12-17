import type { Session } from './types';

// sessionStorage is per tab, so two tabs are two different players and a
// refresh keeps the same identity.
const key = (roomCode: string) => `scribble:session:${roomCode.toUpperCase()}`;

export function saveSession(session: Session): void {
  sessionStorage.setItem(key(session.roomCode), JSON.stringify(session));
}

export function loadSession(roomCode: string): Session | null {
  try {
    return JSON.parse(sessionStorage.getItem(key(roomCode)) || 'null');
  } catch {
    return null;
  }
}
