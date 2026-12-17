'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import Canvas from '@/components/Canvas';
import ChatPanel from '@/components/ChatPanel';
import ConnectionBanner from '@/components/ConnectionBanner';
import DrawingToolbar from '@/components/DrawingToolbar';
import GameHeader from '@/components/GameHeader';
import PlayerList from '@/components/PlayerList';
import { api } from '@/services/api';
import { Board } from '@/services/board';
import { loadSession } from '@/services/session';
import { useRoomSocket } from '@/services/useRoomSocket';
import type { ChatMessage, ServerMessage, Session } from '@/services/types';

export default function GameScreen() {
  const router = useRouter();
  const [session, setSession] = useState<Session | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [board] = useState(() => new Board());
  const [color, setColor] = useState('#000000');
  const [size, setSize] = useState(4);
  const [isEraser, setIsEraser] = useState(false);

  const handleMessage = (message: ServerMessage) => {
    if (message.type === 'canvas') board.replace(message.strokes);
    else if (message.type === 'stroke') board.add(message as any);
    else if (message.type === 'undo') board.remove(message.id);
    else if (message.type === 'clear') board.replace([]);
    else if (message.type === 'chat') setMessages((all) => [...all.slice(-99), message as any]);
  };
  const { room, connection, send } = useRoomSocket(session, handleMessage);

  useEffect(() => {
    const roomCode = new URLSearchParams(window.location.search).get('roomCode') ?? '';
    const stored = loadSession(roomCode);
    if (stored) setSession(stored);
    else router.replace(`/?room=${roomCode}`);
  }, [router]);

  // e.g. the server restarted without storage, or the game never began.
  useEffect(() => {
    if (room?.status === 'lobby') router.replace(`/lobby/${room.roomCode}`);
  }, [room, router]);

  if (!room || !room.game) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center p-4">
        <h1 className="text-2xl font-bold">Scribble Arena</h1>
        <div className="mt-4">
          <ConnectionBanner connection={connection} />
          {connection !== 'gone' && <p className="mt-2">Loading game...</p>}
        </div>
      </div>
    );
  }

  const { game } = room;
  const youId = session!.playerId;
  // Never draw while offline: the others would not see it.
  const isDrawer =
    connection === 'open' && room.status === 'playing' && game.phase === 'drawing' && game.drawerId === youId;
  const drawerName = room.players.find((p) => p.id === game.drawerId)?.username ?? 'Someone';
  const ranking = [...room.players].sort((a, b) => b.score - a.score);

  const playAgain = () => api.startGame(session!).catch((err: Error) => setError(err.message));

  return (
    <div className="min-h-screen p-4 flex flex-col lg:flex-row gap-4 items-start justify-center">
      <div className="w-full lg:w-64">
        <PlayerList players={room.players} youId={youId} game={game} />
      </div>

      <div className="w-full max-w-[800px] space-y-3">
        <ConnectionBanner connection={connection} />
        {room.status === 'finished' ? (
          <div className="bg-gray-800 rounded-xl p-6 text-center space-y-4">
            <h2 className="text-2xl font-bold">Game over</h2>
            <ol data-testid="scoreboard" className="space-y-1">
              {ranking.map((player, place) => (
                <li key={player.id}>
                  {place + 1}. {player.username} - {player.score}
                </li>
              ))}
            </ol>
            {room.hostId === youId ? (
              <button onClick={playAgain} className="px-6 py-3 bg-green-600 rounded-lg font-medium hover:bg-green-700">
                Play again
              </button>
            ) : (
              <p className="text-gray-400">Waiting for the host to start another game...</p>
            )}
            {error && <p role="alert" className="text-red-300">{error}</p>}
          </div>
        ) : (
          <GameHeader game={game} drawerName={drawerName} />
        )}

        <Canvas
          board={board}
          color={color}
          size={size}
          isEraser={isEraser}
          disabled={!isDrawer}
          onSegment={(segment) => send({ type: 'stroke', ...segment })}
        />
        {isDrawer && (
          <DrawingToolbar
            color={color}
            onColorChange={(next) => {
              setColor(next);
              setIsEraser(false);
            }}
            brushSize={size}
            onBrushSizeChange={setSize}
            isEraser={isEraser}
            onToggleEraser={() => setIsEraser((on) => !on)}
            onClear={() => send({ type: 'clear' })}
            onUndo={() => send({ type: 'undo' })}
          />
        )}
      </div>

      <div className="w-full lg:w-72">
        <ChatPanel
          messages={messages}
          placeholder={isDrawer ? 'You are drawing' : 'Type your guess...'}
          onSend={(text) => send({ type: 'chat', text })}
        />
      </div>
    </div>
  );
}
