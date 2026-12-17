'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { WS_URL } from './api';
import type { Room, ServerMessage, Session } from './types';

export type ConnectionState =
  | 'connecting'
  | 'open'
  | 'reconnecting'
  | 'replaced' // the same player connected from somewhere else
  | 'gone'; // the room or this session no longer exists

const FATAL: Record<number, ConnectionState> = { 4000: 'replaced', 4401: 'gone', 4404: 'gone' };

/** One authenticated socket per tab; the server pushes every room change. */
export function useRoomSocket(session: Session | null, onMessage?: (message: ServerMessage) => void) {
  const [room, setRoom] = useState<Room | null>(null);
  const [connection, setConnection] = useState<ConnectionState>('connecting');
  const socketRef = useRef<WebSocket | null>(null);
  const handlerRef = useRef(onMessage);
  handlerRef.current = onMessage;

  useEffect(() => {
    if (!session) return;
    let active = true;
    let attempts = 0;
    let retry: ReturnType<typeof setTimeout>;
    setConnection('connecting');

    const connect = () => {
      const socket = new WebSocket(`${WS_URL}/ws/${session.roomCode}`);
      socketRef.current = socket;

      socket.onopen = () => {
        socket.send(JSON.stringify({ type: 'auth', playerId: session.playerId, token: session.token }));
      };
      socket.onmessage = (event) => {
        if (!active) return;
        const message: ServerMessage = JSON.parse(event.data);
        if (message.type === 'state') {
          // The server replays state and canvas on every connect, so a
          // reconnected client is back in sync without extra requests.
          attempts = 0;
          setRoom(message.room);
          setConnection('open');
        }
        handlerRef.current?.(message);
      };
      socket.onclose = (event) => {
        if (!active) return;
        if (FATAL[event.code]) {
          setConnection(FATAL[event.code]);
          return;
        }
        setConnection('reconnecting');
        retry = setTimeout(connect, Math.min(500 * 2 ** attempts++, 5000));
      };
    };
    connect();

    return () => {
      active = false;
      clearTimeout(retry);
      socketRef.current?.close();
    };
  }, [session]);

  const send = useCallback((message: object) => {
    const socket = socketRef.current;
    if (socket?.readyState !== WebSocket.OPEN) return false;
    socket.send(JSON.stringify(message));
    return true;
  }, []);

  return { room, connection, send };
}
