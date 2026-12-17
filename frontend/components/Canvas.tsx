'use client';

import { PointerEvent, useRef } from 'react';
import { BOARD_HEIGHT, BOARD_WIDTH, Board, Stroke } from '@/services/board';

interface CanvasProps {
  board: Board;
  color: string;
  size: number;
  /** Receives every piece of a stroke drawn on this client. */
  onSegment: (segment: Stroke) => void;
}

export default function Canvas({ board, color, size, onSegment }: CanvasProps) {
  const strokeRef = useRef<string | null>(null);

  const emit = (event: PointerEvent<HTMLCanvasElement>) => {
    const rect = event.currentTarget.getBoundingClientRect();
    // The element is scaled to fit the screen; send board coordinates.
    const x = ((event.clientX - rect.left) * BOARD_WIDTH) / rect.width;
    const y = ((event.clientY - rect.top) * BOARD_HEIGHT) / rect.height;
    const segment: Stroke = { id: strokeRef.current!, color, size, points: [[x, y]] };
    board.add(segment);
    onSegment(segment);
  };

  return (
    <canvas
      ref={board.attach}
      width={BOARD_WIDTH}
      height={BOARD_HEIGHT}
      data-testid="board"
      className="block w-full h-auto bg-white rounded-xl shadow-lg cursor-crosshair touch-none"
      onPointerDown={(event) => {
        if (event.button !== 0) return;
        event.currentTarget.setPointerCapture(event.pointerId);
        strokeRef.current = Math.random().toString(36).slice(2, 12);
        emit(event);
      }}
      onPointerMove={(event) => strokeRef.current && emit(event)}
      onPointerUp={() => (strokeRef.current = null)}
      onPointerCancel={() => (strokeRef.current = null)}
    />
  );
}
