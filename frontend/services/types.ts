export interface Player {
  id: string;
  username: string;
  score: number;
  isHost: boolean;
  connected: boolean;
}

export interface Game {
  round: number;
  totalRounds: number;
  turn: number;
  phase: 'drawing' | 'reveal';
  drawerId: string;
  /** Only sent to the drawer, to people who guessed it, and at the reveal. */
  word: string | null;
  hint: string;
  guessed: string[];
  secondsLeft: number;
}

export interface Room {
  roomCode: string;
  players: Player[];
  hostId: string | null;
  status: 'lobby' | 'playing' | 'finished';
  game: Game | null;
}

export interface ChatMessage {
  from: string | null;
  text: string;
  kind: 'chat' | 'private' | 'system' | 'correct';
}

/** Identity for one tab in one room. The token is secret; the id is public. */
export interface Session {
  roomCode: string;
  playerId: string;
  token: string;
}

export type ServerMessage = { type: string; [key: string]: any };
