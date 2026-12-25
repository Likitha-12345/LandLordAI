import React, { useEffect, useState, useCallback, useMemo } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import {
  FileText,
  Users,
  CalendarClock,
  CreditCard,
  ClipboardCheck,
  Scale,
  AlertTriangle,
  Download,
  MessageSquareText,
  ArrowLeft,
  Info,
  Sparkles,
  BookOpen,
  AlertCircle,
  ListChecks,
  Languages,
  AlignLeft,
  ScanText,
  Search,
  CheckSquare,
  Square,
  Shield,
} from 'lucide-react';
import {
  getContractAnalysis,
  runContractAnalysis,
  downloadReport,
  generateLocalizedSummary,
} from '../services/documentService';
import { SUPPORTED_LANGUAGES } from '../services/mockExtensions';
import AnalysisCard from '../components/AnalysisCard';
import StatusBadge, { formatDateTime } from '../components/StatusBadge';
import LoadingSpinner from '../components/LoadingSpinner';

const TABS = [
  { id: 'summary', label: 'Summary', icon: FileText },
  { id: 'sections', label: 'Extracted Sections', icon: AlignLeft },
  { id: 'glossary', label: 'Legal Glossary', icon: Languages },
  { id: 'parties', label: 'Parties Involved', icon: Users },
  { id: 'dates', label: 'Dates & Renewal', icon: CalendarClock },
  { id: 'payments', label: 'Payment Terms', icon: CreditCard },
  { id: 'obligations', label: 'Obligations', icon: ClipboardCheck },
  { id: 'clauses', label: 'Important Clauses', icon: Scale },
  { id: 'flags', label: 'Review Flags', icon: AlertTriangle },
  { id: 'checklist', label: 'Review Checklist', icon: ListChecks },
];

export default function Analysis() {
  const { id } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const { t } = useTranslation();
  const { preferredLanguage, changeLanguage } = useAuth();
  const initialLang = searchParams.get('lang') || preferredLanguage || 'en';

  const [language, setLanguage] = useState(initialLang);
  const [analysis, setAnalysis] = useState(null);
  const [activeTab, setActiveTab] = useState('summary');
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [downloading, setDownloading] = useState('');
  const [error, setError] = useState('');

  // Interactive filters & checklist state
  const [sectionSearch, setSectionSearch] = useState('');
  const [highlightedPage, setHighlightedPage] = useState(null);
  const [highlightedExcerpt, setHighlightedExcerpt] = useState('');
  const [translatingSummary, setTranslatingSummary] = useState(false);
  const [glossarySearch, setGlossarySearch] = useState('');
  const [partyFilter, setPartyFilter] = useState('all');
  const [clauseFilter, setClauseFilter] = useState('all');
  const [checkedItems, setCheckedItems] = useState([]);

  const loadAnalysis = useCallback(
    async (langCode) => {
      setLoading(true);
      setError('');
      try {
        let data = await getContractAnalysis(id, langCode);
        if (
          data?.status === 'completed' &&
          data?.selected_language &&
          data.selected_language !== langCode
        ) {
          // Regenerate full structured analysis in the requested language so all sections match
          data = await runContractAnalysis(id, { language: langCode });
        }
        setAnalysis(data);
      } catch (err) {
        setError(err.message || 'Unable to load contract analysis.');
      } finally {
        setLoading(false);
      }
    },
    [id]
  );

  useEffect(() => {
    loadAnalysis(language);
  }, [loadAnalysis, language]);

  useEffect(() => {
    if (!searchParams.get('lang') && preferredLanguage && preferredLanguage !== language) {
      setLanguage(preferredLanguage);
    }
  }, [preferredLanguage]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleLanguageChange = async (newLang) => {
    setLanguage(newLang);
    changeLanguage(newLang);
    setSearchParams(newLang === 'en' ? {} : { lang: newLang }, { replace: true });
    if (analysis?.status === 'completed' && analysis?.selected_language !== newLang) {
      await loadAnalysis(newLang);
    }
  };

  const fetchLocalizedSummary = async (langCode, force = false) => {
    if (!id) return;
    setTranslatingSummary(true);
    setError('');
    try {
      const res = await generateLocalizedSummary(id, langCode, force);
      setAnalysis((prev) =>
        prev
          ? {
              ...prev,
              selected_language: langCode,
              translated_summary: {
                text: res.text,
                sections: res.sections || {},
                language: langCode,
                isFallback: Boolean(res.isFallback),
                note: res.note || '',
              },
            }
          : prev
      );
    } catch (err) {
      setError(err.message || `Could not generate summary in '${langCode}'.`);
    } finally {
      setTranslatingSummary(false);
    }
  };

  const handleViewSource = (ref) => {
    const targetPage = ref?.page_number || ref?.page || null;
    setHighlightedPage(targetPage);
    setHighlightedExcerpt(ref?.excerpt || '');
    setSectionSearch('');
    setActiveTab('sections');
    setTimeout(() => {
      if (targetPage) {
        const el = document.getElementById(`contract-page-${targetPage}`);
        el?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    }, 100);
  };

  const handleRunAnalysis = async () => {
    setRunning(true);
    setError('');
    try {
      const updated = await runContractAnalysis(id, { language });
      setAnalysis(updated);
    } catch (err) {
      setError(err.message || 'Failed to run analysis on this document.');
    } finally {
      setRunning(false);
    }
  };

  const handleDownload = async (format = 'pdf') => {
    if (!analysis) return;
    setDownloading(format);
    setError('');
    try {
      await downloadReport(id, analysis.filename || id, {
        language,
        format,
        checkedIds: checkedItems,
      });
    } catch (err) {
      setError(err.message || 'Could not download report.');
    } finally {
      setDownloading('');
    }
  };

  const toggleChecklistItem = (itemId) => {
    setCheckedItems((prev) =>
      prev.includes(itemId) ? prev.filter((x) => x !== itemId) : [...prev, itemId]
    );
  };

  const uniqueParties = useMemo(() => {
    const names = (analysis?.obligations || []).map((o) => o.party);
    return ['all', ...Array.from(new Set(names))];
  }, [analysis?.obligations]);

  const uniqueClauseCategories = useMemo(() => {
    const cats = (analysis?.clauses || []).map((c) => c.category);
    return ['all', ...Array.from(new Set(cats))];
  }, [analysis?.clauses]);

  const filteredSections = (analysis?.sections || []).filter((s) => {
    const q = sectionSearch.toLowerCase();
    if (!q) return true;
    return (
      (s.title || '').toLowerCase().includes(q) ||
      (s.content || '').toLowerCase().includes(q) ||
      (s.category || '').toLowerCase().includes(q)
    );
  });

  // Deduplicate source references by (page, clause/section) and filter out generic empty labels
  const cleanSourceRefs = useMemo(() => {
    const seen = new Set();
    const out = [];
    for (const ref of analysis?.source_references || []) {
      const pageNum = ref.page_number || ref.page || 1;
      const clauseLabel = (ref.clause_name || ref.topic || ref.clause || '').trim();
      const sectionLabel = (ref.section_title || ref.section || '').trim();
      const isGeneric =
        !clauseLabel ||
        clauseLabel.toLowerCase() === `page ${pageNum}` ||
        clauseLabel.toLowerCase() === `p.${pageNum}`;
      const displayClause = isGeneric ? sectionLabel || ref.note || `Clause on Page ${pageNum}` : clauseLabel;
      const key = `${pageNum}|${displayClause.toLowerCase()}`;
      if (seen.has(key)) continue;
      seen.add(key);
      out.push({
        ...ref,
        page_number: pageNum,
        document_name: ref.document_name || analysis?.filename || 'Document',
        clause_name: displayClause,
        section_title: sectionLabel || 'Contract Clause',
        excerpt: (ref.excerpt || ref.note || '').trim(),
      });
    }
    return out;
  }, [analysis?.source_references, analysis?.filename]);

  const filteredGlossary = (analysis?.glossary || []).filter(
    (g) =>
      g.term.toLowerCase().includes(glossarySearch.toLowerCase()) ||
      g.plain_english.toLowerCase().includes(glossarySearch.toLowerCase())
  );

  const filteredObligations =
    partyFilter === 'all'
      ? analysis?.obligations || []
      : (analysis?.obligations || []).filter((o) => o.party === partyFilter);

  const filteredClauses =
    clauseFilter === 'all'
      ? analysis?.clauses || []
      : (analysis?.clauses || []).filter((c) => c.category === clauseFilter);

  const confidentialityClause = (analysis?.clauses || []).find((c) =>
    c.category.toLowerCase().includes('confidential')
  );
  const terminationClause = (analysis?.clauses || []).find((c) =>
    c.category.toLowerCase().includes('terminat')
  );
  const renewalClause = (analysis?.clauses || []).find((c) =>
    c.category.toLowerCase().includes('renew')
  );

  const activeLangMeta =
    SUPPORTED_LANGUAGES.find((l) => l.code === language) || SUPPORTED_LANGUAGES[0];

  const checklistTotal = analysis?.checklist?.length || 0;
  const checklistDone = (analysis?.checklist || []).filter((item) =>
    checkedItems.includes(item.id)
  ).length;
  const checklistPct = checklistTotal
    ? Math.round((checklistDone / checklistTotal) * 100)
    : 0;

  if (loading && !analysis) {
    return <LoadingSpinner fullHeight label="Loading contract analysis..." />;
  }

  if (error && !analysis) {
    return (
      <div className="mx-auto max-w-2xl py-10">
        <div className="card p-8 text-center">
          <AlertCircle className="mx-auto h-10 w-10 text-red-500" />
          <h2 className="mt-4 text-lg font-semibold text-navy-900">
            Analysis Unavailable
          </h2>
          <p className="mt-2 text-sm text-slate-600">{error}</p>
          <div className="mt-6 flex justify-center gap-3">
            <Link to="/documents" className="btn-secondary">
              Back to My Documents
            </Link>
            <button
              type="button"
              onClick={() => loadAnalysis(language)}
              className="btn-primary"
            >
              Try Again
            </button>
          </div>
        </div>
      </div>
    );
  }

  const isComplete = analysis?.status === 'completed';

  return (
    <div className="space-y-6">
      {/* Top Breadcrumb & Actions */}
      <div className="flex flex-col gap-4 xl:flex-row xl:items-start xl:justify-between">
        <div>
          <Link
            to="/documents"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-navy-900"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Back to My Documents</span>
          </Link>
          <div className="mt-2 flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold text-navy-900">
              {analysis?.filename || `Document ${id}`}
            </h1>
            <StatusBadge status={analysis?.status || 'pending'} />
            {analysis?.ocr_used && (
              <span className="inline-flex items-center gap-1 rounded-full border border-purple-200 bg-purple-50 px-2.5 py-0.5 text-xs font-medium text-purple-800">
                <ScanText className="h-3.5 w-3.5" />
                OCR Extracted
              </span>
            )}
          </div>
          <p className="mt-1 text-xs text-slate-500">
            ID: {analysis?.document_id || id}
            {analysis?.document_type ? ` • ${analysis.document_type}` : ''}
            {analysis?.analyzed_at
              ? ` • Analyzed ${formatDateTime(analysis.analyzed_at)}`
              : ''}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {/* Multilingual Selector */}
          <div className="flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 shadow-sm">
            <Languages className="h-4 w-4 text-blue-700" />
            <select
              value={language}
              onChange={(e) => handleLanguageChange(e.target.value)}
              aria-label="Select explanation language"
              className="bg-transparent text-xs font-semibold text-navy-900 focus:outline-none"
            >
              {SUPPORTED_LANGUAGES.map((lang) => (
                <option key={lang.code} value={lang.code}>
                  {lang.name}
                </option>
              ))}
            </select>
          </div>

          <Link to={`/assistant/${id}`} className="btn-secondary py-2 text-xs">
            <MessageSquareText className="h-4 w-4" />
            <span>{t('analysis.askAi')}</span>
          </Link>

          <button
            type="button"
            onClick={() => handleDownload('txt')}
            disabled={!isComplete || Boolean(downloading)}
            className="btn-secondary py-2 text-xs"
            title="Download plain text summary"
          >
            {downloading === 'txt' ? (
              <LoadingSpinner size="xs" />
            ) : (
              <Download className="h-4 w-4" />
            )}
            <span>.TXT</span>
          </button>

          <button
            type="button"
            onClick={() => handleDownload('pdf')}
            disabled={!isComplete || Boolean(downloading)}
            className="btn-primary py-2 text-xs"
          >
            {downloading === 'pdf' ? (
              <LoadingSpinner size="xs" className="text-white" />
            ) : (
              <Download className="h-4 w-4" />
            )}
            <span>{t('analysis.downloadReport')}</span>
          </button>
        </div>
      </div>

      {/* Informational Disclaimer */}
      <div className="flex items-start gap-2.5 rounded-xl border border-blue-200/80 bg-blue-50/60 px-4 py-3 text-xs leading-relaxed text-navy-800">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-blue-700" />
        <p>
          <strong>Informational Notice:</strong> ClauseWise summarizes document text
          using neutral labels (<em>Needs Review</em>, <em>Important</em>,{' '}
          <em>Unclear</em>, <em>Missing Information</em>) for understanding only. It
          does not provide professional legal advice or determine whether a contract is
          legally valid.
        </p>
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

      {!isComplete ? (
        <div className="card flex flex-col items-center justify-center px-6 py-16 text-center">
          <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-blue-50 text-blue-700">
            <Sparkles className="h-6 w-6" />
          </div>
          <h2 className="mt-4 text-lg font-semibold text-navy-900">
            {analysis?.status === 'processing'
              ? 'Analysis in Progress'
              : 'Analysis Not Yet Completed'}
          </h2>
          <p className="mt-1.5 max-w-md text-sm text-slate-600">
            Run AI analysis to extract sections, plain-language glossary terms,
            parties, key dates, payment terms, obligations, confidentiality clauses,
            and your review checklist.
          </p>
          <button
            type="button"
            onClick={handleRunAnalysis}
            disabled={running}
            className="btn-primary mt-6"
          >
            {running ? (
              <LoadingSpinner size="xs" className="text-white" />
            ) : (
              <Sparkles className="h-4 w-4" />
            )}
            <span>{running ? 'Running Analysis...' : 'Run Analysis Now'}</span>
          </button>
        </div>
      ) : (
        <>
          {/* Quick Snapshot Metrics */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
            <div className="card px-4 py-3.5">
              <p className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
                Sections Found
              </p>
              <p className="mt-1 text-xl font-bold text-navy-900">
                {analysis.sections?.length || 0}
              </p>
            </div>
            <div className="card px-4 py-3.5">
              <p className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
                Parties
              </p>
              <p className="mt-1 text-xl font-bold text-navy-900">
                {analysis.parties?.length || 0}
              </p>
            </div>
            <div className="card px-4 py-3.5">
              <p className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
                Legal Terms
              </p>
              <p className="mt-1 text-xl font-bold text-purple-700">
                {analysis.glossary?.length || 0}
              </p>
            </div>
            <div className="card px-4 py-3.5">
              <p className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
                Items Flagged
              </p>
              <p className="mt-1 text-xl font-bold text-amber-700">
                {analysis.potential_risks?.length || 0}
              </p>
            </div>
            <div className="card px-4 py-3.5 col-span-2 sm:col-span-1">
              <p className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
                Checklist
              </p>
              <p className="mt-1 text-xl font-bold text-emerald-700">
                {checklistDone}/{checklistTotal}
              </p>
            </div>
          </div>

          {/* Tabs Navigation */}
          <div className="border-b border-slate-200">
            <nav
              className="-mb-px flex gap-1 overflow-x-auto pb-px"
              aria-label="Contract analysis sections"
            >
              {TABS.map(({ id: tabId, label, icon: Icon }) => {
                const isActive = activeTab === tabId;
                return (
                  <button
                    key={tabId}
                    type="button"
                    onClick={() => setActiveTab(tabId)}
                    className={`inline-flex shrink-0 items-center gap-1.5 border-b-2 px-3 py-3 text-xs font-semibold transition-colors ${
                      isActive
                        ? 'border-navy-900 text-navy-900'
                        : 'border-transparent text-slate-500 hover:border-slate-300 hover:text-navy-800'
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    <span>{label}</span>
                  </button>
                );
              })}
            </nav>
          </div>

          {/* Tab Content */}
          <div className="pt-1">
            {/* 1. Summary (Multilingual) */}
            {activeTab === 'summary' && (
              <div className="grid gap-6 lg:grid-cols-3">
                <div className="card p-6 lg:col-span-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h2 className="text-base font-semibold text-navy-900">
                      Complete Contract Summary
                    </h2>
                    <div className="flex items-center gap-2">
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-blue-50 px-2.5 py-0.5 text-[11px] font-semibold text-blue-800">
                        <Languages className="h-3 w-3" />
                        {activeLangMeta.name} ({activeLangMeta.nativeName})
                      </span>
                      <button
                        type="button"
                        disabled={translatingSummary}
                        onClick={() => fetchLocalizedSummary(language, true)}
                        className="rounded-md border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                      >
                        {translatingSummary ? 'Generating...' : 'Regenerate'}
                      </button>
                    </div>
                  </div>

                  {translatingSummary && (
                    <div className="mt-3 flex items-center gap-2 rounded-lg border border-blue-200 bg-blue-50 px-3 py-2 text-xs text-blue-800">
                      <LoadingSpinner size="xs" />
                      <span>Generating summary in {activeLangMeta.name}...</span>
                    </div>
                  )}

                  {analysis.translated_summary?.note && !translatingSummary && (
                    <div
                      className={`mt-3 rounded-lg border px-3 py-2 text-xs ${
                        analysis.translated_summary.isFallback
                          ? 'border-amber-200 bg-amber-50/80 text-amber-900'
                          : 'border-blue-100 bg-blue-50/60 text-blue-800'
                      }`}
                    >
                      {analysis.translated_summary.note}
                    </div>
                  )}

                  <p
                    dir={
                      analysis.translated_summary?.isFallback
                        ? 'ltr'
                        : activeLangMeta.dir
                    }
                    className="mt-4 whitespace-pre-line text-sm leading-7 text-slate-700"
                  >
                    {analysis.translated_summary?.text || analysis.summary}
                  </p>

                  {/* Quick Highlight Row for Duration / Confidentiality / Termination */}
                  <div className="mt-6 grid gap-3 border-t border-slate-100 pt-5 sm:grid-cols-3">
                    <div className="rounded-lg border border-slate-200/80 bg-slate-50/70 p-3">
                      <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                        Renewal / Duration
                      </p>
                      <p className="mt-1 text-xs font-medium text-navy-900">
                        {renewalClause?.title || 'See Dates & Renewal tab'}
                      </p>
                    </div>
                    <div className="rounded-lg border border-slate-200/80 bg-slate-50/70 p-3">
                      <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                        Confidentiality / NDA
                      </p>
                      <p className="mt-1 text-xs font-medium text-navy-900">
                        {confidentialityClause
                          ? 'Clause detected'
                          : 'Not detected'}
                      </p>
                    </div>
                    <div className="rounded-lg border border-slate-200/80 bg-slate-50/70 p-3">
                      <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                        Termination Terms
                      </p>
                      <p className="mt-1 text-xs font-medium text-navy-900">
                        {terminationClause?.title || 'See Clauses tab'}
                      </p>
                    </div>
                  </div>
                </div>

                <div className="card p-6">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <BookOpen className="h-4 w-4 text-blue-700" />
                      <h3 className="text-sm font-semibold text-navy-900">
                        Source References
                      </h3>
                    </div>
                    <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-600">
                      {cleanSourceRefs.length} cited
                    </span>
                  </div>
                  {cleanSourceRefs.length ? (
                    <div className="mt-4 max-h-[520px] space-y-2.5 overflow-y-auto pr-1 text-xs">
                      {cleanSourceRefs.map((ref, idx) => (
                        <div
                          key={ref.chunk_id || `${ref.page_number}-${idx}`}
                          className="rounded-lg border border-slate-200/80 bg-slate-50/70 p-3 transition-colors hover:border-blue-200 hover:bg-blue-50/30"
                        >
                          <p className="truncate text-[10px] font-bold uppercase tracking-wider text-slate-500">
                            {ref.document_name}
                          </p>
                          <p className="mt-0.5 font-semibold text-navy-900">
                            Page {ref.page_number} &middot; {ref.clause_name}
                          </p>
                          {ref.excerpt && (
                            <p className="mt-1 line-clamp-2 text-[11px] italic leading-relaxed text-slate-600">
                              &ldquo;{ref.excerpt}&rdquo;
                            </p>
                          )}
                          <div className="mt-2 flex items-center justify-between gap-2">
                            <span className="rounded bg-white px-1.5 py-0.5 text-[10px] font-medium text-slate-500 ring-1 ring-slate-200">
                              {ref.section_title}
                            </span>
                            <button
                              type="button"
                              onClick={() => handleViewSource(ref)}
                              className="text-[11px] font-semibold text-blue-700 hover:text-blue-900 hover:underline"
                            >
                              View Source
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="mt-3 text-xs text-slate-500">
                      No supporting source references were found for this document.
                    </p>
                  )}
                </div>
              </div>
            )}

            {/* 2. Extracted Text & Contract Sections */}
            {activeTab === 'sections' && (
              <div className="space-y-4">
                <div className="card flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
                  <div className="relative flex-1">
                    <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                    <input
                      type="text"
                      className="input-field py-2 pl-9 text-xs"
                      placeholder="Filter extracted sections or keywords..."
                      value={sectionSearch}
                      onChange={(e) => setSectionSearch(e.target.value)}
                    />
                  </div>
                  <p className="text-xs text-slate-500">
                    {filteredSections.length} contract section(s) identified
                  </p>
                </div>

                <div className="space-y-3">
                  {filteredSections.length ? (
                    filteredSections.map((sec, idx) => {
                      const pageNum = sec.page || idx + 1;
                      const isHighlighted = highlightedPage && Number(highlightedPage) === Number(pageNum);
                      return (
                        <div
                          key={sec.id || idx}
                          id={`contract-page-${pageNum}`}
                          className={`card p-5 transition-all ${
                            isHighlighted
                              ? 'border-blue-500 bg-blue-50/30 ring-2 ring-blue-200'
                              : ''
                          }`}
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div className="flex items-center gap-2.5">
                              <span className="flex h-7 w-7 items-center justify-center rounded-md bg-navy-900 text-xs font-bold text-white">
                                {sec.section_number || pageNum}
                              </span>
                              <div>
                                <h3 className="text-sm font-semibold text-navy-900">
                                  {sec.title}
                                </h3>
                                <p className="text-[11px] text-slate-500">
                                  {sec.category} • {sec.page_range || `Page ${pageNum}`}
                                </p>
                              </div>
                            </div>
                            <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-[11px] font-medium text-slate-600">
                              {sec.extraction_method || 'Extracted Text'}
                            </span>
                          </div>
                          {isHighlighted && highlightedExcerpt && (
                            <div className="mt-3 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-[11px] text-amber-900">
                              <strong>Cited excerpt:</strong> &ldquo;{highlightedExcerpt}&rdquo;
                            </div>
                          )}
                          <p className="mt-3 whitespace-pre-wrap rounded-lg border border-slate-100 bg-slate-50/70 p-3.5 text-xs leading-relaxed text-slate-700">
                            {sec.content}
                          </p>
                        </div>
                      );
                    })
                  ) : (
                    <EmptySection label="No sections match your filter." />
                  )}
                </div>
              </div>
            )}

            {/* 3. Plain-Language Legal Glossary */}
            {activeTab === 'glossary' && (
              <div className="space-y-4">
                <div className="card flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
                  <div className="relative flex-1">
                    <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                    <input
                      type="text"
                      className="input-field py-2 pl-9 text-xs"
                      placeholder="Search legal terms (e.g., Indemnification, Holdover, Cure Period)..."
                      value={glossarySearch}
                      onChange={(e) => setGlossarySearch(e.target.value)}
                    />
                  </div>
                  <p className="text-xs text-slate-500">
                    Simple explanations of legal terminology found in this agreement
                  </p>
                </div>

                <div className="grid gap-4 md:grid-cols-2">
                  {filteredGlossary.length ? (
                    filteredGlossary.map((item, idx) => (
                      <AnalysisCard
                        key={idx}
                        icon={Languages}
                        subtitle="Legal Term Explained"
                        title={item.term}
                        description={item.plain_english}
                        source={item.source}
                      >
                        {item.why_it_matters && (
                          <div className="rounded-lg bg-purple-50/70 px-3 py-2 text-xs text-purple-900">
                            <strong>Why it matters:</strong> {item.why_it_matters}
                          </div>
                        )}
                      </AnalysisCard>
                    ))
                  ) : (
                    <EmptySection label="No glossary terms match your search." />
                  )}
                </div>
              </div>
            )}

            {/* 4. Parties Involved */}
            {activeTab === 'parties' && (
              <div className="grid gap-4 md:grid-cols-2">
                {analysis.parties?.length ? (
                  analysis.parties.map((party, idx) => (
                    <AnalysisCard
                      key={idx}
                      icon={Users}
                      subtitle={party.role}
                      title={party.name}
                      description={party.responsibilities}
                      source={party.source}
                    />
                  ))
                ) : (
                  <EmptySection label="No party details were extracted." />
                )}
              </div>
            )}

            {/* 5. Important Dates, Duration, Renewal & Termination */}
            {activeTab === 'dates' && (
              <div className="space-y-4">
                {(renewalClause || terminationClause) && (
                  <div className="grid gap-4 md:grid-cols-2">
                    {renewalClause && (
                      <AnalysisCard
                        icon={CalendarClock}
                        subtitle="Renewal Highlight"
                        title={renewalClause.title}
                        description={renewalClause.summary}
                        label={renewalClause.label}
                        source={renewalClause.source}
                        className="border-blue-200 bg-blue-50/30"
                      />
                    )}
                    {terminationClause && (
                      <AnalysisCard
                        icon={AlertTriangle}
                        subtitle="Termination Conditions"
                        title={terminationClause.title}
                        description={terminationClause.summary}
                        label={terminationClause.label}
                        source={terminationClause.source}
                        className="border-amber-200 bg-amber-50/30"
                      />
                    )}
                  </div>
                )}

                <div className="grid gap-4 md:grid-cols-2">
                  {analysis.important_dates?.length ? (
                    analysis.important_dates.map((item, idx) => (
                      <AnalysisCard
                        key={idx}
                        icon={CalendarClock}
                        subtitle={item.label}
                        title={item.date}
                        description={item.detail}
                        source={item.source}
                      />
                    ))
                  ) : (
                    <EmptySection label="No important dates were extracted." />
                  )}
                </div>
              </div>
            )}

            {/* 6. Payment Terms */}
            {activeTab === 'payments' && (
              <div className="grid gap-4 md:grid-cols-2">
                {analysis.payment_terms?.length ? (
                  analysis.payment_terms.map((term, idx) => (
                    <AnalysisCard
                      key={idx}
                      icon={CreditCard}
                      subtitle={term.frequency}
                      title={`${term.item} — ${term.amount}`}
                      source={term.source}
                    >
                      <dl className="grid gap-2 text-xs text-slate-600">
                        <div className="flex justify-between gap-3 border-b border-slate-100 pb-1.5">
                          <dt className="font-medium text-slate-500">Due Date</dt>
                          <dd className="text-right font-medium text-navy-900">
                            {term.due_date || '—'}
                          </dd>
                        </div>
                        <div>
                          <dt className="font-medium text-slate-500">
                            Stated Penalties
                          </dt>
                          <dd className="mt-0.5 text-slate-700">
                            {term.penalty || 'None noted'}
                          </dd>
                        </div>
                        <div>
                          <dt className="font-medium text-slate-500">
                            Additional Charges
                          </dt>
                          <dd className="mt-0.5 text-slate-700">
                            {term.additional_charges || 'None noted'}
                          </dd>
                        </div>
                      </dl>
                    </AnalysisCard>
                  ))
                ) : (
                  <EmptySection label="No payment terms were extracted." />
                )}
              </div>
            )}

            {/* 7. Obligations with Party Filter */}
            {activeTab === 'obligations' && (
              <div className="space-y-4">
                {uniqueParties.length > 2 && (
                  <div className="flex flex-wrap items-center gap-2">
                    {uniqueParties.map((party) => (
                      <button
                        key={party}
                        type="button"
                        onClick={() => setPartyFilter(party)}
                        className={`rounded-full border px-3.5 py-1.5 text-xs font-semibold transition-colors ${
                          partyFilter === party
                            ? 'border-navy-900 bg-navy-900 text-white'
                            : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                        }`}
                      >
                        {party === 'all' ? 'All Parties' : party}
                      </button>
                    ))}
                  </div>
                )}

                <div className="grid gap-4 md:grid-cols-2">
                  {filteredObligations.length ? (
                    filteredObligations.map((ob, idx) => (
                      <AnalysisCard
                        key={idx}
                        icon={ClipboardCheck}
                        subtitle={`${ob.party} Obligation`}
                        title={ob.party}
                        description={ob.obligation}
                        source={ob.source}
                      />
                    ))
                  ) : (
                    <EmptySection label="No obligations extracted for this filter." />
                  )}
                </div>
              </div>
            )}

            {/* 8. Important Clauses incl. Confidentiality & NDA Callout */}
            {activeTab === 'clauses' && (
              <div className="space-y-4">
                <div className="flex items-start gap-3 rounded-xl border border-indigo-200/80 bg-indigo-50/50 px-4 py-3 text-xs text-navy-900">
                  <Shield className="mt-0.5 h-4 w-4 shrink-0 text-indigo-700" />
                  <p>
                    <strong>Confidentiality &amp; Non-Disclosure Status:</strong>{' '}
                    {confidentialityClause
                      ? `Identified "${confidentialityClause.title}" (${confidentialityClause.source}).`
                      : 'No dedicated confidentiality or NDA clause was detected in the extracted sections.'}
                  </p>
                </div>

                {uniqueClauseCategories.length > 2 && (
                  <div className="flex flex-wrap items-center gap-2">
                    {uniqueClauseCategories.map((cat) => (
                      <button
                        key={cat}
                        type="button"
                        onClick={() => setClauseFilter(cat)}
                        className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
                          clauseFilter === cat
                            ? 'border-navy-900 bg-navy-900 text-white'
                            : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                        }`}
                      >
                        {cat === 'all' ? 'All Clauses' : cat}
                      </button>
                    ))}
                  </div>
                )}

                <div className="grid gap-4 md:grid-cols-2">
                  {filteredClauses.length ? (
                    filteredClauses.map((clause, idx) => (
                      <AnalysisCard
                        key={idx}
                        icon={Scale}
                        subtitle={clause.category}
                        title={clause.title}
                        description={clause.summary}
                        label={clause.label}
                        source={clause.source}
                      />
                    ))
                  ) : (
                    <EmptySection label="No major clauses match this category." />
                  )}
                </div>
              </div>
            )}

            {/* 9. Potential Risk Flags */}
            {activeTab === 'flags' && (
              <div className="grid gap-4 md:grid-cols-2">
                {analysis.potential_risks?.length ? (
                  analysis.potential_risks.map((flag, idx) => (
                    <AnalysisCard
                      key={idx}
                      icon={AlertTriangle}
                      title={flag.title}
                      description={flag.description}
                      label={flag.label}
                      source={flag.source}
                    />
                  ))
                ) : (
                  <EmptySection label="No missing sections or unclear clauses flagged." />
                )}
              </div>
            )}

            {/* 10. Interactive Review Checklist */}
            {activeTab === 'checklist' && (
              <div className="space-y-4">
                <div className="card p-5">
                  <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                    <div>
                      <h2 className="text-base font-semibold text-navy-900">
                        Important Terms Review Checklist
                      </h2>
                      <p className="mt-0.5 text-xs text-slate-500">
                        Track each key date, fee, clause, and flagged item before
                        signing. Checked states are included in downloaded reports.
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() =>
                          setCheckedItems(
                            (analysis.checklist || []).map((item) => item.id)
                          )
                        }
                        className="btn-secondary px-3 py-1.5 text-xs"
                      >
                        Mark All Reviewed
                      </button>
                      <button
                        type="button"
                        onClick={() => setCheckedItems([])}
                        className="btn-ghost px-3 py-1.5 text-xs"
                      >
                        Reset
                      </button>
                    </div>
                  </div>

                  <div className="mt-4">
                    <div className="mb-1.5 flex items-center justify-between text-xs font-medium text-slate-600">
                      <span>
                        {checklistDone} of {checklistTotal} terms reviewed
                      </span>
                      <span>{checklistPct}%</span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                      <div
                        className="h-full rounded-full bg-emerald-600 transition-all duration-300"
                        style={{ width: `${checklistPct}%` }}
                      />
                    </div>
                  </div>
                </div>

                <div className="space-y-2.5">
                  {(analysis.checklist || []).map((item) => {
                    const checked = checkedItems.includes(item.id);
                    return (
                      <button
                        key={item.id}
                        type="button"
                        onClick={() => toggleChecklistItem(item.id)}
                        className={`card flex w-full items-start gap-3.5 p-4 text-left transition-colors ${
                          checked
                            ? 'border-emerald-200 bg-emerald-50/40'
                            : 'hover:border-slate-300'
                        }`}
                      >
                        <div className="mt-0.5 shrink-0">
                          {checked ? (
                            <CheckSquare className="h-5 w-5 text-emerald-600" />
                          ) : (
                            <Square className="h-5 w-5 text-slate-400" />
                          )}
                        </div>
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <p
                              className={`text-sm font-semibold ${
                                checked
                                  ? 'text-slate-500 line-through'
                                  : 'text-navy-900'
                              }`}
                            >
                              {item.title}
                            </p>
                            <StatusBadge status={item.label} size="xs" />
                          </div>
                          <p className="mt-1 text-xs leading-relaxed text-slate-600">
                            {item.detail}
                          </p>
                          <p className="mt-2 text-[11px] text-slate-500">
                            <span className="font-medium text-slate-600">
                              {item.category}
                            </span>{' '}
                            • Source: {item.source}
                          </p>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}

function EmptySection({ label }) {
  return (
    <div className="card col-span-full px-6 py-12 text-center text-sm text-slate-500">
      {label}
    </div>
  );
}
