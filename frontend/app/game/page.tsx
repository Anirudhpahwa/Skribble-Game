'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import Canvas from '@/components/Canvas';
import DrawingToolbar from '@/components/DrawingToolbar';
import PlayerList from '@/components/PlayerList';
import { Board } from '@/services/board';
import { loadSession } from '@/services/session';
import { useRoomSocket } from '@/services/useRoomSocket';
import type { ServerMessage, Session } from '@/services/types';

export default function GameScreen() {
  const router = useRouter();
  const [session, setSession] = useState<Session | null>(null);
  const [board] = useState(() => new Board());
  const [color, setColor] = useState('#000000');
  const [size, setSize] = useState(4);
  const [isEraser, setIsEraser] = useState(false);

  const handleMessage = (message: ServerMessage) => {
    if (message.type === 'canvas') board.replace(message.strokes);
    else if (message.type === 'stroke') board.add(message as any);
    else if (message.type === 'undo') board.remove(message.id);
    else if (message.type === 'clear') board.replace([]);
  };
  const { room, connection, send } = useRoomSocket(session, handleMessage);

  useEffect(() => {
    const roomCode = new URLSearchParams(window.location.search).get('roomCode') ?? '';
    const stored = loadSession(roomCode);
    if (stored) setSession(stored);
    else router.replace(`/?room=${roomCode}`);
  }, [router]);

  if (!room) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center p-4">
        <h1 className="text-2xl font-bold">Scribble Arena</h1>
        <p className="mt-4">{connection === 'closed' ? 'Could not connect to the room.' : 'Loading game...'}</p>
      </div>
    );
  }

  return (
    <div className="min-h-screen p-4 flex flex-col lg:flex-row gap-4 items-start justify-center">
      <div className="w-full lg:w-64">
        <PlayerList players={room.players} youId={session?.playerId} />
      </div>

      <div className="w-full max-w-[800px] space-y-3">
        <Canvas
          board={board}
          color={color}
          size={size}
          isEraser={isEraser}
          onSegment={(segment) => send({ type: 'stroke', ...segment })}
        />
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
      </div>
    </div>
  );
}
