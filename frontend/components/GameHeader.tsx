'use client';

import { useEffect, useState } from 'react';
import type { Game } from '@/services/types';

/** Counts down from what the server last reported, so client clocks don't matter. */
function useCountdown(game: Game) {
  const [left, setLeft] = useState(game.secondsLeft);
  useEffect(() => {
    const end = performance.now() + game.secondsLeft * 1000;
    const tick = () => setLeft(Math.max(0, (end - performance.now()) / 1000));
    tick();
    const timer = setInterval(tick, 250);
    return () => clearInterval(timer);
  }, [game]);
  return Math.ceil(left);
}

export default function GameHeader({ game, drawerName }: { game: Game; drawerName: string }) {
  const seconds = useCountdown(game);
  return (
    <div className="bg-gray-800 rounded-xl px-6 py-3 flex items-center justify-between gap-4">
      <div className="font-bold whitespace-nowrap">
        Round {game.round}/{game.totalRounds}
      </div>
      <div className="text-center">
        <div data-testid="word" className="text-2xl font-mono tracking-wide">
          {game.word ?? game.hint}
        </div>
        <div className="text-sm text-gray-400">
          {game.phase === 'reveal' ? 'Turn over' : `${drawerName} is drawing`}
        </div>
      </div>
      <div data-testid="timer" className="text-2xl font-mono">
        {seconds}s
      </div>
    </div>
  );
}
