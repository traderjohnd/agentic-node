import { useState, useEffect } from 'react';
import {
  FolderOpen,
  Cloud,
  Mail,
  Calendar,
  Landmark,
  Users,
  Camera,
  Plus,
  RefreshCw,
  Trash2,
  Loader2,
  CheckCircle,
  AlertCircle,
  XCircle,
  HardDrive,
  X,
  ChevronRight,
  ArrowLeft,
  Monitor,
  Folder,
} from 'lucide-react';
import {
  listConnections,
  createConnection,
  deleteConnection,
  syncConnection,
  Connection,
  ConnectionCreate,
  browseDrives,
  browseFolders,
  BrowseDrive,
  BrowseFolder,
} from '../services/api';

// Map connector types to icons and labels
const CONNECTOR_TYPES = {
  local_folder: { icon: FolderOpen, label: 'Local Folder', color: 'text-blue-400', description: 'Connect a folder on your computer' },
  cloud_storage: { icon: Cloud, label: 'Cloud Storage', color: 'text-cyan-400', description: 'OneDrive, Google Drive, Dropbox, iCloud' },
  email: { icon: Mail, label: 'Email', color: 'text-green-400', description: 'Connect via IMAP/OAuth' },
  calendar: { icon: Calendar, label: 'Calendar', color: 'text-yellow-400', description: 'Google Calendar, Outlook, CalDAV' },
  banking: { icon: Landmark, label: 'Banking', color: 'text-emerald-400', description: 'Bank accounts via Plaid' },
  contacts: { icon: Users, label: 'Contacts', color: 'text-purple-400', description: 'Phone, email, social contacts' },
  photos: { icon: Camera, label: 'Photos', color: 'text-pink-400', description: 'Photo libraries and albums' },
};

const STATUS_ICONS = {
  connected: { icon: CheckCircle, color: 'text-green-400', label: 'Connected' },
  disconnected: { icon: XCircle, color: 'text-gray-500', label: 'Not Connected' },
  syncing: { icon: Loader2, color: 'text-yellow-400', label: 'Syncing...' },
  error: { icon: AlertCircle, color: 'text-red-400', label: 'Error' },
};

export default function ConnectionsDashboard() {
  const [connections, setConnections] = useState<Connection[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [showAddModal, setShowAddModal] = useState(false);
  const [syncingId, setSyncingId] = useState<string | null>(null);

  const fetchConnections = async () => {
    try {
      const resp = await listConnections();
      setConnections(resp.data);
    } catch (err) {
      console.error('Failed to fetch connections:', err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchConnections();
  }, []);

  const handleSync = async (id: string) => {
    setSyncingId(id);
    try {
      await syncConnection(id);
      await fetchConnections();
    } catch (err) {
      console.error('Sync failed:', err);
    } finally {
      setSyncingId(null);
    }
  };

  const handleDelete = async (id: string, name: string) => {
    if (!confirm(`Delete connection "${name}" and all its data?`)) return;
    try {
      await deleteConnection(id);
      await fetchConnections();
    } catch (err) {
      console.error('Delete failed:', err);
    }
  };

  const handleAdd = async (data: ConnectionCreate) => {
    try {
      await createConnection(data);
      setShowAddModal(false);
      await fetchConnections();
    } catch (err) {
      console.error('Failed to add connection:', err);
    }
  };

  const formatBytes = (bytes: number) => {
    if (bytes === 0) return '0 B';
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
    return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} GB`;
  };

  const formatDate = (dateStr: string | null) => {
    if (!dateStr) return 'Never';
    const date = new Date(dateStr);
    return date.toLocaleDateString() + ' ' + date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  };

  // Calculate totals
  const totalItems = connections.reduce((sum, c) => sum + c.item_count, 0);
  const totalStorage = connections.reduce((sum, c) => sum + c.storage_bytes, 0);
  const connectedCount = connections.filter((c) => c.status === 'connected').length;

  return (
    <div className="flex flex-col h-full overflow-y-auto">
      {/* Dashboard Header */}
      <div className="px-8 py-6 border-b border-node-primary/20">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="text-2xl font-semibold text-white">My Data Sources</h2>
            <p className="text-sm text-node-text/50 mt-1">
              Everything comes TO you. Nothing leaves unless YOU say so.
            </p>
          </div>
          <button
            onClick={() => setShowAddModal(true)}
            className="flex items-center gap-2 bg-node-primary hover:bg-node-secondary text-white px-4 py-2 rounded-lg transition-colors"
          >
            <Plus className="w-4 h-4" />
            Add Connection
          </button>
        </div>

        {/* Stats Bar */}
        <div className="grid grid-cols-4 gap-4">
          <div className="bg-node-surface rounded-lg px-4 py-3">
            <p className="text-xs text-node-text/40">Connections</p>
            <p className="text-xl font-semibold text-white">{connections.length}</p>
          </div>
          <div className="bg-node-surface rounded-lg px-4 py-3">
            <p className="text-xs text-node-text/40">Connected</p>
            <p className="text-xl font-semibold text-green-400">{connectedCount}</p>
          </div>
          <div className="bg-node-surface rounded-lg px-4 py-3">
            <p className="text-xs text-node-text/40">Total Items</p>
            <p className="text-xl font-semibold text-white">{totalItems.toLocaleString()}</p>
          </div>
          <div className="bg-node-surface rounded-lg px-4 py-3">
            <div className="flex items-center gap-1">
              <p className="text-xs text-node-text/40">Storage</p>
              <HardDrive className="w-3 h-3 text-node-text/40" />
            </div>
            <p className="text-xl font-semibold text-white">{formatBytes(totalStorage)}</p>
          </div>
        </div>
      </div>

      {/* Connection Cards */}
      <div className="flex-1 px-8 py-6">
        {isLoading ? (
          <div className="flex items-center justify-center py-20">
            <Loader2 className="w-8 h-8 text-node-primary animate-spin" />
          </div>
        ) : connections.length === 0 ? (
          <div className="text-center py-20">
            <HardDrive className="w-16 h-16 text-node-text/20 mx-auto mb-4" />
            <h3 className="text-lg font-medium text-node-text/60 mb-2">No data sources connected</h3>
            <p className="text-sm text-node-text/40 mb-6">
              Start by adding a local folder to index your files
            </p>
            <button
              onClick={() => setShowAddModal(true)}
              className="flex items-center gap-2 bg-node-primary hover:bg-node-secondary text-white px-6 py-3 rounded-lg transition-colors mx-auto"
            >
              <Plus className="w-5 h-5" />
              Add Your First Connection
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {connections.map((conn) => {
              const typeInfo = CONNECTOR_TYPES[conn.connector_type as keyof typeof CONNECTOR_TYPES] || CONNECTOR_TYPES.local_folder;
              const statusInfo = STATUS_ICONS[conn.status as keyof typeof STATUS_ICONS] || STATUS_ICONS.disconnected;
              const TypeIcon = typeInfo.icon;
              const StatusIcon = statusInfo.icon;
              const isSyncing = syncingId === conn.id || conn.status === 'syncing';

              return (
                <div
                  key={conn.id}
                  className="bg-node-surface rounded-xl border border-node-primary/10 p-5 hover:border-node-primary/30 transition-colors"
                >
                  <div className="flex items-start justify-between mb-3">
                    <div className="flex items-center gap-3">
                      <div className={`p-2 rounded-lg bg-node-dark ${typeInfo.color}`}>
                        <TypeIcon className="w-5 h-5" />
                      </div>
                      <div>
                        <h3 className="font-medium text-white">{conn.name}</h3>
                        <p className="text-xs text-node-text/40">{typeInfo.label}</p>
                      </div>
                    </div>
                    <div className="flex items-center gap-1">
                      <StatusIcon
                        className={`w-4 h-4 ${statusInfo.color} ${isSyncing ? 'animate-spin' : ''}`}
                      />
                      <span className={`text-xs ${statusInfo.color}`}>
                        {isSyncing ? 'Syncing...' : statusInfo.label}
                      </span>
                    </div>
                  </div>

                  {/* Config details */}
                  {conn.connector_type === 'local_folder' && conn.config.path && (
                    <p className="text-xs text-node-text/40 bg-node-dark rounded px-2 py-1 mb-3 font-mono truncate">
                      {conn.config.path}
                    </p>
                  )}

                  {/* Stats */}
                  <div className="flex items-center gap-4 text-xs text-node-text/50 mb-2">
                    <span>{conn.item_count.toLocaleString()} items</span>
                    <span>{formatBytes(conn.storage_bytes)}</span>
                    <span>Last sync: {formatDate(conn.last_sync)}</span>
                  </div>

                  {/* RAG Indexed Indicator */}
                  {conn.status === 'connected' && (
                    <div className="flex items-center gap-2 mb-3">
                      <div className="flex-1 bg-node-dark rounded-full h-2 overflow-hidden">
                        <div
                          className="h-full bg-green-500 rounded-full transition-all duration-500"
                          style={{
                            width: conn.item_count > 0
                              ? `${Math.min(100, (conn.rag_indexed_count / conn.item_count) * 100)}%`
                              : '0%',
                          }}
                        />
                      </div>
                      <span className="text-xs text-green-400 whitespace-nowrap">
                        {conn.rag_indexed_count}/{conn.item_count} searchable
                      </span>
                    </div>
                  )}

                  {/* Error message */}
                  {conn.error_message && (
                    <p className="text-xs text-red-400 bg-red-900/20 rounded px-2 py-1 mb-3">
                      {conn.error_message}
                    </p>
                  )}

                  {/* Actions */}
                  <div className="flex items-center gap-2 pt-2 border-t border-node-primary/10">
                    <button
                      onClick={() => handleSync(conn.id)}
                      disabled={isSyncing}
                      className="flex items-center gap-1 text-xs text-node-accent hover:text-white px-2 py-1 rounded hover:bg-node-dark transition-colors disabled:opacity-50"
                    >
                      <RefreshCw className={`w-3 h-3 ${isSyncing ? 'animate-spin' : ''}`} />
                      Sync Now
                    </button>
                    <button
                      onClick={() => handleDelete(conn.id, conn.name)}
                      className="flex items-center gap-1 text-xs text-red-400/60 hover:text-red-400 px-2 py-1 rounded hover:bg-red-900/20 transition-colors ml-auto"
                    >
                      <Trash2 className="w-3 h-3" />
                      Remove
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {/* Privacy Footer */}
        <div className="mt-8 text-center">
          <div className="inline-flex items-center gap-2 bg-green-900/20 border border-green-500/30 text-green-300 rounded-lg px-4 py-2 text-xs">
            <CheckCircle className="w-4 h-4" />
            100% on-device storage · {formatBytes(totalStorage)} indexed
          </div>
        </div>
      </div>

      {/* Add Connection Modal */}
      {showAddModal && (
        <AddConnectionModal
          onAdd={handleAdd}
          onClose={() => setShowAddModal(false)}
        />
      )}
    </div>
  );
}

// --- Add Connection Modal ---

interface AddModalProps {
  onAdd: (data: ConnectionCreate) => void;
  onClose: () => void;
}

function AddConnectionModal({ onAdd, onClose }: AddModalProps) {
  const [selectedType, setSelectedType] = useState<string | null>(null);
  const [name, setName] = useState('');
  const [folderPath, setFolderPath] = useState('');
  const [hostPath, setHostPath] = useState('');
  const [showBrowser, setShowBrowser] = useState(false);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedType || !name.trim()) return;

    const config: Record<string, any> = {};
    if (selectedType === 'local_folder') {
      config.path = hostPath || folderPath;
    }

    onAdd({ name: name.trim(), connector_type: selectedType, config });
  };

  const handleFolderSelected = (containerPath: string, displayPath: string) => {
    setFolderPath(containerPath);
    setHostPath(displayPath);
    setShowBrowser(false);
    // Auto-fill name if empty
    if (!name.trim()) {
      const parts = displayPath.replace(/\\/g, '/').split('/');
      setName(parts[parts.length - 1] || parts[parts.length - 2] || 'My Folder');
    }
  };

  return (
    <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50">
      <div className="bg-node-surface rounded-2xl border border-node-primary/20 w-full max-w-2xl mx-4 shadow-2xl">
        {/* Modal Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-node-primary/10">
          <h3 className="text-lg font-semibold text-white">
            {showBrowser ? 'Browse Folders' : 'Add Data Source'}
          </h3>
          <button onClick={onClose} className="p-1 hover:bg-node-dark rounded transition-colors">
            <X className="w-5 h-5 text-node-text/60" />
          </button>
        </div>

        {showBrowser ? (
          <FolderBrowser
            onSelect={handleFolderSelected}
            onBack={() => setShowBrowser(false)}
          />
        ) : (
          <form onSubmit={handleSubmit} className="px-6 py-4 space-y-4">
            {/* Connector Type Selection */}
            <div>
              <label className="text-sm text-node-text/60 mb-2 block">Source Type</label>
              <div className="grid grid-cols-2 gap-2">
                {Object.entries(CONNECTOR_TYPES).map(([type, info]) => {
                  const Icon = info.icon;
                  const isAvailable = type === 'local_folder';
                  return (
                    <button
                      key={type}
                      type="button"
                      onClick={() => isAvailable && setSelectedType(type)}
                      className={`flex items-center gap-2 p-3 rounded-lg border text-left transition-colors ${
                        selectedType === type
                          ? 'border-node-primary bg-node-primary/10'
                          : isAvailable
                          ? 'border-node-primary/10 hover:border-node-primary/30'
                          : 'border-node-primary/5 opacity-40 cursor-not-allowed'
                      }`}
                    >
                      <Icon className={`w-4 h-4 ${info.color}`} />
                      <div>
                        <p className="text-sm text-white">{info.label}</p>
                        {!isAvailable && <p className="text-[10px] text-node-text/30">Coming Soon</p>}
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Connection Name */}
            {selectedType && (
              <div>
                <label className="text-sm text-node-text/60 mb-1 block">Connection Name</label>
                <input
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g., My Documents, Research Papers..."
                  className="w-full bg-node-dark border border-node-primary/20 rounded-lg px-3 py-2 text-sm text-white placeholder-node-text/30 focus:outline-none focus:border-node-primary"
                />
              </div>
            )}

            {/* Local Folder Config - Browse Button */}
            {selectedType === 'local_folder' && (
              <div>
                <label className="text-sm text-node-text/60 mb-1 block">Folder Location</label>
                <div className="flex gap-2">
                  <div
                    onClick={() => setShowBrowser(true)}
                    className="flex-1 flex items-center gap-2 bg-node-dark border border-node-primary/20 rounded-lg px-3 py-2 cursor-pointer hover:border-node-primary/40 transition-colors"
                  >
                    <FolderOpen className="w-4 h-4 text-node-primary shrink-0" />
                    {hostPath ? (
                      <span className="text-sm text-white font-mono truncate">{hostPath}</span>
                    ) : (
                      <span className="text-sm text-node-text/30">Click to browse folders...</span>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => setShowBrowser(true)}
                    className="px-3 py-2 bg-node-primary/20 hover:bg-node-primary/30 text-node-primary text-sm rounded-lg transition-colors whitespace-nowrap"
                  >
                    Browse
                  </button>
                </div>
              </div>
            )}

            {/* Submit */}
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={onClose}
                className="px-4 py-2 text-sm text-node-text/60 hover:text-white transition-colors"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={!selectedType || !name.trim() || (selectedType === 'local_folder' && !hostPath)}
                className="px-4 py-2 bg-node-primary hover:bg-node-secondary text-white text-sm rounded-lg transition-colors disabled:opacity-50"
              >
                Add Connection
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}


// --- Folder Browser Component ---

interface FolderBrowserProps {
  onSelect: (containerPath: string, hostPath: string) => void;
  onBack: () => void;
}

function FolderBrowser({ onSelect, onBack }: FolderBrowserProps) {
  const [drives, setDrives] = useState<BrowseDrive[]>([]);
  const [folders, setFolders] = useState<BrowseFolder[]>([]);
  const [currentPath, setCurrentPath] = useState('');
  const [currentHostPath, setCurrentHostPath] = useState('');
  const [parentPath, setParentPath] = useState<string | null>(null);
  const [filesCount, setFilesCount] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  // Load drives on mount
  useEffect(() => {
    loadDrives();
  }, []);

  const loadDrives = async () => {
    setIsLoading(true);
    setError('');
    try {
      const resp = await browseDrives();
      setDrives(resp.data.drives);
      setCurrentPath('');
      setCurrentHostPath('');
      setParentPath(null);
      setFolders([]);
    } catch (err: any) {
      setError('Failed to load drives. Make sure Docker has been restarted with drive mounts.');
    } finally {
      setIsLoading(false);
    }
  };

  const navigateTo = async (path: string) => {
    setIsLoading(true);
    setError('');
    try {
      const resp = await browseFolders(path);
      setFolders(resp.data.folders);
      setCurrentPath(resp.data.current_path);
      setCurrentHostPath(resp.data.host_path);
      setParentPath(resp.data.parent_path);
      setFilesCount(resp.data.files_count);
      setDrives([]);
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to browse folder');
    } finally {
      setIsLoading(false);
    }
  };

  const goUp = () => {
    if (parentPath && parentPath.startsWith('/host')) {
      // Check if parent is just /host (drive root)
      const pathParts = parentPath.split('/').filter(Boolean);
      if (pathParts.length <= 1) {
        loadDrives();
      } else {
        navigateTo(parentPath);
      }
    } else {
      loadDrives();
    }
  };

  return (
    <div className="px-6 py-4">
      {/* Breadcrumb / Current Path */}
      <div className="flex items-center gap-2 mb-3">
        <button
          onClick={currentPath ? goUp : onBack}
          className="p-1.5 hover:bg-node-dark rounded transition-colors"
        >
          <ArrowLeft className="w-4 h-4 text-node-text/60" />
        </button>
        <div className="flex items-center gap-1 text-sm text-node-text/60 flex-1 min-w-0">
          <Monitor className="w-4 h-4 shrink-0" />
          {currentHostPath ? (
            <span className="font-mono truncate">{currentHostPath}</span>
          ) : (
            <span>My Computer</span>
          )}
        </div>
        {currentPath && (
          <span className="text-xs text-node-text/30">{filesCount} files</span>
        )}
      </div>

      {/* Error */}
      {error && (
        <div className="bg-red-900/20 border border-red-500/30 text-red-300 rounded-lg px-3 py-2 text-xs mb-3">
          {error}
        </div>
      )}

      {/* Loading */}
      {isLoading && (
        <div className="flex items-center justify-center py-12">
          <Loader2 className="w-6 h-6 text-node-primary animate-spin" />
        </div>
      )}

      {/* Drive List */}
      {!isLoading && drives.length > 0 && (
        <div className="space-y-1 max-h-[350px] overflow-y-auto">
          {drives.map((drive) => (
            <button
              key={drive.path}
              onClick={() => navigateTo(drive.path)}
              className="w-full flex items-center gap-3 px-3 py-2.5 rounded-lg hover:bg-node-dark transition-colors text-left group"
            >
              <HardDrive className="w-5 h-5 text-node-primary shrink-0" />
              <span className="text-sm text-white font-medium">{drive.name}</span>
              <span className="text-xs text-node-text/30 font-mono">{drive.host_path}</span>
              <ChevronRight className="w-4 h-4 text-node-text/20 ml-auto group-hover:text-node-text/60" />
            </button>
          ))}
        </div>
      )}

      {/* Folder List */}
      {!isLoading && drives.length === 0 && (
        <div className="space-y-0.5 max-h-[350px] overflow-y-auto">
          {folders.length === 0 && !error && (
            <p className="text-sm text-node-text/40 text-center py-8">No subfolders found</p>
          )}
          {folders.map((folder) => (
            <button
              key={folder.path}
              onClick={() => navigateTo(folder.path)}
              className="w-full flex items-center gap-2 px-3 py-1.5 rounded-lg hover:bg-node-dark transition-colors text-left group"
            >
              <Folder className="w-4 h-4 text-yellow-400/70 shrink-0" />
              <span className="text-sm text-white truncate">{folder.name}</span>
              <ChevronRight className="w-3 h-3 text-node-text/20 ml-auto shrink-0 group-hover:text-node-text/60" />
            </button>
          ))}
        </div>
      )}

      {/* Select This Folder Button */}
      <div className="flex justify-between items-center mt-4 pt-3 border-t border-node-primary/10">
        <button
          onClick={onBack}
          className="px-4 py-2 text-sm text-node-text/60 hover:text-white transition-colors"
        >
          Cancel
        </button>
        {currentPath && (
          <button
            onClick={() => onSelect(currentPath, currentHostPath)}
            className="flex items-center gap-2 px-4 py-2 bg-node-primary hover:bg-node-secondary text-white text-sm rounded-lg transition-colors"
          >
            <CheckCircle className="w-4 h-4" />
            Select This Folder
          </button>
        )}
      </div>
    </div>
  );
}
