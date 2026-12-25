import React, { useEffect, useState, useCallback } from 'react';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import {
  FileText,
  Search,
  Upload,
  Eye,
  MessageSquareText,
  Download,
  Trash2,
  AlertCircle,
} from 'lucide-react';
import {
  getDocuments,
  deleteDocument,
  downloadReport,
} from '../services/documentService';
import StatusBadge, {
  formatDate,
  formatFileSize,
  formatTimeRemaining,
} from '../components/StatusBadge';
import LoadingSpinner from '../components/LoadingSpinner';
import ConfirmDialog from '../components/ConfirmDialog';

export default function MyDocuments() {
  const { t } = useTranslation();
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [downloadingId, setDownloadingId] = useState(null);

  const loadDocuments = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await getDocuments();
      setDocuments(data);
    } catch (err) {
      setError(err.message || 'Failed to retrieve your documents.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await deleteDocument(deleteTarget.document_id);
      setDocuments((prev) =>
        prev.filter((d) => d.document_id !== deleteTarget.document_id)
      );
      setDeleteTarget(null);
    } catch (err) {
      setError(err.message || 'Could not delete document.');
      setDeleteTarget(null);
    } finally {
      setDeleting(false);
    }
  };

  const handleDownload = async (doc) => {
    setDownloadingId(doc.document_id);
    setError('');
    try {
      await downloadReport(doc.document_id, doc.filename);
    } catch (err) {
      setError(err.message || 'Report download failed.');
    } finally {
      setDownloadingId(null);
    }
  };

  const filtered = documents.filter((doc) => {
    const matchesSearch =
      doc.filename.toLowerCase().includes(searchQuery.toLowerCase()) ||
      (doc.document_type || '').toLowerCase().includes(searchQuery.toLowerCase()) ||
      doc.document_id.toLowerCase().includes(searchQuery.toLowerCase());
    const matchesStatus =
      statusFilter === 'all' || doc.status.toLowerCase() === statusFilter;
    return matchesSearch && matchesStatus;
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">{t('documents.title')}</h1>
          <p className="mt-1 text-sm text-slate-600">
            {t('documents.subtitle')}
          </p>
        </div>
        <Link to="/upload" className="btn-primary py-2">
          <Upload className="h-4 w-4" />
          <span>Upload Contract</span>
        </Link>
      </div>

      {/* Filters */}
      <div className="card flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            className="input-field py-2 pl-9"
            placeholder="Search by file name, contract type, or ID..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        </div>

        <select
          className="input-field w-full py-2 sm:w-48"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          aria-label="Filter by status"
        >
          <option value="all">All Statuses</option>
          <option value="completed">Completed</option>
          <option value="processing">Processing</option>
          <option value="uploaded">Uploaded</option>
          <option value="failed">Failed</option>
        </select>
      </div>

      {error && (
        <div
          className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
          role="alert"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Documents Table */}
      <div className="card overflow-hidden">
        {loading ? (
          <LoadingSpinner fullHeight label="Loading documents..." />
        ) : filtered.length === 0 ? (
          <div className="flex flex-col items-center justify-center px-6 py-16 text-center">
            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-slate-100 text-slate-400">
              <FileText className="h-6 w-6" />
            </div>
            <h3 className="mt-4 text-sm font-semibold text-navy-900">
              {documents.length === 0
                ? 'No documents found'
                : 'No matching documents'}
            </h3>
            <p className="mt-1 text-xs text-slate-500">
              {documents.length === 0
                ? 'Upload your first contract to begin analyzing clauses.'
                : 'Try adjusting your search query or status filter.'}
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50/80 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-5 py-3.5 sm:px-6">Document</th>
                  <th className="px-4 py-3.5">Type</th>
                  <th className="px-4 py-3.5">Size</th>
                  <th className="px-4 py-3.5">Uploaded</th>
                  <th className="px-4 py-3.5">Status</th>
                  <th className="px-4 py-3.5">Expiry</th>
                  <th className="px-5 py-3.5 text-right sm:px-6">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {filtered.map((doc) => (
                  <tr
                    key={doc.document_id}
                    className="transition-colors hover:bg-slate-50/70"
                  >
                    <td className="px-5 py-4 sm:px-6">
                      <div className="flex items-center gap-3">
                        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-blue-50 text-blue-700">
                          <FileText className="h-4 w-4" />
                        </div>
                        <div className="min-w-0">
                          <p className="max-w-[210px] truncate font-medium text-navy-900 sm:max-w-[260px]">
                            {doc.filename}
                          </p>
                          <p className="text-xs text-slate-400">
                            {doc.document_id}
                            {doc.pages ? ` • ${doc.pages} pages` : ''}
                          </p>
                        </div>
                      </div>
                    </td>
                    <td className="whitespace-nowrap px-4 py-4 text-xs text-slate-600">
                      {doc.document_type || 'Agreement'}
                    </td>
                    <td className="whitespace-nowrap px-4 py-4 text-xs text-slate-600">
                      {formatFileSize(doc.file_size)}
                    </td>
                    <td className="whitespace-nowrap px-4 py-4 text-xs text-slate-600">
                      {formatDate(doc.upload_date)}
                    </td>
                    <td className="whitespace-nowrap px-4 py-4">
                      <StatusBadge status={doc.status} size="xs" />
                    </td>
                    <td className="whitespace-nowrap px-4 py-4 text-xs text-slate-600">
                      {formatTimeRemaining(doc.expires_at)}
                    </td>
                    <td className="whitespace-nowrap px-5 py-4 text-right sm:px-6">
                      <div className="inline-flex items-center gap-1.5">
                        <Link
                          to={`/analysis/${doc.document_id}`}
                          className="rounded-lg border border-slate-200 bg-white p-1.5 text-navy-800 hover:bg-slate-50"
                          title="View Analysis"
                          aria-label={`View analysis for ${doc.filename}`}
                        >
                          <Eye className="h-4 w-4" />
                        </Link>
                        <Link
                          to={`/assistant/${doc.document_id}`}
                          className="rounded-lg border border-slate-200 bg-white p-1.5 text-blue-700 hover:bg-blue-50"
                          title="Ask AI Assistant"
                          aria-label={`Ask AI about ${doc.filename}`}
                        >
                          <MessageSquareText className="h-4 w-4" />
                        </Link>
                        {doc.status === 'completed' && (
                          <button
                            type="button"
                            onClick={() => handleDownload(doc)}
                            disabled={downloadingId === doc.document_id}
                            className="rounded-lg border border-slate-200 bg-white p-1.5 text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                            title="Download Report"
                            aria-label={`Download report for ${doc.filename}`}
                          >
                            <Download className="h-4 w-4" />
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => setDeleteTarget(doc)}
                          className="rounded-lg border border-transparent p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600"
                          title="Delete Document"
                          aria-label={`Delete ${doc.filename}`}
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Document?"
        description={`Remove "${deleteTarget?.filename}" from your application workspace?`}
        note="Application-controlled data is deleted immediately. Backup archives and third-party AI provider retention follow their own policies."
        confirmText="Delete"
        loading={deleting}
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
