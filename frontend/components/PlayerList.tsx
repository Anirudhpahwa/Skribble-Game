import type { Game, Player } from '@/services/types';

interface PlayerListProps {
  players: Player[];
  youId?: string;
  game?: Game | null;
}

export default function PlayerList({ players, youId, game }: PlayerListProps) {
  return (
    <div className="bg-gray-800 rounded-xl shadow-lg p-4">
      <h2 className="text-lg font-semibold text-center mb-2">Players</h2>
      <ul className="space-y-2">
        {players.map((player) => (
          <li
            key={player.id}
            className={`flex items-center gap-2 p-2 rounded ${game?.guessed.includes(player.id) ? 'bg-green-900/40' : 'bg-gray-900/40'}`}
          >
            <span className={`w-2 h-2 rounded-full ${player.connected ? 'bg-green-400' : 'bg-gray-500'}`} />
            <span className="flex-1 text-sm truncate">
              {player.username}
              {player.id === youId && ' (you)'}
              {player.id === game?.drawerId && ' ✏️'}
            </span>
            <span data-testid={`score-${player.username}`} className="text-sm font-medium">
              {player.score}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
