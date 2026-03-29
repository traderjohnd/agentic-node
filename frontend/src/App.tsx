import { useState, useEffect } from 'react';
import Header from './components/Header';
import Sidebar from './components/Sidebar';
import ChatInterface from './components/ChatInterface';
import ConnectionsDashboard from './components/ConnectionsDashboard';
import { checkHealth } from './services/api';

type View = 'chat' | 'connections';

export default function App() {
  const [llmTier, setLlmTier] = useState<'local' | 'cloud' | 'auto'>('auto');
  const [isConnected, setIsConnected] = useState(false);
  const [currentView, setCurrentView] = useState<View>('chat');
  const [agentName, setAgentName] = useState(() => {
    return localStorage.getItem('agentName') || 'Nova';
  });

  const handleAgentNameChange = (name: string) => {
    setAgentName(name);
    localStorage.setItem('agentName', name);
  };

  useEffect(() => {
    const check = async () => {
      try {
        const resp = await checkHealth();
        setIsConnected(resp.data.status !== 'offline');
      } catch {
        setIsConnected(false);
      }
    };

    check();
    const interval = setInterval(check, 30000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="h-screen flex flex-col bg-node-dark">
      <Header
        llmTier={llmTier}
        onTierChange={setLlmTier}
        isConnected={isConnected}
        currentView={currentView}
        onViewChange={setCurrentView}
        agentName={agentName}
        onAgentNameChange={handleAgentNameChange}
      />
      <div className="flex flex-1 overflow-hidden">
        {currentView === 'chat' && <Sidebar />}
        <main className="flex-1">
          {currentView === 'chat' ? (
            <ChatInterface llmTier={llmTier} agentName={agentName} />
          ) : (
            <ConnectionsDashboard />
          )}
        </main>
      </div>
    </div>
  );
}
