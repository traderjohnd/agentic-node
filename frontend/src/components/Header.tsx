import { useState } from 'react';
import { Wifi, WifiOff, Bot, LayoutDashboard, Pencil, Check, X } from 'lucide-react';

type View = 'chat' | 'connections';

interface HeaderProps {
  llmTier: 'local' | 'cloud' | 'auto';
  onTierChange: (tier: 'local' | 'cloud' | 'auto') => void;
  isConnected: boolean;
  currentView: View;
  onViewChange: (view: View) => void;
  agentName: string;
  onAgentNameChange: (name: string) => void;
}

const TIER_INFO = {
  local: { label: 'Local', tooltip: 'All processing stays on your machine (Ollama + Mistral). Slower but 100% private.' },
  auto: { label: 'Auto', tooltip: 'Simple queries stay local, complex ones use cloud with anonymized data.' },
  cloud: { label: 'Cloud', tooltip: 'Uses Claude API for faster, smarter responses. Data is anonymized before sending.' },
};

export default function Header({
  llmTier, onTierChange, isConnected, currentView, onViewChange, agentName, onAgentNameChange,
}: HeaderProps) {
  const [isEditingName, setIsEditingName] = useState(false);
  const [editName, setEditName] = useState(agentName);

  const handleSaveName = () => {
    const trimmed = editName.trim();
    if (trimmed) {
      onAgentNameChange(trimmed);
    }
    setIsEditingName(false);
  };

  const handleCancelEdit = () => {
    setEditName(agentName);
    setIsEditingName(false);
  };

  return (
    <header className="bg-node-surface border-b border-node-primary/20 px-6 py-3 flex items-center justify-between">
      <div className="flex items-center gap-3">
        <img src="/logo.gif" alt="Agentic Node" className="w-10 h-10" />
        <div>
          <h1 className="text-xl font-semibold text-white tracking-tight">
            Agentic Node
          </h1>
          <p className="text-xs text-node-accent">Your data is your power</p>
        </div>
      </div>

      <div className="flex items-center gap-4">
        {/* View Toggle (Agent / Connections) */}
        <div className="flex items-center gap-1 bg-node-dark rounded-lg p-1">
          <button
            onClick={() => onViewChange('chat')}
            className={`flex items-center gap-1.5 px-3 py-1 rounded-md text-sm font-medium transition-colors ${
              currentView === 'chat'
                ? 'bg-node-primary text-white'
                : 'text-node-text/60 hover:text-white'
            }`}
          >
            <Bot className="w-3.5 h-3.5" />
            {isEditingName ? (
              <div className="flex items-center gap-1">
                <input
                  type="text"
                  value={editName}
                  onChange={(e) => setEditName(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') handleSaveName();
                    if (e.key === 'Escape') handleCancelEdit();
                  }}
                  className="bg-node-dark border border-node-primary/40 rounded px-1.5 py-0.5 text-xs text-white w-24 focus:outline-none focus:border-node-primary"
                  autoFocus
                />
                <button onClick={handleSaveName} className="text-green-400 hover:text-green-300">
                  <Check className="w-3 h-3" />
                </button>
                <button onClick={handleCancelEdit} className="text-red-400 hover:text-red-300">
                  <X className="w-3 h-3" />
                </button>
              </div>
            ) : (
              <span className="flex items-center gap-1">
                Agent {agentName}
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    setEditName(agentName);
                    setIsEditingName(true);
                  }}
                  className="text-node-text/30 hover:text-node-accent"
                  title="Rename your agent"
                >
                  <Pencil className="w-2.5 h-2.5" />
                </button>
              </span>
            )}
          </button>
          <button
            onClick={() => onViewChange('connections')}
            className={`flex items-center gap-1.5 px-3 py-1 rounded-md text-sm font-medium transition-colors ${
              currentView === 'connections'
                ? 'bg-node-primary text-white'
                : 'text-node-text/60 hover:text-white'
            }`}
          >
            <LayoutDashboard className="w-3.5 h-3.5" />
            Connections
          </button>
        </div>

        {/* Divider */}
        <div className="w-px h-6 bg-node-primary/20" />

        {/* LLM Tier Toggle */}
        <div className="flex items-center gap-2 bg-node-dark rounded-lg p-1">
          {(['local', 'auto', 'cloud'] as const).map((tier) => (
            <button
              key={tier}
              onClick={() => onTierChange(tier)}
              title={TIER_INFO[tier].tooltip}
              className={`px-3 py-1 rounded-md text-sm font-medium transition-colors ${
                llmTier === tier
                  ? tier === 'local'
                    ? 'bg-green-600 text-white'
                    : tier === 'cloud'
                    ? 'bg-blue-600 text-white'
                    : 'bg-node-primary text-white'
                  : 'text-node-text/60 hover:text-white'
              }`}
            >
              {TIER_INFO[tier].label}
            </button>
          ))}
        </div>

        {/* Connection Status */}
        <div className="flex items-center gap-2">
          {isConnected ? (
            <Wifi className="w-4 h-4 text-green-400" />
          ) : (
            <WifiOff className="w-4 h-4 text-red-400" />
          )}
          <span className="text-xs text-node-text/60">
            {isConnected ? 'Connected' : 'Offline'}
          </span>
        </div>
      </div>
    </header>
  );
}
