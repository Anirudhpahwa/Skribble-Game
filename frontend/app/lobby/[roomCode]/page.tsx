'use client';

import { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import ConnectionBanner from '@/components/ConnectionBanner';
import { api } from '@/services/api';
import { loadSession } from '@/services/session';
import { useRoomSocket } from '@/services/useRoomSocket';
import type { Session } from '@/services/types';

export default function LobbyPage() {
  const router = useRouter();
  const roomCode = String(useParams().roomCode).toUpperCase();
  const [session, setSession] = useState<Session | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isStarting, setIsStarting] = useState(false);
  const { room, connection } = useRoomSocket(session);

  useEffect(() => {
    const stored = loadSession(roomCode);
    if (stored) setSession(stored);
    else router.replace(`/?room=${roomCode}`);
  }, [roomCode, router]);

  useEffect(() => {
    if (room && room.status !== 'lobby') router.push(`/game?roomCode=${room.roomCode}`);
  }, [room, router]);

  const handleStart = async () => {
    if (!session) return;
    setIsStarting(true);
    setError(null);
    try {
      await api.startGame(session);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to start game');
      setIsStarting(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col items-center justify-center bg-gray-900 p-4">
      <div className="w-full max-w-md space-y-6 bg-gray-800 rounded-xl shadow-xl p-6">
        <div className="text-center">
          <h1 className="text-2xl font-bold text-white">Scribble Arena</h1>
          <p className="text-gray-300">Room Code: <span data-testid="room-code">{roomCode}</span></p>
        </div>

        <ConnectionBanner connection={connection} />
        {error && (
          <div role="alert" className="p-3 bg-red-900/20 border border-red-500 text-red-300 rounded-md">
            {error}
          </div>
        )}

        <div>
          <h2 className="text-lg font-semibold text-center mb-2 text-white">Players</h2>
          <ul className="space-y-2">
            {room?.players.map((player) => (
              <li key={player.id} className="flex items-center gap-2 p-2 rounded bg-gray-900/40">
                <span
                  title={player.connected ? 'Online' : 'Offline'}
                  className={`w-2 h-2 rounded-full ${player.connected ? 'bg-green-400' : 'bg-gray-500'}`}
                />
                <span className="flex-1 text-sm">{player.username}</span>
                {player.isHost && <span className="px-1 text-xs rounded bg-yellow-500 text-gray-900">Host</span>}
                {player.id === session?.playerId && <span className="px-1 text-xs rounded bg-blue-500">You</span>}
              </li>
            ))}
          </ul>
        </div>

        {connection === 'gone' ? null : !room ? (
          <p className="text-center text-gray-400">Connecting...</p>
        ) : room.hostId === session?.playerId ? (
          <button
            onClick={handleStart}
            disabled={isStarting || room.players.length < 2}
            className="w-full px-6 py-3 bg-green-600 text-white font-medium rounded-lg hover:bg-green-700 disabled:opacity-50"
          >
            {isStarting ? 'Starting...' : room.players.length < 2 ? 'Waiting for players...' : 'Start Game'}
          </button>
        ) : (
          <p className="text-center text-gray-400">Waiting for host to start the game...</p>
        )}
      </div>
    </div>
  );
}
