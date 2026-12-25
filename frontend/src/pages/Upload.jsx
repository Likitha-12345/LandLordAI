import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import {
  ShieldCheck,
  Sparkles,
  Info,
  AlertCircle,
  CheckCircle2,
  Clock,
  ScanText,
  Globe,
} from 'lucide-react';
import FileUpload from '../components/FileUpload';
import LoadingSpinner from '../components/LoadingSpinner';
import {
  uploadDocument,
  runContractAnalysis,
} from '../services/documentService';
import { SUPPORTED_LANGUAGES } from '../services/mockExtensions';

export default function Upload() {
  const navigate = useNavigate();
  const { t } = useTranslation();
  const { preferredLanguage } = useAuth();
  const [selectedFile, setSelectedFile] = useState(null);
  const [isScanned, setIsScanned] = useState(false);
  const [language, setLanguage] = useState(preferredLanguage || 'en');
  const [progress, setProgress] = useState(0);
  const [stage, setStage] = useState('idle'); // idle | uploading | analyzing | done
  const [error, setError] = useState('');

  const handleFilePick = (file) => {
    setSelectedFile(file);
    const lower = (file?.name || '').toLowerCase();
    const looksLikeImage = ['.png', '.jpg', '.jpeg', '.tif', '.tiff', '.webp'].some(
      (ext) => lower.endsWith(ext)
    );
    setIsScanned(looksLikeImage || lower.includes('scan'));
    setProgress(0);
    setError('');
    setStage('idle');
  };

  const handleUploadAndAnalyze = async () => {
    if (!selectedFile) return;
    setError('');
    setProgress(5);
    setStage('uploading');

    try {
      const uploaded = await uploadDocument(
        selectedFile,
        (pct) => setProgress(pct),
        { isScanned, language }
      );

      const documentId = uploaded?.document_id || uploaded?.id;
      if (!documentId) {
        throw {
          message: 'Upload succeeded, but no document ID was returned by the API.',
        };
      }

      setProgress(100);
      setStage('analyzing');

      await runContractAnalysis(documentId, { language });
      setStage('done');

      setTimeout(() => {
        navigate(`/analysis/${documentId}?lang=${language}`);
      }, 650);
    } catch (err) {
      setError(err.message || 'Upload or analysis failed. Please try again.');
      setStage('idle');
    }
  };

  const isBusy = stage === 'uploading' || stage === 'analyzing';

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">{t('upload.title')}</h1>
        <p className="mt-1 text-sm text-slate-600">
          {t('upload.subtitle')}
        </p>
      </div>

      {/* Main Upload Card */}
      <div className="card p-6 sm:p-8">
        <FileUpload
          file={selectedFile}
          onFileSelect={handleFilePick}
          onFileRemove={() => {
            setSelectedFile(null);
            setIsScanned(false);
            setProgress(0);
            setError('');
            setStage('idle');
          }}
          progress={stage !== 'idle' ? progress : null}
          disabled={isBusy}
        />

        {/* Processing Options: OCR & Language */}
        <div className="mt-5 grid gap-4 rounded-xl border border-slate-200/80 bg-slate-50/70 p-4 sm:grid-cols-2">
          <label className="flex cursor-pointer items-start gap-3">
            <input
              type="checkbox"
              checked={isScanned}
              onChange={(e) => setIsScanned(e.target.checked)}
              disabled={isBusy}
              className="mt-0.5 h-4 w-4 rounded border-slate-300 text-navy-900 focus:ring-blue-500"
            />
            <div>
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-navy-900">
                <ScanText className="h-3.5 w-3.5 text-purple-700" />
                Scanned / OCR Mode
              </span>
              <p className="mt-0.5 text-[11px] leading-relaxed text-slate-500">
                Enable OCR extraction for image-based PDFs or photographed contract
                pages.
              </p>
            </div>
          </label>

          <div>
            <label
              htmlFor="upload-language"
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-navy-900"
            >
              <Globe className="h-3.5 w-3.5 text-blue-700" />
              Explanation Language
            </label>
            <select
              id="upload-language"
              className="input-field mt-1.5 py-2 text-xs"
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              disabled={isBusy}
            >
              {SUPPORTED_LANGUAGES.map((lang) => (
                <option key={lang.code} value={lang.code}>
                  {lang.name} ({lang.nativeName})
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Exact Required Instruction */}
        <div className="mt-5 flex items-start gap-3 rounded-xl border border-blue-200/80 bg-blue-50/60 px-4 py-3.5 text-sm text-navy-800">
          <Clock className="mt-0.5 h-4 w-4 shrink-0 text-blue-700" />
          <p className="leading-relaxed">
            Your uploaded contract is processed securely. Application-controlled
            document data is scheduled for deletion after 24 hours.
          </p>
        </div>

        {/* Status messages */}
        {stage === 'analyzing' && (
          <div className="mt-5 flex items-center gap-3 rounded-xl border border-purple-200 bg-purple-50/70 px-4 py-3.5 text-sm text-purple-900">
            <LoadingSpinner size="sm" />
            <span>
              {isScanned
                ? 'Running OCR text extraction and identifying contract sections, clauses, and review checklist...'
                : 'Analyzing clauses, dates, parties, legal terms, and checklist items...'}
            </span>
          </div>
        )}

        {stage === 'done' && (
          <div className="mt-5 flex items-center gap-3 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3.5 text-sm text-emerald-800">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>Analysis complete. Opening your contract breakdown...</span>
          </div>
        )}

        {error && (
          <div
            className="mt-5 flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
            role="alert"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-xs text-slate-500">
            Accepted formats: PDF, DOCX, PNG, JPG, TIFF, WebP • Max 20 MB
          </p>
          <button
            type="button"
            onClick={handleUploadAndAnalyze}
            disabled={!selectedFile || isBusy || stage === 'done'}
            className="btn-primary px-6 py-2.5"
          >
            {isBusy ? (
              <LoadingSpinner size="xs" className="text-white" />
            ) : (
              <Sparkles className="h-4 w-4" />
            )}
            <span>
              {stage === 'uploading'
                ? 'Uploading...'
                : stage === 'analyzing'
                ? 'Analyzing Contract...'
                : 'Upload and Analyze'}
            </span>
          </button>
        </div>
      </div>

      {/* Privacy Notice Card */}
      <div className="card p-5 sm:p-6">
        <div className="flex items-start gap-3">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-navy-800">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-navy-900">
              Privacy &amp; Third-Party AI Processing Notice
            </h2>
            <p className="mt-1.5 text-xs leading-relaxed text-slate-600">
              While application-controlled document records are scheduled for automatic
              deletion after 24 hours, text excerpts transmitted to third-party AI
              processing providers and routine infrastructure backups may follow
              separate retention policies maintained by those providers.
            </p>
            <div className="mt-3 flex items-center gap-1.5 text-xs text-slate-500">
              <Info className="h-3.5 w-3.5 shrink-0 text-slate-400" />
              <span>
                ClauseWise summarizes contract wording for informational review only and
                does not provide legal advice or determine legal validity.
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
