import { useState, useEffect } from 'react';
import { FileText, Database, Trash2, RefreshCw } from 'lucide-react';
import DocumentUpload from './DocumentUpload';
import { listDocuments, deleteDocument } from '../services/api';

interface Document {
  id: string;
  filename: string;
  source_type: string;
  size_bytes: number;
  chunk_count: number;
  indexed_at: string;
}

export default function Sidebar() {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [totalChunks, setTotalChunks] = useState(0);

  const fetchDocuments = async () => {
    try {
      const resp = await listDocuments();
      setDocuments(resp.data.documents);
      setTotalChunks(resp.data.total_chunks);
    } catch {
      // Backend might not be ready yet
    }
  };

  useEffect(() => {
    fetchDocuments();
  }, []);

  const handleDelete = async (id: string) => {
    try {
      await deleteDocument(id);
      fetchDocuments();
    } catch (err) {
      console.error('Delete failed:', err);
    }
  };

  const formatBytes = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  return (
    <aside className="w-80 bg-node-surface border-r border-node-primary/20 flex flex-col h-full">
      {/* Header */}
      <div className="p-4 border-b border-node-primary/10">
        <div className="flex items-center justify-between mb-1">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <Database className="w-4 h-4 text-node-accent" />
            Your Data
          </h2>
          <button
            onClick={fetchDocuments}
            className="p-1 hover:bg-node-dark rounded transition-colors"
          >
            <RefreshCw className="w-3 h-3 text-node-text/40" />
          </button>
        </div>
        <p className="text-xs text-node-text/40">
          {totalChunks} chunks across {documents.length} documents
        </p>
      </div>

      {/* Upload Section */}
      <div className="p-4 border-b border-node-primary/10">
        <DocumentUpload onDocumentUploaded={fetchDocuments} />
      </div>

      {/* Document List */}
      <div className="flex-1 overflow-y-auto p-4 space-y-2">
        {documents.length === 0 ? (
          <p className="text-sm text-node-text/30 text-center py-8">
            No documents yet.
            <br />
            Upload files to get started.
          </p>
        ) : (
          documents.map((doc) => (
            <div
              key={doc.id}
              className="group bg-node-dark rounded-lg px-3 py-2 hover:bg-node-dark/80 transition-colors"
            >
              <div className="flex items-start gap-2">
                <FileText className="w-4 h-4 text-node-accent mt-0.5 flex-shrink-0" />
                <div className="flex-1 min-w-0">
                  <p className="text-sm truncate">{doc.filename}</p>
                  <p className="text-xs text-node-text/40">
                    {doc.chunk_count} chunks &middot; {formatBytes(doc.size_bytes)}
                  </p>
                </div>
                <button
                  onClick={() => handleDelete(doc.id)}
                  className="opacity-0 group-hover:opacity-100 p-1 hover:bg-red-500/20 rounded transition-all"
                >
                  <Trash2 className="w-3 h-3 text-red-400" />
                </button>
              </div>
            </div>
          ))
        )}
      </div>
    </aside>
  );
}
