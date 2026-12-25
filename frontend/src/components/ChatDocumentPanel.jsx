import React, { useRef, useState } from 'react';
import {
  UploadCloud,
  FileText,
  Trash2,
  CheckSquare,
  Square,
  X,
  Loader2,
  AlertCircle,
  ScanText,
  FileSpreadsheet,
  Presentation,
  Image as ImageIcon,
} from 'lucide-react';

const ACCEPTED_EXTENSIONS = '.pdf,.docx,.txt,.md,.csv,.xlsx,.pptx,.png,.jpg,.jpeg';
const MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024;
const MAX_FILES_PER_BATCH = 5;

function formatBytes(bytes = 0) {
  if (!bytes) return '0 B';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function fileIcon(fileType = '') {
  const type = String(fileType).toLowerCase();
  if (type === 'csv' || type === 'xlsx') return FileSpreadsheet;
  if (type === 'pptx') return Presentation;
  if (type === 'png' || type === 'jpg' || type === 'jpeg') return ImageIcon;
  return FileText;
}

export default function ChatDocumentPanel({
  documents = [],
  selectedDocIds = [],
  onToggleSelect,
  onSelectAll,
  onUploadFiles,
  onDeleteDocument,
  uploading = false,
  uploadProgress = 0,
  uploadStatusText = '',
  uploadResults = [],
  onClose,
}) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [stagedFiles, setStagedFiles] = useState([]);
  const [validationError, setValidationError] = useState('');
  const [deletingId, setDeletingId] = useState('');

  const addCandidateFiles = (fileList) => {
    setValidationError('');
    const incoming = Array.from(fileList || []);
    if (!incoming.length) return;

    const allowed = new Set(['pdf', 'docx', 'txt', 'md', 'csv', 'xlsx', 'pptx', 'png', 'jpg', 'jpeg']);
    const next = [...stagedFiles];
    const rejected = [];

    for (const file of incoming) {
      const ext = (file.name.split('.').pop() || '').toLowerCase();
      if (!allowed.has(ext)) {
        rejected.push(`${file.name} (unsupported format)`);
        continue;
      }
      if (file.size === 0) {
        rejected.push(`${file.name} (empty file)`);
        continue;
      }
      if (file.size > MAX_FILE_SIZE_BYTES) {
        rejected.push(`${file.name} (exceeds 10 MB limit)`);
        continue;
      }
      if (next.length >= MAX_FILES_PER_BATCH) {
        rejected.push(`Maximum ${MAX_FILES_PER_BATCH} files per upload batch`);
        break;
      }
      if (!next.some((f) => f.name === file.name && f.size === file.size)) {
        next.push(file);
      }
    }

    setStagedFiles(next);
    if (rejected.length > 0) {
      setValidationError(rejected.join('; '));
    }
  };

  const handleUploadSubmit = async () => {
    if (!stagedFiles.length || uploading) return;
    setValidationError('');
    await onUploadFiles(stagedFiles);
    setStagedFiles([]);
  };

  const handleDelete = async (docId) => {
    if (deletingId) return;
    setDeletingId(docId);
    try {
      await onDeleteDocument(docId);
    } finally {
      setDeletingId('');
    }
  };

  const allSelected = documents.length > 0 && selectedDocIds.length === documents.length;

  return (
    <div className="border-b border-slate-200 bg-slate-50/90 px-4 py-3 sm:px-6">
      <div className="mb-2.5 flex items-center justify-between gap-2">
        <div>
          <p className="text-xs font-semibold text-navy-900">
            Documents in RAG Workspace ({selectedDocIds.length}/{documents.length} selected)
          </p>
          <p className="text-[11px] text-slate-500">
            Upload PDF, DOCX, TXT, MD, CSV, XLSX, PPTX, PNG, or JPG (max 10 MB/file, 5 per batch).
          </p>
        </div>
        <div className="flex items-center gap-2">
          {documents.length > 1 && (
            <button
              type="button"
              onClick={onSelectAll}
              className="rounded-md border border-slate-200 bg-white px-2 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-100"
            >
              {allSelected ? 'Clear selection' : 'Select all'}
            </button>
          )}
          {onClose && (
            <button
              type="button"
              onClick={onClose}
              aria-label="Hide document panel"
              className="rounded-md p-1 text-slate-400 hover:bg-slate-200/70 hover:text-slate-700"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      {/* Drag & Drop Upload Zone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          addCandidateFiles(e.dataTransfer?.files);
        }}
        className={`flex flex-col items-center justify-center rounded-xl border-2 border-dashed px-4 py-3 text-center transition-colors sm:flex-row sm:justify-between sm:text-left ${
          dragging ? 'border-blue-500 bg-blue-50/70' : 'border-slate-300 bg-white'
        }`}
      >
        <div className="flex items-center gap-2.5">
          <UploadCloud className="h-5 w-5 shrink-0 text-blue-600" />
          <div className="text-xs">
            <span className="font-semibold text-navy-900">Drag &amp; drop files here</span>
            <span className="text-slate-500"> or browse to index directly into chat</span>
          </div>
        </div>
        <div className="mt-2 flex items-center gap-2 sm:mt-0">
          <input
            ref={inputRef}
            type="file"
            multiple
            accept={ACCEPTED_EXTENSIONS}
            className="hidden"
            onChange={(e) => {
              addCandidateFiles(e.target.files);
              e.target.value = '';
            }}
          />
          <button
            type="button"
            disabled={uploading}
            onClick={() => inputRef.current?.click()}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-navy-900 hover:bg-slate-50 disabled:opacity-50"
          >
            Choose Files
          </button>
        </div>
      </div>

      {/* Validation Error */}
      {validationError && (
        <div className="mt-2 flex items-start gap-1.5 rounded-lg border border-red-200 bg-red-50 px-3 py-1.5 text-[11px] text-red-700">
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          <span>{validationError}</span>
        </div>
      )}

      {/* Staged Files Pending Upload */}
      {stagedFiles.length > 0 && (
        <div className="mt-2.5 space-y-1.5 rounded-lg border border-blue-200 bg-blue-50/60 p-2.5">
          {stagedFiles.map((file, idx) => (
            <div
              key={`${file.name}-${idx}`}
              className="flex items-center justify-between gap-2 text-xs"
            >
              <span className="truncate font-medium text-navy-900">
                {file.name}{' '}
                <span className="font-normal text-slate-500">({formatBytes(file.size)})</span>
              </span>
              <button
                type="button"
                disabled={uploading}
                aria-label={`Remove ${file.name}`}
                onClick={() => setStagedFiles((prev) => prev.filter((_, i) => i !== idx))}
                className="text-slate-400 hover:text-red-600 disabled:opacity-40"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
          <div className="flex items-center justify-between gap-2 pt-1">
            {uploading ? (
              <div className="flex flex-1 items-center gap-2 text-[11px] font-medium text-blue-800">
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                <span>{uploadStatusText || `Uploading & indexing... ${uploadProgress}%`}</span>
                <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-blue-200">
                  <div
                    className="h-full bg-blue-600 transition-all"
                    style={{ width: `${Math.max(5, uploadProgress)}%` }}
                  />
                </div>
              </div>
            ) : (
              <span className="text-[11px] text-blue-800">
                {stagedFiles.length} file{stagedFiles.length === 1 ? '' : 's'} ready to upload &amp; index
              </span>
            )}
            <button
              type="button"
              disabled={uploading}
              onClick={handleUploadSubmit}
              className="rounded-lg bg-navy-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-navy-800 disabled:opacity-50"
            >
              {uploading ? 'Indexing...' : 'Upload & Index'}
            </button>
          </div>
        </div>
      )}

      {/* Per-file Upload Results */}
      {uploadResults.length > 0 && !uploading && (
        <div className="mt-2 space-y-1">
          {uploadResults.map((item, idx) => (
            <div
              key={`${item.filename}-${idx}`}
              className={`rounded-md px-2.5 py-1 text-[11px] ${
                item.status === 'ready'
                  ? 'border border-emerald-200 bg-emerald-50 text-emerald-800'
                  : 'border border-red-200 bg-red-50 text-red-700'
              }`}
            >
              <strong>{item.filename}</strong>:{' '}
              {item.status === 'ready'
                ? `Indexed (${item.indexed_chunks || 0} chunks)${item.ocr_used ? ' • OCR' : ''}`
                : item.error || 'Failed to process'}
            </div>
          ))}
        </div>
      )}

      {/* Existing Document Multi-Selector */}
      {documents.length > 0 && (
        <div className="mt-2.5 grid max-h-36 gap-1.5 overflow-y-auto pr-1 sm:grid-cols-2 lg:grid-cols-3">
          {documents.map((doc) => {
            const checked = selectedDocIds.includes(doc.document_id);
            const Icon = fileIcon(doc.file_type);
            return (
              <div
                key={doc.document_id}
                className={`flex items-center justify-between gap-2 rounded-lg border px-2.5 py-1.5 text-xs transition-colors ${
                  checked
                    ? 'border-blue-300 bg-blue-50/70 text-navy-900'
                    : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                }`}
              >
                <button
                  type="button"
                  onClick={() => onToggleSelect(doc.document_id)}
                  className="flex min-w-0 flex-1 items-center gap-2 text-left"
                >
                  {checked ? (
                    <CheckSquare className="h-3.5 w-3.5 shrink-0 text-blue-600" />
                  ) : (
                    <Square className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                  )}
                  <Icon className="h-3.5 w-3.5 shrink-0 text-slate-500" />
                  <div className="min-w-0">
                    <p className="truncate font-medium">{doc.filename}</p>
                    <p className="flex items-center gap-1 text-[10px] text-slate-500">
                      <span className="uppercase">{doc.file_type || 'doc'}</span>
                      <span>•</span>
                      <span>{doc.status}</span>
                      {doc.ocr_used && (
                        <>
                          <span>•</span>
                          <ScanText className="inline h-2.5 w-2.5" />
                          <span>OCR</span>
                        </>
                      )}
                    </p>
                  </div>
                </button>
                <button
                  type="button"
                  disabled={deletingId === doc.document_id}
                  onClick={() => handleDelete(doc.document_id)}
                  aria-label={`Delete ${doc.filename}`}
                  className="shrink-0 rounded p-1 text-slate-400 hover:bg-red-50 hover:text-red-600 disabled:opacity-40"
                >
                  {deletingId === doc.document_id ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Trash2 className="h-3.5 w-3.5" />
                  )}
                </button>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
