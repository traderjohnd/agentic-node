import axios from 'axios';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const api = axios.create({
  baseURL: API_URL,
  headers: { 'Content-Type': 'application/json' },
});

// --- Health ---
export const checkHealth = () => api.get('/api/health');

// --- Chat ---
export interface ChatRequest {
  message: string;
  llm_tier: 'local' | 'cloud' | 'auto';
  conversation_id?: string;
}

export const sendMessage = (data: ChatRequest) =>
  api.post('/api/chat', data);

export const streamMessage = async (
  data: ChatRequest,
  onToken: (token: string) => void,
  onSources: (sources: any[]) => void,
  onPrivacy: (report: any) => void,
  onDone: () => void,
) => {
  const response = await fetch(`${API_URL}/api/chat/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });

  const reader = response.body?.getReader();
  const decoder = new TextDecoder();

  if (!reader) return;

  let buffer = '';
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n\n');
    buffer = lines.pop() || '';

    for (const line of lines) {
      if (line.startsWith('data: ')) {
        const data = JSON.parse(line.slice(6));
        switch (data.type) {
          case 'token':
            onToken(data.content);
            break;
          case 'sources':
            onSources(data.sources);
            break;
          case 'privacy_report':
            onPrivacy(data);
            break;
          case 'done':
            onDone();
            break;
        }
      }
    }
  }
};

// --- Documents ---
export const uploadDocument = (file: File) => {
  const formData = new FormData();
  formData.append('file', file);
  return api.post('/api/documents/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
};

export const listDocuments = () => api.get('/api/documents');

export const deleteDocument = (id: string) =>
  api.delete(`/api/documents/${id}`);

// --- Connections (Dashboard) ---
export interface Connection {
  id: string;
  name: string;
  connector_type: string;
  config: Record<string, any>;
  status: string;
  last_sync: string | null;
  item_count: number;
  storage_bytes: number;
  rag_indexed_count: number;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface ConnectionCreate {
  name: string;
  connector_type: string;
  config: Record<string, any>;
}

export const listConnections = () =>
  api.get<Connection[]>('/api/connections');

export const createConnection = (data: ConnectionCreate) =>
  api.post<Connection>('/api/connections', data);

export const deleteConnection = (id: string) =>
  api.delete(`/api/connections/${id}`);

export const syncConnection = (id: string) =>
  api.post(`/api/connections/${id}/sync`);

export const getConnectionStats = () =>
  api.get('/api/connections/stats/overview');

// --- Folder Browser ---
export interface BrowseDrive {
  name: string;
  path: string;
  host_path: string;
}

export interface BrowseFolder {
  name: string;
  path: string;
  host_path: string;
  type: string;
}

export interface BrowseResult {
  current_path: string;
  host_path: string;
  parent_path: string | null;
  parent_host_path: string | null;
  folders: BrowseFolder[];
  files_count: number;
}

export const browseDrives = () =>
  api.get<{ drives: BrowseDrive[] }>('/api/connections/browse/drives');

export const browseFolders = (path: string) =>
  api.get<BrowseResult>('/api/connections/browse/folders', { params: { path } });

// --- Sources (legacy) ---
export const listSources = () => api.get('/api/sources');

export const addSource = (config: any) =>
  api.post('/api/sources', config);

export default api;
