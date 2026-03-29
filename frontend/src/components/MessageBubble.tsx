import ReactMarkdown from 'react-markdown';
import { User, Bot, FileText } from 'lucide-react';
import PrivacyIndicator from './PrivacyIndicator';

interface Source {
  source_name: string;
  source_type: string;
  chunk_text: string;
  page_number?: number;
  similarity_score: number;
}

interface Message {
  role: 'user' | 'assistant';
  content: string;
  sources?: Source[];
  privacy_report?: any;
  isStreaming?: boolean;
}

interface MessageBubbleProps {
  message: Message;
}

export default function MessageBubble({ message }: MessageBubbleProps) {
  const isUser = message.role === 'user';

  return (
    <div className={`flex gap-3 ${isUser ? 'flex-row-reverse' : ''}`}>
      {/* Avatar */}
      <div
        className={`w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 ${
          isUser ? 'bg-node-primary' : 'bg-node-surface'
        }`}
      >
        {isUser ? (
          <User className="w-4 h-4 text-white" />
        ) : (
          <Bot className="w-4 h-4 text-node-accent" />
        )}
      </div>

      {/* Message Content */}
      <div className={`max-w-[75%] space-y-2 ${isUser ? 'items-end' : ''}`}>
        <div
          className={`rounded-2xl px-4 py-3 ${
            isUser
              ? 'bg-node-primary text-white rounded-tr-sm'
              : 'bg-node-surface text-node-text rounded-tl-sm'
          }`}
        >
          {isUser ? (
            <p>{message.content}</p>
          ) : (
            <div className={`markdown-content ${message.isStreaming ? 'typing-cursor' : ''}`}>
              <ReactMarkdown>{message.content}</ReactMarkdown>
            </div>
          )}
        </div>

        {/* Source Citations */}
        {message.sources && message.sources.length > 0 && (
          <div className="space-y-1">
            <p className="text-xs text-node-text/40 px-1">Sources:</p>
            {message.sources.map((source, i) => (
              <div
                key={i}
                className="flex items-start gap-2 bg-node-dark/50 rounded-lg px-3 py-2 text-xs"
              >
                <FileText className="w-3 h-3 text-node-accent mt-0.5 flex-shrink-0" />
                <div>
                  <span className="text-node-accent font-medium">
                    {source.source_name}
                    {source.page_number && ` (p. ${source.page_number})`}
                  </span>
                  <span className="text-node-text/40 ml-2">
                    {Math.round(source.similarity_score * 100)}% match
                  </span>
                  <p className="text-node-text/60 mt-1 line-clamp-2">
                    {source.chunk_text}
                  </p>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* Privacy Report */}
        {message.privacy_report && (
          <PrivacyIndicator report={message.privacy_report} />
        )}
      </div>
    </div>
  );
}
