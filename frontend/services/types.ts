export interface Player {
  id: string;
  username: string;
  score: number;
  isHost: boolean;
  connected: boolean;
}

export interface Room {
  roomCode: string;
  players: Player[];
  hostId: string | null;
  status: 'lobby' | 'playing' | 'finished';
}

/** Identity for one tab in one room. The token is secret; the id is public. */
export interface Session {
  roomCode: string;
  playerId: string;
  token: string;
}

export type ServerMessage = { type: string; [key: string]: any };
