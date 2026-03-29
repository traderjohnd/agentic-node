import { useState, useCallback } from 'react';
import { Upload, FileText, X, Check, Loader2 } from 'lucide-react';
import { uploadDocument } from '../services/api';

interface UploadedDoc {
  id: string;
  filename: string;
  chunks: number;
  status: 'uploading' | 'done' | 'error';
  error?: string;
}

interface DocumentUploadProps {
  onDocumentUploaded: () => void;
}

export default function DocumentUpload({ onDocumentUploaded }: DocumentUploadProps) {
  const [isDragging, setIsDragging] = useState(false);
  const [uploads, setUploads] = useState<UploadedDoc[]>([]);

  const handleDrop = useCallback(
    async (e: React.DragEvent) => {
      e.preventDefault();
      setIsDragging(false);
      const files = Array.from(e.dataTransfer.files);
      for (const file of files) {
        await handleFile(file);
      }
    },
    [],
  );

  const handleFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    for (const file of files) {
      await handleFile(file);
    }
  };

  const handleFile = async (file: File) => {
    const tempId = `temp-${Date.now()}`;
    setUploads((prev) => [
      ...prev,
      { id: tempId, filename: file.name, chunks: 0, status: 'uploading' },
    ]);

    try {
      const resp = await uploadDocument(file);
      setUploads((prev) =>
        prev.map((u) =>
          u.id === tempId
            ? {
                ...u,
                id: resp.data.document_id,
                chunks: resp.data.chunks_created,
                status: 'done',
              }
            : u,
        ),
      );
      onDocumentUploaded();
    } catch (err: any) {
      setUploads((prev) =>
        prev.map((u) =>
          u.id === tempId
            ? { ...u, status: 'error', error: err.response?.data?.detail || 'Upload failed' }
            : u,
        ),
      );
    }
  };

  return (
    <div className="space-y-3">
      {/* Drop Zone */}
      <div
        className={`border-2 border-dashed rounded-xl p-6 text-center transition-colors cursor-pointer ${
          isDragging
            ? 'border-node-primary bg-node-primary/10'
            : 'border-node-text/20 hover:border-node-primary/50'
        }`}
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        onClick={() => document.getElementById('file-input')?.click()}
      >
        <Upload className="w-8 h-8 text-node-accent mx-auto mb-2" />
        <p className="text-sm text-node-text/60">
          Drag & drop files here, or click to browse
        </p>
        <p className="text-xs text-node-text/40 mt-1">
          PDF, TXT, MD, CSV, DOCX
        </p>
        <input
          id="file-input"
          type="file"
          className="hidden"
          multiple
          accept=".pdf,.txt,.md,.csv,.docx"
          onChange={handleFileSelect}
        />
      </div>

      {/* Upload Status */}
      {uploads.length > 0 && (
        <div className="space-y-2">
          {uploads.map((doc) => (
            <div
              key={doc.id}
              className="flex items-center gap-3 bg-node-dark rounded-lg px-3 py-2"
            >
              <FileText className="w-4 h-4 text-node-accent flex-shrink-0" />
              <div className="flex-1 min-w-0">
                <p className="text-sm truncate">{doc.filename}</p>
                {doc.status === 'done' && (
                  <p className="text-xs text-green-400">
                    {doc.chunks} chunks indexed
                  </p>
                )}
                {doc.status === 'error' && (
                  <p className="text-xs text-red-400">{doc.error}</p>
                )}
              </div>
              {doc.status === 'uploading' && (
                <Loader2 className="w-4 h-4 text-node-accent animate-spin" />
              )}
              {doc.status === 'done' && (
                <Check className="w-4 h-4 text-green-400" />
              )}
              {doc.status === 'error' && (
                <X className="w-4 h-4 text-red-400" />
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
