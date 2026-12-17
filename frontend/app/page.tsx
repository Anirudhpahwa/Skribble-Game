'use client';

import { FormEvent, useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { api } from '@/services/api';
import { saveSession } from '@/services/session';
import type { Session } from '@/services/types';

export default function LandingPage() {
  const [username, setUsername] = useState('');
  const [roomCode, setRoomCode] = useState('');
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const router = useRouter();

  // Invite links look like /?room=ABC123
  useEffect(() => {
    setRoomCode(new URLSearchParams(window.location.search).get('room') ?? '');
    setUsername(localStorage.getItem('username') ?? '');
  }, []);

  const enter = async (action: () => Promise<Session>) => {
    if (!username.trim()) {
      setError('Please enter a username');
      return;
    }
    setIsBusy(true);
    setError(null);
    try {
      const session = await action();
      localStorage.setItem('username', username.trim());
      saveSession(session);
      router.push(`/lobby/${session.roomCode}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong');
      setIsBusy(false);
    }
  };

  const handleJoin = (event: FormEvent) => {
    event.preventDefault();
    if (!roomCode.trim()) {
      setError('Please enter a room code');
      return;
    }
    enter(() => api.joinRoom(roomCode.trim().toUpperCase(), username.trim()));
  };

  const inputClass =
    'px-4 py-2 bg-gray-700 border border-gray-600 rounded-md text-white placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500';

  return (
    <div className="min-h-screen flex flex-col items-center justify-center bg-gray-900 p-4">
      <div className="w-full max-w-md space-y-6 bg-gray-800 rounded-xl shadow-xl p-6">
        <h1 className="text-4xl font-bold text-white">Scribble Arena</h1>
        <div>
          <label htmlFor="username" className="block text-sm font-medium text-gray-300 mb-2">Username</label>
          <input
            id="username"
            value={username}
            maxLength={20}
            onChange={(e) => setUsername(e.target.value)}
            placeholder="Enter your username"
            className={`w-full ${inputClass}`}
          />
        </div>

        <button
          onClick={() => enter(() => api.createRoom(username.trim()))}
          disabled={isBusy}
          className="w-full px-6 py-3 bg-blue-600 text-white font-medium rounded-lg hover:bg-blue-700 transition-colors disabled:opacity-50"
        >
          Create Room
        </button>

        <form onSubmit={handleJoin} className="flex gap-2">
          <input
            aria-label="Room code"
            value={roomCode}
            onChange={(e) => setRoomCode(e.target.value)}
            placeholder="Room code"
            className={`flex-1 min-w-0 ${inputClass}`}
          />
          <button
            type="submit"
            disabled={isBusy}
            className="px-4 py-2 bg-green-600 text-white font-medium rounded-lg hover:bg-green-700 transition-colors disabled:opacity-50"
          >
            Join
          </button>
        </form>

        {error && (
          <div role="alert" className="p-3 bg-red-900/20 border border-red-500 text-red-300 rounded-md">
            {error}
          </div>
        )}
      </div>
    </div>
  );
}
