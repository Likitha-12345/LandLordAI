import React, { useEffect, useState, useCallback } from 'react';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import {
  FileText,
  CheckCircle2,
  Clock,
  AlertTriangle,
  Upload,
  Eye,
  Trash2,
  RefreshCw,
  AlertCircle,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { getDocuments, deleteDocument } from '../services/documentService';
import StatusBadge, {
  formatDate,
  formatTimeRemaining,
} from '../components/StatusBadge';
import LoadingSpinner from '../components/LoadingSpinner';
import ConfirmDialog from '../components/ConfirmDialog';

export default function Dashboard() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const loadDocuments = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await getDocuments();
      setDocuments(data);
    } catch (err) {
      setError(err.message || 'Could not load documents.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  const handleDeleteConfirm = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await deleteDocument(deleteTarget.document_id);
      setDocuments((prev) =>
        prev.filter((d) => d.document_id !== deleteTarget.document_id)
      );
      setDeleteTarget(null);
    } catch (err) {
      setError(err.message || 'Failed to delete document.');
      setDeleteTarget(null);
    } finally {
      setDeleting(false);
    }
  };

  const completedCount = documents.filter((d) => d.status === 'completed').length;
  const processingCount = documents.filter(
    (d) => d.status === 'processing' || d.status === 'uploaded'
  ).length;
  const expiringCount = documents.filter((d) => {
    if (!d.expires_at) return false;
    const hoursLeft = (new Date(d.expires_at).getTime() - Date.now()) / 3600000;
    return hoursLeft <= 6;
  }).length;

  const stats = [
    {
      label: 'Total Uploaded Documents',
      value: documents.length,
      icon: FileText,
      tone: 'bg-navy-50 text-navy-800',
    },
    {
      label: 'Completed Analyses',
      value: completedCount,
      icon: CheckCircle2,
      tone: 'bg-emerald-50 text-emerald-700',
    },
    {
      label: 'Processing Documents',
      value: processingCount,
      icon: Clock,
      tone: 'bg-blue-50 text-blue-700',
    },
    {
      label: 'Expiring Documents',
      value: expiringCount,
      icon: AlertTriangle,
      tone: 'bg-amber-50 text-amber-700',
    },
  ];

  const firstName = user?.name?.split(' ')[0] || 'there';

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">
            {t('dashboard.title')} — {firstName}
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            {t('dashboard.subtitle')}
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={loadDocuments}
            className="btn-secondary py-2"
            disabled={loading}
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            <span className="hidden sm:inline">Refresh</span>
          </button>
          <Link to="/upload" className="btn-primary py-2">
            <Upload className="h-4 w-4" />
            <span>Upload New Contract</span>
          </Link>
        </div>
      </div>

      {/* Stat Cards */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {stats.map(({ label, value, icon: Icon, tone }) => (
          <div key={label} className="card p-5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-500">{label}</span>
              <div className={`flex h-9 w-9 items-center justify-center rounded-lg ${tone}`}>
                <Icon className="h-4 w-4" />
              </div>
            </div>
            <p className="mt-3 text-3xl font-bold tracking-tight text-navy-900">
              {loading ? '—' : value}
            </p>
          </div>
        ))}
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

      {/* Recent Documents Table */}
      <div className="card overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-200/80 px-5 py-4 sm:px-6">
          <div>
            <h2 className="text-base font-semibold text-navy-900">
              Recent Documents
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Application-controlled records are scheduled for removal after 24 hours.
            </p>
          </div>
          <Link
            to="/documents"
            className="text-xs font-semibold text-blue-700 hover:text-blue-800 hover:underline"
          >
            View all
          </Link>
        </div>

        {loading ? (
          <LoadingSpinner fullHeight label="Loading your documents..." />
        ) : documents.length === 0 ? (
          <div className="flex flex-col items-center justify-center px-6 py-14 text-center">
            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-slate-100 text-slate-400">
              <FileText className="h-6 w-6" />
            </div>
            <h3 className="mt-4 text-sm font-semibold text-navy-900">
              No contracts uploaded yet
            </h3>
            <p className="mt-1 max-w-sm text-xs text-slate-500">
              Upload a PDF or DOCX agreement to generate a plain-language summary and
              extract key clauses.
            </p>
            <Link to="/upload" className="btn-primary mt-5 py-2 text-xs">
              <Upload className="h-4 w-4" />
              <span>Upload New Contract</span>
            </Link>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50/80 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-5 py-3.5 sm:px-6">Document Name</th>
                  <th className="px-4 py-3.5">Type</th>
                  <th className="px-4 py-3.5">Upload Date</th>
                  <th className="px-4 py-3.5">Status</th>
                  <th className="px-4 py-3.5">Expiry Time</th>
                  <th className="px-5 py-3.5 text-right sm:px-6">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {documents.slice(0, 6).map((doc) => {
                  const hoursLeft = doc.expires_at
                    ? (new Date(doc.expires_at).getTime() - Date.now()) / 3600000
                    : 24;
                  return (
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
                            <p className="max-w-[220px] truncate font-medium text-navy-900 sm:max-w-[280px]">
                              {doc.filename}
                            </p>
                            <p className="text-xs text-slate-400">
                              ID: {doc.document_id}
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className="whitespace-nowrap px-4 py-4 text-xs text-slate-600">
                        {doc.document_type || 'Agreement'}
                      </td>
                      <td className="whitespace-nowrap px-4 py-4 text-xs text-slate-600">
                        {formatDate(doc.upload_date)}
                      </td>
                      <td className="whitespace-nowrap px-4 py-4">
                        <StatusBadge status={doc.status} size="xs" />
                      </td>
                      <td className="whitespace-nowrap px-4 py-4 text-xs">
                        <span
                          className={
                            hoursLeft <= 6
                              ? 'font-medium text-amber-700'
                              : 'text-slate-600'
                          }
                        >
                          {formatTimeRemaining(doc.expires_at)}
                        </span>
                      </td>
                      <td className="whitespace-nowrap px-5 py-4 text-right sm:px-6">
                        <div className="inline-flex items-center justify-end gap-2">
                          <Link
                            to={`/analysis/${doc.document_id}`}
                            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-navy-900 transition-colors hover:border-slate-300 hover:bg-slate-50"
                          >
                            <Eye className="h-3.5 w-3.5" />
                            <span>View Analysis</span>
                          </Link>
                          <button
                            type="button"
                            onClick={() => setDeleteTarget(doc)}
                            className="rounded-lg p-1.5 text-slate-400 transition-colors hover:bg-red-50 hover:text-red-600"
                            aria-label={`Delete ${doc.filename}`}
                            title="Delete document"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Contract Record?"
        description={`Are you sure you want to delete "${deleteTarget?.filename}" from your ClauseWise workspace?`}
        note="Deleting removes the application-controlled document record. Backup archives and third-party AI provider retention remain governed by their respective policies."
        confirmText="Delete Document"
        loading={deleting}
        onConfirm={handleDeleteConfirm}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
