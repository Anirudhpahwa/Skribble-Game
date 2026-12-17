'use client';

import { PointerEvent, useEffect, useRef } from 'react';
import { BOARD_HEIGHT, BOARD_WIDTH, Board, Point, Stroke } from '@/services/board';

interface CanvasProps {
  board: Board;
  color: string;
  size: number;
  isEraser: boolean;
  /** True for everyone but the current drawer. */
  disabled: boolean;
  /** Receives this client's drawing, at most once per animation frame. */
  onSegment: (segment: Stroke) => void;
}

const MAX_BATCH = 500; // matches the server's per-message limit

/** A ring the size of the eraser, so you can see what it will remove. */
function eraserCursor(size: number) {
  const d = Math.min(Math.max(size, 8), 40);
  const svg = `<svg xmlns='http://www.w3.org/2000/svg' width='${d}' height='${d}'><circle cx='${d / 2}' cy='${d / 2}' r='${d / 2 - 1}' fill='white' fill-opacity='0.6' stroke='black'/></svg>`;
  return `url("data:image/svg+xml,${encodeURIComponent(svg)}") ${d / 2} ${d / 2}, crosshair`;
}

export default function Canvas({ board, color, size, isEraser, disabled, onSegment }: CanvasProps) {
  const stroke = useRef<{ id: string; color: string; size: number } | null>(null);
  const pending = useRef<Point[]>([]);
  const frame = useRef(0);
  const send = useRef(onSegment);
  send.current = onSegment;

  // Painting is immediate; network messages are batched per frame.
  const flush = () => {
    cancelAnimationFrame(frame.current);
    frame.current = 0;
    while (stroke.current && pending.current.length) {
      send.current({ ...stroke.current, points: pending.current.splice(0, MAX_BATCH) });
    }
  };

  useEffect(() => () => cancelAnimationFrame(frame.current), []);

  // The turn can end mid-stroke; drop whatever is unsent.
  useEffect(() => {
    if (!disabled) return;
    stroke.current = null;
    pending.current = [];
  }, [disabled]);

  const addPoints = (event: PointerEvent<HTMLCanvasElement>) => {
    const rect = event.currentTarget.getBoundingClientRect();
    // Coalesced events keep fast strokes smooth without extra handlers.
    const events = event.nativeEvent.getCoalescedEvents?.() ?? [];
    const points = (events.length ? events : [event.nativeEvent]).map(
      // The element is scaled to fit the screen; send board coordinates.
      (e): Point => [
        ((e.clientX - rect.left) * BOARD_WIDTH) / rect.width,
        ((e.clientY - rect.top) * BOARD_HEIGHT) / rect.height,
      ],
    );
    board.add({ ...stroke.current!, points });
    pending.current.push(...points);
    if (!frame.current) frame.current = requestAnimationFrame(flush);
  };

  const end = () => {
    flush();
    stroke.current = null;
  };

  return (
    <canvas
      ref={board.attach}
      width={BOARD_WIDTH}
      height={BOARD_HEIGHT}
      data-testid="board"
      className="block w-full h-auto bg-white rounded-xl shadow-lg touch-none"
      style={{ cursor: disabled ? 'default' : isEraser ? eraserCursor(size) : 'crosshair' }}
      onPointerDown={(event) => {
        if (disabled || event.button !== 0) return;
        event.currentTarget.setPointerCapture(event.pointerId);
        stroke.current = { id: Math.random().toString(36).slice(2, 12), color: isEraser ? '#ffffff' : color, size };
        addPoints(event);
      }}
      onPointerMove={(event) => stroke.current && addPoints(event)}
      onPointerUp={end}
      onPointerCancel={end}
    />
  );
}
