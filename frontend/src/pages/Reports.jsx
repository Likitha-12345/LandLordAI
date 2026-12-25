import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import {
  FileBarChart2,
  Download,
  Eye,
  AlertCircle,
  Upload,
  Languages,
} from 'lucide-react';
import { getDocuments, downloadReport } from '../services/documentService';
import { SUPPORTED_LANGUAGES } from '../services/mockExtensions';
import StatusBadge, { formatDateTime } from '../components/StatusBadge';
import LoadingSpinner from '../components/LoadingSpinner';

export default function Reports() {
  const { t } = useTranslation();
  const { preferredLanguage } = useAuth();
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [downloadingKey, setDownloadingKey] = useState(null);
  const [language, setLanguage] = useState(preferredLanguage || 'en');

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError('');
      try {
        const list = await getDocuments();
        if (active) setDocuments(list);
      } catch (err) {
        if (active) setError(err.message || 'Could not load reports.');
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, []);

  const handleDownload = async (doc, format = 'pdf') => {
    const key = `${doc.document_id}-${format}`;
    setDownloadingKey(key);
    setError('');
    try {
      await downloadReport(doc.document_id, doc.filename, {
        language,
        format,
      });
    } catch (err) {
      setError(err.message || 'Failed to download report.');
    } finally {
      setDownloadingKey(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">{t('reports.title')}</h1>
          <p className="mt-1 text-sm text-slate-600">
            {t('reports.subtitle')}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 shadow-sm">
            <Languages className="h-4 w-4 text-blue-700" />
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              aria-label="Select report language"
              className="bg-transparent text-xs font-semibold text-navy-900 focus:outline-none"
            >
              {SUPPORTED_LANGUAGES.map((lang) => (
                <option key={lang.code} value={lang.code}>
                  {lang.name}
                </option>
              ))}
            </select>
          </div>
          <Link to="/upload" className="btn-primary py-2">
            <Upload className="h-4 w-4" />
            <span>Upload Contract</span>
          </Link>
        </div>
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

      <div className="card overflow-hidden">
        {loading ? (
          <LoadingSpinner fullHeight label="Loading reports..." />
        ) : documents.length === 0 ? (
          <div className="flex flex-col items-center justify-center px-6 py-16 text-center">
            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-slate-100 text-slate-400">
              <FileBarChart2 className="h-6 w-6" />
            </div>
            <h3 className="mt-4 text-sm font-semibold text-navy-900">
              No reports available
            </h3>
            <p className="mt-1 max-w-sm text-xs text-slate-500">
              Reports are generated once a contract finishes AI analysis.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50/80 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-5 py-3.5 sm:px-6">Document Name</th>
                  <th className="px-4 py-3.5">Report Generation Date</th>
                  <th className="px-4 py-3.5">Report Status</th>
                  <th className="px-5 py-3.5 text-right sm:px-6">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {documents.map((doc) => {
                  const isReady =
                    doc.report_status === 'ready' || doc.status === 'completed';
                  return (
                    <tr
                      key={doc.document_id}
                      className="transition-colors hover:bg-slate-50/70"
                    >
                      <td className="px-5 py-4 sm:px-6">
                        <div className="flex items-center gap-3">
                          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-purple-50 text-purple-700">
                            <FileBarChart2 className="h-4 w-4" />
                          </div>
                          <div>
                            <p className="font-medium text-navy-900">{doc.filename}</p>
                            <p className="text-xs text-slate-400">
                              {doc.document_type || 'Agreement'} • {doc.document_id}
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className="whitespace-nowrap px-4 py-4 text-xs text-slate-600">
                        {doc.report_generated_at
                          ? formatDateTime(doc.report_generated_at)
                          : isReady
                          ? formatDateTime(doc.upload_date)
                          : 'Pending analysis'}
                      </td>
                      <td className="whitespace-nowrap px-4 py-4">
                        <StatusBadge
                          status={isReady ? 'ready' : 'pending'}
                          size="xs"
                        />
                      </td>
                      <td className="whitespace-nowrap px-5 py-4 text-right sm:px-6">
                        <div className="inline-flex items-center gap-2">
                          <Link
                            to={`/analysis/${doc.document_id}?lang=${language}`}
                            className="btn-secondary px-3 py-1.5 text-xs"
                          >
                            <Eye className="h-3.5 w-3.5" />
                            <span>View Report</span>
                          </Link>
                          <button
                            type="button"
                            disabled={!isReady || downloadingKey === `${doc.document_id}-txt`}
                            onClick={() => handleDownload(doc, 'txt')}
                            className="btn-secondary px-2.5 py-1.5 text-xs"
                          >
                            {downloadingKey === `${doc.document_id}-txt` ? (
                              <LoadingSpinner size="xs" />
                            ) : (
                              <Download className="h-3.5 w-3.5" />
                            )}
                            <span>.TXT</span>
                          </button>
                          <button
                            type="button"
                            disabled={!isReady || downloadingKey === `${doc.document_id}-pdf`}
                            onClick={() => handleDownload(doc, 'pdf')}
                            className="btn-primary px-3 py-1.5 text-xs"
                          >
                            {downloadingKey === `${doc.document_id}-pdf` ? (
                              <LoadingSpinner size="xs" className="text-white" />
                            ) : (
                              <Download className="h-3.5 w-3.5" />
                            )}
                            <span>Download PDF</span>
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
    </div>
  );
}
