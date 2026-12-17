"use client";

import GameHeader from '@/components/GameHeader';
import PlayerList from '@/components/PlayerList';
import Canvas from '@/components/Canvas';
import ChatPanel from '@/components/ChatPanel';
import DrawingToolbar from '@/components/DrawingToolbar';
import * as React from 'react';
import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { loadSession } from '@/services/session';
import { useRoomSocket } from '@/services/useRoomSocket';
import type { Session } from '@/services/types';

type Point = { x: number; y: number };
type Stroke = {
  points: Point[];
  color: string;
  size: number;
};

export default function GameScreen() {
  // Hooks MUST be called at the top level
  const router = useRouter();
  const [session, setSession] = useState<Session | null>(null);
  const canvasRef = React.useRef<HTMLCanvasElement>(null);
  
  const [round, setRound] = useState(1);
  const [timeLeft, setTimeLeft] = useState(60);
  const [word, setWord] = useState('_____');
  const [chatMessages, setChatMessages] = useState([]);

  // Drawing state
  const [strokes, setStrokes] = useState<Stroke[]>([]);
  const [currentStroke, setCurrentStroke] = useState<Point[]>([]);
  const [currentColor, setCurrentColor] = useState<string>('#000000');
  const [currentSize, setCurrentSize] = useState<number>(3);
  const [toolMode, setToolMode] = useState<'brush' | 'eraser'>('brush');
  const [brushColor, setBrushColor] = useState<string>('#000000');
  const [brushSize, setBrushSize] = useState<number>(3);
   
  // Drawing event handlers
  const handleStart = React.useCallback((e: React.MouseEvent<HTMLCanvasElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    setCurrentStroke([{ x, y }]);
    // When starting a stroke, determine the color based on toolMode
    setCurrentColor(toolMode === 'eraser' ? '#ffffff' : brushColor);
    setCurrentSize(brushSize);
  }, [toolMode, brushColor, brushSize]);

    const handleMove = React.useCallback((e: React.MouseEvent<HTMLCanvasElement>) => {
      console.log("HANDLE MOVE TRIGGERED");
      
      if (currentStroke.length === 0) return;

      const rect = e.currentTarget.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const y = e.clientY - rect.top;

      console.log("DRAW MOVE", x, y);

      const lastPoint = currentStroke[currentStroke.length - 1];
      if (lastPoint) {
        console.log("SENDING DRAW");
        send({
          type: "draw",
          x0: lastPoint.x,
          y0: lastPoint.y,
          x1: x,
          y1: y,
          color: brushColor,
          size: brushSize
        });
      }

      setCurrentStroke(prev => [...prev, { x, y }]);
    }, [currentStroke, brushColor, brushSize]);

  const handleEnd = React.useCallback(() => {
    if (currentStroke.length === 0) return;
    // Save the current stroke to history
    setStrokes(prev => [
      ...prev,
      {
        points: [...currentStroke],
        color: currentColor,
        size: currentSize,
      }
    ]);
    setCurrentStroke([]);
  }, [currentColor, currentSize]);

  const handleClear = () => {
    setStrokes([]);
    setCurrentStroke([]);
  };

  const handleUndo = () => {
    setStrokes(prev => {
      if (prev.length === 0) return prev;
      return prev.slice(0, -1);
    });
  };

  const drawLine = (data: { x0: number; y0: number; x1: number; y1: number; color: string; size: number }) => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    
    ctx.strokeStyle = data.color;
    ctx.lineWidth = data.size;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    
    ctx.beginPath();
    ctx.moveTo(data.x0, data.y0);
    ctx.lineTo(data.x1, data.y1);
    ctx.stroke();
  };

  const { room, send } = useRoomSocket(session, (message) => {
    if (message.type === 'draw') drawLine(message as any);
  });

  useEffect(() => {
    const roomCode = new URLSearchParams(window.location.search).get('roomCode') ?? '';
    const stored = loadSession(roomCode);
    if (stored) setSession(stored);
    else router.replace(`/?room=${roomCode}`);
  }, [router]);

  const players = (room?.players ?? []).map(p => ({ id: p.id, name: p.username, score: p.score }));

  return (
    <div className="min-h-screen flex flex-col">
      <GameHeader
        round={round}
        timeLeft={timeLeft}
        word={word}
      />

      <div className="flex-1 flex p-4 gap-4">
        <PlayerList players={players} />

        <div className="flex-1">
          <div className="w-[800px] h-[500px] bg-white rounded-xl shadow-lg p-4">
            <Canvas
              width={800}
              height={500}
              brushSize={brushSize}
              strokes={strokes}
              currentStroke={currentStroke}
              currentColor={currentColor}
              currentSize={currentSize}
              toolMode={toolMode}
              onDrawingStart={handleStart}
              onDrawingMove={handleMove}
              onDrawingEnd={handleEnd}
            />
          </div>
        </div>

        <ChatPanel messages={chatMessages} />
      </div>

      <DrawingToolbar
        color={brushColor}
        onColorChange={setBrushColor}
        brushSize={brushSize}
        onBrushSizeChange={setBrushSize}
        isEraser={toolMode === 'eraser'}
        onToggleEraser={() => setToolMode(prev => (prev === 'brush' ? 'eraser' : 'brush'))}
        onClear={handleClear}
        onUndo={handleUndo}
      />
    </div>
  );
}
