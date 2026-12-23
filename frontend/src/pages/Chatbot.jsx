import React, { useEffect, useState, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  Send,
  FileText,
  Info,
  Sparkles,
  AlertCircle,
  Loader2,
  Languages,
  Layers,
} from 'lucide-react';
import {
  getDocuments,
  askContractQuestion,
} from '../services/documentService';
import { SUGGESTED_CHAT_QUESTIONS } from '../services/mockData';
import { SUPPORTED_LANGUAGES } from '../services/mockExtensions';
import ChatMessage from '../components/ChatMessage';
import LoadingSpinner from '../components/LoadingSpinner';

const nowTime = () =>
  new Date().toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' });

export default function Chatbot() {
  const { id } = useParams();
  const navigate = useNavigate();
  const endRef = useRef(null);

  const [documents, setDocuments] = useState([]);
  const [selectedDocId, setSelectedDocId] = useState(id || '');
  const [language, setLanguage] = useState('en');
  const [loadingDocs, setLoadingDocs] = useState(true);
  const [question, setQuestion] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const [messages, setMessages] = useState([]);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoadingDocs(true);
      try {
        const list = await getDocuments();
        if (!active) return;
        setDocuments(list);
        if (id) {
          setSelectedDocId(id);
        } else if (list.length > 0) {
          const completed = list.find((d) => d.status === 'completed') || list[0];
          setSelectedDocId(completed.document_id);
        }
      } catch (err) {
        if (active) setError(err.message || 'Unable to load contracts.');
      } finally {
        if (active) setLoadingDocs(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, [id]);

  const activeDoc = documents.find((d) => d.document_id === selectedDocId);

  useEffect(() => {
    if (!activeDoc) return;
    setMessages([
      {
        id: `welcome-${activeDoc.document_id}`,
        role: 'assistant',
        content: `Hello! I'm ready to help explain clauses in "${activeDoc.filename}". Ask a question below or pick one of the suggested prompts to get source-cited answers.`,
        source: null,
        timestamp: nowTime(),
      },
    ]);
  }, [activeDoc?.document_id]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, sending]);

  const handleSelectDoc = (newId) => {
    setSelectedDocId(newId);
    navigate(`/assistant/${newId}`, { replace: true });
    setError('');
  };

  const submitQuestion = async (text) => {
    const trimmed = text.trim();
    if (!trimmed || !selectedDocId || sending) return;

    setError('');
    setQuestion('');
    const userMsg = {
      id: `user-${Date.now()}`,
      role: 'user',
      content: trimmed,
      timestamp: nowTime(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setSending(true);

    try {
      const response = await askContractQuestion(selectedDocId, trimmed, language);
      const answerText =
        response?.answer ||
        response?.response ||
        response?.message ||
        'No answer text was returned for this question.';
      const sourceRef =
        response?.source ||
        response?.source_reference ||
        (Array.isArray(response?.sources) ? response.sources.join(', ') : null);

      setMessages((prev) => [
        ...prev,
        {
          id: `ai-${Date.now()}`,
          role: 'assistant',
          content: answerText,
          source: sourceRef,
          ragChunks: response?.rag_chunks || [],
          retrievalMode: response?.retrieval_mode || 'RAG (Clause-Grounded Retrieval)',
          timestamp: nowTime(),
        },
      ]);
    } catch (err) {
      setError(err.message || 'Failed to get an answer. Please try again.');
    } finally {
      setSending(false);
    }
  };

  const handleFormSubmit = (e) => {
    e.preventDefault();
    submitQuestion(question);
  };

  if (loadingDocs) {
    return <LoadingSpinner fullHeight label="Loading AI assistant..." />;
  }

  return (
    <div className="flex flex-col gap-5">
      {/* Header + Contract Picker */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">
            AI Contract Assistant
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Ask plain-language questions about your agreement and review cited
            clauses.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 shadow-sm">
            <Languages className="h-4 w-4 text-blue-700" />
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              aria-label="Select response language"
              className="bg-transparent text-xs font-semibold text-navy-900 focus:outline-none"
            >
              {SUPPORTED_LANGUAGES.map((lang) => (
                <option key={lang.code} value={lang.code}>
                  {lang.name}
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-center gap-2">
            <FileText className="h-4 w-4 shrink-0 text-slate-400" />
            <select
              className="input-field max-w-xs py-2 text-xs font-medium"
              value={selectedDocId}
              onChange={(e) => handleSelectDoc(e.target.value)}
              aria-label="Select contract for chat"
            >
              {documents.length === 0 ? (
                <option value="">No contracts available</option>
              ) : (
                documents.map((doc) => (
                  <option key={doc.document_id} value={doc.document_id}>
                    {doc.filename} ({doc.status})
                  </option>
                ))
              )}
            </select>
          </div>
        </div>
      </div>

      {/* Disclaimer */}
      <div className="flex items-start gap-2.5 rounded-xl border border-amber-200/80 bg-amber-50/70 px-4 py-3 text-xs leading-relaxed text-amber-900">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
        <p>
          <strong>Disclaimer:</strong> This chatbot explains document content based
          on extracted contract text and does not provide professional legal advice.
          Verify important terms directly in your signed document or with a licensed
          attorney.
        </p>
      </div>

      {/* Chat Panel */}
      <div className="card flex h-[calc(100vh-19rem)] min-h-[480px] flex-col overflow-hidden">
        {/* Selected Document Bar */}
        <div className="flex items-center justify-between border-b border-slate-200/80 bg-slate-50/70 px-5 py-3">
          <div className="flex min-w-0 items-center gap-2.5">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-navy-900 text-white">
              <Sparkles className="h-4 w-4" />
            </div>
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold text-navy-900">
                {activeDoc ? activeDoc.filename : 'No document selected'}
              </p>
              <p className="text-[11px] text-slate-500">
                {activeDoc
                  ? `${activeDoc.document_type || 'Agreement'} • ID ${activeDoc.document_id}`
                  : 'Upload a contract to begin asking questions'}
              </p>
            </div>
          </div>
          <span className="hidden items-center gap-1 rounded-full border border-purple-200 bg-purple-50 px-2.5 py-1 text-[11px] font-semibold text-purple-800 sm:inline-flex">
            <Layers className="h-3 w-3" />
            RAG Grounded
          </span>
        </div>

        {/* Message History */}
        <div className="flex-1 space-y-5 overflow-y-auto bg-[#fafbfc] px-4 py-5 sm:px-6">
          {documents.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center text-center text-sm text-slate-500">
              No contracts are uploaded yet. Upload a contract first to start a Q&amp;A
              session.
            </div>
          ) : (
            messages.map((msg) => <ChatMessage key={msg.id} message={msg} />)
          )}

          {sending && (
            <div className="flex items-center gap-2.5 text-xs font-medium text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin text-blue-600" />
              <span>Checking contract text for relevant clauses...</span>
            </div>
          )}

          <div ref={endRef} />
        </div>

        {/* Suggested Questions */}
        {documents.length > 0 && (
          <div className="border-t border-slate-100 bg-white px-4 pt-3 sm:px-6">
            <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Suggested Questions
            </p>
            <div className="flex flex-wrap gap-2 pb-3">
              {SUGGESTED_CHAT_QUESTIONS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  disabled={sending}
                  onClick={() => submitQuestion(prompt)}
                  className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 transition-colors hover:border-blue-300 hover:bg-blue-50 hover:text-blue-800 disabled:opacity-50"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        )}

        {error && (
          <div
            className="mx-4 mb-2 flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700 sm:mx-6"
            role="alert"
          >
            <AlertCircle className="h-3.5 w-3.5 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* Composer */}
        <form
          onSubmit={handleFormSubmit}
          className="flex items-center gap-3 border-t border-slate-200 bg-white px-4 py-3.5 sm:px-6"
        >
          <input
            type="text"
            className="input-field py-2.5"
            placeholder="Ask about clauses, deadlines, penalties, or responsibilities..."
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            disabled={!selectedDocId || sending}
          />
          <button
            type="submit"
            disabled={!question.trim() || !selectedDocId || sending}
            className="btn-primary shrink-0 px-4 py-2.5"
            aria-label="Send question"
          >
            <Send className="h-4 w-4" />
            <span className="hidden sm:inline">Send</span>
          </button>
        </form>
      </div>
    </div>
  );
}
