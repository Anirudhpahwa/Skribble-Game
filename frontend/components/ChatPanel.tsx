'use client';

import { FormEvent, useEffect, useRef, useState } from 'react';
import type { ChatMessage } from '@/services/types';

const STYLES: Record<ChatMessage['kind'], string> = {
  chat: 'bg-gray-900/40',
  private: 'bg-blue-900/40',
  system: 'text-gray-400 italic',
  correct: 'bg-green-900/40 text-green-300',
};

interface ChatPanelProps {
  messages: ChatMessage[];
  placeholder: string;
  /** Returns false if the message could not be sent. */
  onSend: (text: string) => boolean;
}

export default function ChatPanel({ messages, placeholder, onSend }: ChatPanelProps) {
  const [text, setText] = useState('');
  const list = useRef<HTMLDivElement>(null);

  useEffect(() => {
    list.current?.scrollTo(0, list.current.scrollHeight);
  }, [messages]);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (text.trim() && onSend(text)) setText('');
  };

  return (
    <div className="bg-gray-800 rounded-xl shadow-lg p-4 flex flex-col h-96">
      <h2 className="text-lg font-semibold text-center mb-3">Chat</h2>
      <div ref={list} data-testid="messages" aria-live="polite" className="flex-1 overflow-y-auto space-y-1">
        {messages.map((message, index) => (
          <div key={index} className={`px-2 py-1 rounded text-sm break-words ${STYLES[message.kind]}`}>
            {message.from && <span className="font-semibold">{message.from}: </span>}
            {message.text}
          </div>
        ))}
      </div>
      <form onSubmit={submit} className="mt-2 flex gap-2">
        <input
          aria-label="Message"
          value={text}
          maxLength={100}
          onChange={(e) => setText(e.target.value)}
          placeholder={placeholder}
          className="flex-1 min-w-0 px-3 py-2 bg-gray-700 border border-gray-600 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
        />
        <button type="submit" className="px-3 py-2 bg-blue-600 text-white font-medium rounded-md hover:bg-blue-700">
          Send
        </button>
      </form>
    </div>
  );
}
