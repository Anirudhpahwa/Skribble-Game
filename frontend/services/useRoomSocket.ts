'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { WS_URL } from './api';
import type { Room, ServerMessage, Session } from './types';

export type ConnectionState = 'connecting' | 'open' | 'closed';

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
    const socket = new WebSocket(`${WS_URL}/ws/${session.roomCode}`);
    socketRef.current = socket;
    setConnection('connecting');

    socket.onopen = () => {
      socket.send(JSON.stringify({ type: 'auth', playerId: session.playerId, token: session.token }));
    };
    socket.onmessage = (event) => {
      if (!active) return;
      const message: ServerMessage = JSON.parse(event.data);
      if (message.type === 'state') {
        setRoom(message.room);
        setConnection('open');
      }
      handlerRef.current?.(message);
    };
    socket.onclose = () => {
      if (active) setConnection('closed');
    };

    return () => {
      active = false;
      socket.close();
    };
  }, [session]);

  const send = useCallback((message: object) => {
    const socket = socketRef.current;
    if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify(message));
  }, []);

  return { room, connection, send };
}
