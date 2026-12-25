import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  GitCompare,
  PlusCircle,
  MinusCircle,
  Edit3,
  AlertCircle,
  Info,
} from 'lucide-react';
import FileUpload from '../components/FileUpload';
import LoadingSpinner from '../components/LoadingSpinner';
import { compareContracts } from '../services/documentService';

const CHANGE_STYLES = {
  added: {
    label: 'Added',
    badge: 'bg-emerald-100 text-emerald-800 border-emerald-200',
    border: 'border-l-4 border-l-emerald-500',
    updatedBg: 'bg-emerald-50/70 border-emerald-200',
    icon: PlusCircle,
  },
  deleted: {
    label: 'Deleted',
    badge: 'bg-red-100 text-red-800 border-red-200',
    border: 'border-l-4 border-l-red-500',
    originalBg: 'bg-red-50/70 border-red-200',
    icon: MinusCircle,
  },
  modified: {
    label: 'Modified',
    badge: 'bg-amber-100 text-amber-900 border-amber-200',
    border: 'border-l-4 border-l-amber-500',
    updatedBg: 'bg-amber-50/70 border-amber-200',
    icon: Edit3,
  },
};

export default function Compare() {
  const { t } = useTranslation();
  const [originalFile, setOriginalFile] = useState(null);
  const [revisedFile, setRevisedFile] = useState(null);
  const [comparing, setComparing] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);
  const [changeFilter, setChangeFilter] = useState('all');

  const handleCompare = async () => {
    if (!originalFile || !revisedFile) return;
    setComparing(true);
    setError('');
    try {
      const data = await compareContracts(originalFile, revisedFile);
      setResult(data);
    } catch (err) {
      setError(err.message || 'Contract comparison failed. Please try again.');
    } finally {
      setComparing(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">{t('compare.title')}</h1>
        <p className="mt-1 text-sm text-slate-600">
          {t('compare.subtitle')}
        </p>
      </div>

      {/* Upload Two Files */}
      <div className="card p-6">
        <div className="grid gap-6 md:grid-cols-2">
          <div>
            <p className="mb-2.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
              1. Original Contract
            </p>
            <FileUpload
              compact
              inputId="compare-original"
              label="Drop original contract here"
              file={originalFile}
              onFileSelect={(file) => {
                setOriginalFile(file);
                setResult(null);
                setError('');
              }}
              onFileRemove={() => {
                setOriginalFile(null);
                setResult(null);
              }}
              disabled={comparing}
            />
          </div>

          <div>
            <p className="mb-2.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
              2. Revised Contract
            </p>
            <FileUpload
              compact
              inputId="compare-revised"
              label="Drop revised contract here"
              file={revisedFile}
              onFileSelect={(file) => {
                setRevisedFile(file);
                setResult(null);
                setError('');
              }}
              onFileRemove={() => {
                setRevisedFile(null);
                setResult(null);
              }}
              disabled={comparing}
            />
          </div>
        </div>

        {error && (
          <div
            className="mt-5 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
            role="alert"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <div className="mt-6 flex flex-col gap-3 border-t border-slate-100 pt-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex flex-wrap items-center gap-4 text-xs text-slate-600">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-emerald-500" />
              Added clause
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-red-500" />
              Deleted clause
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-amber-500" />
              Modified clause
            </span>
          </div>

          <button
            type="button"
            onClick={handleCompare}
            disabled={!originalFile || !revisedFile || comparing}
            className="btn-primary px-6 py-2.5"
          >
            {comparing ? (
              <LoadingSpinner size="xs" className="text-white" />
            ) : (
              <GitCompare className="h-4 w-4" />
            )}
            <span>{comparing ? 'Comparing Documents...' : 'Compare Contracts'}</span>
          </button>
        </div>
      </div>

      {/* Results */}
      {comparing && (
        <div className="card p-10">
          <LoadingSpinner label="Identifying clause additions, deletions, and edits..." />
        </div>
      )}

      {result && !comparing && (
        <div className="space-y-5">
          {/* Summary of Major Modifications */}
          <div className="card p-6">
            <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
              <div className="max-w-2xl">
                <h2 className="text-base font-semibold text-navy-900">
                  Summary of Major Modifications
                </h2>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">
                  {result.summary?.overview ||
                    'Clause differences detected between the uploaded drafts.'}
                </p>
              </div>

              <div className="flex shrink-0 gap-3">
                <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2 text-center">
                  <p className="text-lg font-bold text-emerald-700">
                    {result.summary?.added ?? 0}
                  </p>
                  <p className="text-[11px] font-medium text-emerald-800">Added</p>
                </div>
                <div className="rounded-lg border border-red-200 bg-red-50 px-3.5 py-2 text-center">
                  <p className="text-lg font-bold text-red-700">
                    {result.summary?.deleted ?? 0}
                  </p>
                  <p className="text-[11px] font-medium text-red-800">Deleted</p>
                </div>
                <div className="rounded-lg border border-amber-200 bg-amber-50 px-3.5 py-2 text-center">
                  <p className="text-lg font-bold text-amber-800">
                    {result.summary?.modified ?? 0}
                  </p>
                  <p className="text-[11px] font-medium text-amber-900">Modified</p>
                </div>
              </div>
            </div>
          </div>

          {/* Filter Pills */}
          <div className="flex flex-wrap items-center gap-2">
            {[
              { id: 'all', label: `All Changes (${result.changes?.length || 0})` },
              { id: 'added', label: `Added (${result.summary?.added ?? 0})` },
              { id: 'deleted', label: `Deleted (${result.summary?.deleted ?? 0})` },
              { id: 'modified', label: `Modified (${result.summary?.modified ?? 0})` },
            ].map((pill) => (
              <button
                key={pill.id}
                type="button"
                onClick={() => setChangeFilter(pill.id)}
                className={`rounded-full border px-3.5 py-1.5 text-xs font-semibold transition-colors ${
                  changeFilter === pill.id
                    ? 'border-navy-900 bg-navy-900 text-white'
                    : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                }`}
              >
                {pill.label}
              </button>
            ))}
          </div>

          {/* Detailed Clause Diffs */}
          <div className="space-y-4">
            {result.changes
              ?.filter(
                (change) =>
                  changeFilter === 'all' ||
                  change.type?.toLowerCase() === changeFilter
              )
              .map((change, idx) => {
              const kind = (change.change_type || change.type || 'modified').toLowerCase();
              const style = CHANGE_STYLES[kind] || CHANGE_STYLES.modified;
              const Icon = style.icon;
              const originalText = change.original_text ?? '';
              const updatedText = change.updated_text ?? change.revised_text ?? '';
              const origTokens = Array.isArray(change.original_tokens) ? change.original_tokens : [];
              const updTokens = Array.isArray(change.updated_tokens) ? change.updated_tokens : [];
              const pageRef =
                change.page_ref ||
                (change.original_page || change.updated_page || change.revised_page
                  ? `Original p.${change.original_page || '-'} → Updated p.${change.updated_page || change.revised_page || '-'}`
                  : '');
              const explanationText = change.ai_explanation || change.explanation || '';

              return (
                <div
                  key={change.id || idx}
                  className={`card overflow-hidden p-5 ${style.border}`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2.5">
                      <span
                        className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${style.badge}`}
                      >
                        <Icon className="h-3.5 w-3.5" />
                        {(change.change_type || style.label).toUpperCase()}
                      </span>
                      <h3 className="text-sm font-semibold text-navy-900">
                        {change.clause_name || change.clause || `Change ${idx + 1}`}
                      </h3>
                    </div>
                    {pageRef && (
                      <span className="text-xs font-medium text-slate-500">
                        {pageRef}
                      </span>
                    )}
                  </div>

                  <div className="mt-4 grid gap-4 md:grid-cols-2">
                    <div
                      className={`rounded-lg border p-3.5 text-xs leading-relaxed ${
                        style.originalBg || 'border-slate-200 bg-slate-50'
                      }`}
                    >
                      <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                        Original Text
                      </p>
                      {kind === 'added' ? (
                        <p className="italic text-slate-400">
                          Not present in the original contract.
                        </p>
                      ) : origTokens.length > 0 && kind === 'modified' ? (
                        <p className="whitespace-pre-wrap text-slate-700">
                          {origTokens.map((tok, i) =>
                            tok.kind === 'removed' ? (
                              <mark
                                key={i}
                                className="rounded bg-red-200/80 px-0.5 text-red-900 line-through decoration-red-600"
                              >
                                {tok.text}
                              </mark>
                            ) : (
                              <React.Fragment key={i}>{tok.text}</React.Fragment>
                            )
                          )}
                        </p>
                      ) : (
                        <p className="whitespace-pre-wrap text-slate-700">
                          {originalText || (
                            <span className="italic text-slate-400">
                              No original text extracted for this clause.
                            </span>
                          )}
                        </p>
                      )}
                    </div>

                    <div
                      className={`rounded-lg border p-3.5 text-xs leading-relaxed ${
                        style.updatedBg || 'border-slate-200 bg-slate-50'
                      }`}
                    >
                      <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                        Updated Text
                      </p>
                      {kind === 'deleted' ? (
                        <p className="italic text-red-700">
                          Removed in the revised contract.
                        </p>
                      ) : updTokens.length > 0 && kind === 'modified' ? (
                        <p className="whitespace-pre-wrap text-slate-800">
                          {updTokens.map((tok, i) =>
                            tok.kind === 'added' ? (
                              <mark
                                key={i}
                                className="rounded bg-emerald-200/90 px-0.5 font-semibold text-emerald-950"
                              >
                                {tok.text}
                              </mark>
                            ) : (
                              <React.Fragment key={i}>{tok.text}</React.Fragment>
                            )
                          )}
                        </p>
                      ) : (
                        <p className="whitespace-pre-wrap text-slate-800">
                          {updatedText || (
                            <span className="italic text-slate-400">
                              Updated text unavailable for this change.
                            </span>
                          )}
                        </p>
                      )}
                    </div>
                  </div>

                  {(explanationText || change.impact) && (
                    <div className="mt-3.5 space-y-1.5 rounded-lg bg-slate-50 px-3.5 py-2.5 text-xs text-slate-600">
                      {explanationText && (
                        <div className="flex items-start gap-2">
                          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-blue-600" />
                          <span>
                            <strong className="text-navy-900">Change explanation:</strong>{' '}
                            {explanationText}
                          </span>
                        </div>
                      )}
                      {change.impact && (
                        <p className="pl-5 text-[11px] text-slate-600">
                          <strong className="text-navy-900">Potential impact:</strong>{' '}
                          {change.impact}
                        </p>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
