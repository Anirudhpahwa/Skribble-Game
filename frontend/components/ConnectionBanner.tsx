import type { ConnectionState } from '@/services/useRoomSocket';

const MESSAGES: Partial<Record<ConnectionState, string>> = {
  reconnecting: 'Connection lost. Reconnecting...',
  replaced: 'You opened this game in another tab. Continue there, or reload to play here.',
  gone: 'This room no longer exists.',
};

export default function ConnectionBanner({ connection }: { connection: ConnectionState }) {
  const message = MESSAGES[connection];
  if (!message) return null;
  return (
    <div role="alert" className="p-3 bg-red-900/40 border border-red-500 text-red-200 rounded-md text-center">
      {message}
      {connection === 'gone' && (
        <a href="/" className="ml-2 underline">
          Back to start
        </a>
      )}
    </div>
  );
}
