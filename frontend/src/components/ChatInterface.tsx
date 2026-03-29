import { useState, useRef, useEffect } from 'react';
import { Send, Loader2 } from 'lucide-react';
import MessageBubble from './MessageBubble';
import { sendMessage } from '../services/api';

interface Message {
  role: 'user' | 'assistant';
  content: string;
  sources?: any[];
  privacy_report?: any;
  isStreaming?: boolean;
}

interface ChatInterfaceProps {
  llmTier: 'local' | 'cloud' | 'auto';
  agentName: string;
}

export default function ChatInterface({ llmTier, agentName }: ChatInterfaceProps) {
  const [messages, setMessages] = useState<Message[]>([
    {
      role: 'assistant',
      content:
        `Hi, I'm **Agent ${agentName}** - your personal AI assistant. ` +
        "Upload documents or connect data sources, then ask me anything. " +
        "Your information stays secure within your Node.",
    },
  ]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [conversationId, setConversationId] = useState<string | undefined>();
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isLoading) return;

    const userMessage: Message = { role: 'user', content: input.trim() };
    setMessages((prev) => [...prev, userMessage]);
    setInput('');
    setIsLoading(true);

    // Add a loading placeholder
    setMessages((prev) => [
      ...prev,
      { role: 'assistant', content: 'Thinking...', isStreaming: true },
    ]);

    try {
      const resp = await sendMessage({
        message: userMessage.content,
        llm_tier: llmTier,
        conversation_id: conversationId,
      });

      const data = resp.data;
      setConversationId(data.conversation_id);

      // Replace the loading placeholder with the actual response
      setMessages((prev) =>
        prev.map((msg, idx) =>
          idx === prev.length - 1 && msg.role === 'assistant'
            ? {
                ...msg,
                content: data.response,
                sources: data.sources,
                privacy_report: data.privacy_report,
                isStreaming: false,
              }
            : msg
        )
      );
    } catch (err) {
      setMessages((prev) =>
        prev.map((msg, idx) =>
          idx === prev.length - 1 && msg.role === 'assistant'
            ? {
                ...msg,
                content: 'Sorry, I encountered an error. Please check that the backend is running.',
                isStreaming: false,
              }
            : msg
        )
      );
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-full">
      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-6 py-4 space-y-6">
        {messages.map((msg, i) => (
          <MessageBubble key={i} message={msg} />
        ))}
        <div ref={messagesEndRef} />
      </div>

      {/* Input */}
      <div className="border-t border-node-primary/20 px-6 py-4">
        <form onSubmit={handleSubmit} className="flex gap-3">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about your data..."
            className="flex-1 bg-node-dark border border-node-primary/20 rounded-xl px-4 py-3 text-node-text placeholder-node-text/30 focus:outline-none focus:border-node-primary transition-colors"
            disabled={isLoading}
          />
          <button
            type="submit"
            disabled={isLoading || !input.trim()}
            className="bg-node-primary hover:bg-node-secondary disabled:opacity-50 disabled:hover:bg-node-primary text-white rounded-xl px-5 py-3 transition-colors flex items-center gap-2"
          >
            {isLoading ? (
              <Loader2 className="w-5 h-5 animate-spin" />
            ) : (
              <Send className="w-5 h-5" />
            )}
          </button>
        </form>
        <p className="text-xs text-node-text/20 mt-2 text-center">
          {llmTier === 'local'
            ? 'Local mode - all processing stays in your Node'
            : llmTier === 'cloud'
            ? 'Cloud mode - data is anonymized before sending'
            : 'Auto mode - simple queries stay local, complex ones use cloud'}
        </p>
      </div>
    </div>
  );
}
