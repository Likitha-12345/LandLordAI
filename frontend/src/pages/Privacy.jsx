import React, { useEffect, useState, useCallback } from 'react';
import { useTranslation } from 'react-i18next';
import {
  ShieldCheck,
  Lock,
  Clock,
  HardDrive,
  Trash2,
  Calendar,
  AlertCircle,
  CheckCircle2,
  FileText,
} from 'lucide-react';
import {
  getDocuments,
  deleteDocument,
  deleteAllDocuments,
} from '../services/documentService';
import {
  formatDateTime,
  formatFileSize,
  formatTimeRemaining,
} from '../components/StatusBadge';
import LoadingSpinner from '../components/LoadingSpinner';
import ConfirmDialog from '../components/ConfirmDialog';

export default function Privacy() {
  const { t } = useTranslation();
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [singleTarget, setSingleTarget] = useState(null);
  const [confirmAllOpen, setConfirmAllOpen] = useState(false);
  const [busy, setBusy] = useState(false);

  const loadDocuments = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const list = await getDocuments();
      setDocuments(list);
    } catch (err) {
      setError(err.message || 'Unable to load storage details.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  const totalBytes = documents.reduce((acc, d) => acc + (d.file_size || 0), 0);
  const latestUpload = documents.length
    ? [...documents].sort(
        (a, b) => new Date(b.upload_date) - new Date(a.upload_date)
      )[0]?.upload_date
    : null;
  const earliestExpiry = documents.length
    ? [...documents]
        .filter((d) => d.expires_at)
        .sort((a, b) => new Date(a.expires_at) - new Date(b.expires_at))[0]
        ?.expires_at
    : null;

  const handleDeleteSingle = async () => {
    if (!singleTarget) return;
    setBusy(true);
    setNotice('');
    try {
      await deleteDocument(singleTarget.document_id);
      setDocuments((prev) =>
        prev.filter((d) => d.document_id !== singleTarget.document_id)
      );
      setNotice(
        `Removed "${singleTarget.filename}" from application-controlled storage.`
      );
      setSingleTarget(null);
    } catch (err) {
      setError(err.message || 'Failed to delete document.');
      setSingleTarget(null);
    } finally {
      setBusy(false);
    }
  };

  const handleDeleteAll = async () => {
    setBusy(true);
    setNotice('');
    setError('');
    try {
      await deleteAllDocuments(documents.map((d) => d.document_id));
      setDocuments([]);
      setNotice(
        'All application-controlled document records have been removed from your workspace.'
      );
      setConfirmAllOpen(false);
    } catch (err) {
      setError(err.message || 'Failed to delete all documents.');
      setConfirmAllOpen(false);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Privacy &amp; Security</h1>
        <p className="mt-1 text-sm text-slate-600">
          Review encryption posture, scheduled document deletions, and data
          retention policies.
        </p>
      </div>

      {/* Exact Required Retention Statement */}
      <div className="flex items-start gap-3 rounded-xl border border-blue-200 bg-blue-50/70 px-5 py-4 text-sm text-navy-900">
        <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-blue-700" />
        <p className="leading-relaxed">
          Your application-controlled contract data is scheduled for deletion after
          24 hours. Backup retention and third-party AI provider retention are
          subject to their respective policies.
        </p>
      </div>

      {notice && (
        <div
          className="flex items-start gap-2.5 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"
          role="status"
        >
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      {error && (
        <div
          className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
          role="alert"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Status Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="card p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500">
              Document Storage
            </span>
            <HardDrive className="h-4 w-4 text-navy-700" />
          </div>
          <p className="mt-2.5 text-lg font-bold text-navy-900">
            {loading ? '—' : `${documents.length} files`}
          </p>
          <p className="mt-0.5 text-xs text-slate-500">
            {loading ? '' : `${formatFileSize(totalBytes)} total in workspace`}
          </p>
        </div>

        <div className="card p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500">
              Encryption Status
            </span>
            <Lock className="h-4 w-4 text-emerald-600" />
          </div>
          <p className="mt-2.5 text-lg font-bold text-emerald-700">Protected</p>
          <p className="mt-0.5 text-xs text-slate-500">
            TLS in transit • AES-256 at rest target
          </p>
        </div>

        <div className="card p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500">
              Last Upload Date
            </span>
            <Calendar className="h-4 w-4 text-blue-700" />
          </div>
          <p className="mt-2.5 text-sm font-bold text-navy-900">
            {loading ? '—' : latestUpload ? formatDateTime(latestUpload) : 'None yet'}
          </p>
          <p className="mt-0.5 text-xs text-slate-500">Most recent contract</p>
        </div>

        <div className="card p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500">
              Next Scheduled Deletion
            </span>
            <Clock className="h-4 w-4 text-amber-600" />
          </div>
          <p className="mt-2.5 text-sm font-bold text-navy-900">
            {loading
              ? '—'
              : earliestExpiry
              ? formatTimeRemaining(earliestExpiry)
              : 'No pending files'}
          </p>
          <p className="mt-0.5 text-xs text-slate-500">24h retention cycle</p>
        </div>
      </div>

      {/* Document-level Deletion Table */}
      <div className="card overflow-hidden">
        <div className="flex flex-col gap-3 border-b border-slate-200/80 px-5 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <div>
            <h2 className="text-base font-semibold text-navy-900">
              Manage Stored Document Records
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Manually remove individual records ahead of their scheduled 24-hour
              cleanup.
            </p>
          </div>
          <button
            type="button"
            disabled={documents.length === 0 || busy}
            onClick={() => setConfirmAllOpen(true)}
            className="btn-danger px-4 py-2 text-xs"
          >
            <Trash2 className="h-3.5 w-3.5" />
            <span>Delete All My Documents</span>
          </button>
        </div>

        {loading ? (
          <LoadingSpinner fullHeight label="Checking document records..." />
        ) : documents.length === 0 ? (
          <div className="px-6 py-12 text-center text-sm text-slate-500">
            No active document records are stored in your workspace.
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {documents.map((doc) => (
              <div
                key={doc.document_id}
                className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6"
              >
                <div className="flex min-w-0 items-center gap-3">
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-navy-800">
                    <FileText className="h-4 w-4" />
                  </div>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-navy-900">
                      {doc.filename}
                    </p>
                    <p className="text-xs text-slate-500">
                      Uploaded {formatDateTime(doc.upload_date)} • Scheduled deletion:{' '}
                      <span className="font-medium text-slate-700">
                        {formatTimeRemaining(doc.expires_at)}
                      </span>
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => setSingleTarget(doc)}
                  className="inline-flex shrink-0 items-center gap-1.5 self-start rounded-lg border border-red-200 bg-white px-3 py-1.5 text-xs font-medium text-red-700 transition-colors hover:bg-red-50 sm:self-auto"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  <span>Delete</span>
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Privacy Policy & Data Retention Explanation */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="card p-6">
          <h3 className="text-base font-semibold text-navy-900">
            Data Retention Explanation
          </h3>
          <ul className="mt-3 space-y-2.5 text-xs leading-relaxed text-slate-600">
            <li>
              <strong className="text-navy-900">Application Records (24 hours):</strong>{' '}
              Uploaded files and extracted analyses controlled by the ClauseWise
              application are scheduled for deletion 24 hours after upload.
            </li>
            <li>
              <strong className="text-navy-900">Backups &amp; Logs:</strong> Automated
              infrastructure backups may temporarily retain encrypted copies until
              normal rotation cycles expire.
            </li>
            <li>
              <strong className="text-navy-900">Third-Party AI Processing:</strong>{' '}
              Document excerpts sent to external AI APIs for summarization or Q&amp;A
              are governed by the respective provider&apos;s data handling and
              retention terms.
            </li>
          </ul>
        </div>

        <div className="card p-6">
          <h3 className="text-base font-semibold text-navy-900">Privacy Policy Summary</h3>
          <ul className="mt-3 space-y-2.5 text-xs leading-relaxed text-slate-600">
            <li>
              <strong className="text-navy-900">Access Control:</strong> Protected API
              requests require JWT authentication (HttpOnly secure cookies preferred;
              tokens are never placed in <code className="text-slate-800">localStorage</code>).
            </li>
            <li>
              <strong className="text-navy-900">User Isolation:</strong> Documents are
              scoped strictly to the authenticated account returned by the backend.
            </li>
            <li>
              <strong className="text-navy-900">Manual Deletion Scope:</strong> Deleting
              a record removes it from the active application workspace. It does not
              imply immediate erasure from existing encrypted backups or third-party
              provider systems.
            </li>
          </ul>
        </div>
      </div>

      <ConfirmDialog
        open={Boolean(singleTarget)}
        title="Delete Document Record?"
        description={`Remove "${singleTarget?.filename}" from your active workspace now?`}
        note="Deleting removes the application-controlled record only. Backup archives and third-party AI provider retention follow their own policies."
        confirmText="Delete Document"
        loading={busy}
        onConfirm={handleDeleteSingle}
        onCancel={() => setSingleTarget(null)}
      />

      <ConfirmDialog
        open={confirmAllOpen}
        title="Delete All My Documents?"
        description={`This will permanently remove all ${documents.length} application-controlled document records from your ClauseWise workspace.`}
        note="Deleting all application records does not guarantee immediate erasure from routine encrypted backups or third-party AI provider systems."
        confirmText="Delete All Documents"
        loading={busy}
        onConfirm={handleDeleteAll}
        onCancel={() => setConfirmAllOpen(false)}
      />
    </div>
  );
}
