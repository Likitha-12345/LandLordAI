import React, { useEffect, useState, useRef, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import {
  Send,
  Info,
  Sparkles,
  AlertCircle,
  Loader2,
  Languages,
  Layers,
  Mic,
  Square,
  Paperclip,
  Volume2,
  VolumeX,
  RotateCcw,
  AudioLines,
  MessageSquare,
} from 'lucide-react';
import {
  getChatDocuments,
  uploadChatDocuments,
  askMultiDocumentQuestion,
  deleteChatDocument,
  clearConversationHistory,
  listConversations,
  getConversation,
  renameConversation,
} from '../services/documentService';
import {
  transcribeAudio,
  requestSpeech,
  sendVoiceConversation,
  findBestBrowserVoice,
  base64ToAudioUrl,
} from '../services/voiceService';
import { SUGGESTED_CHAT_QUESTIONS } from '../services/mockData';
import { SUPPORTED_LANGUAGES } from '../services/mockExtensions';
import ChatMessage from '../components/ChatMessage';
import ChatDocumentPanel from '../components/ChatDocumentPanel';
import ChatHistorySidebar from '../components/ChatHistorySidebar';
import LoadingSpinner from '../components/LoadingSpinner';

const nowTime = () =>
  new Date().toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' });

function formatDuration(seconds = 0) {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${m}:${String(s).padStart(2, '0')}`;
}

function getPreferredAudioMime() {
  if (typeof MediaRecorder === 'undefined') return '';
  const candidates = [
    'audio/webm;codecs=opus',
    'audio/webm',
    'audio/ogg;codecs=opus',
    'audio/mp4',
  ];
  return candidates.find((mime) => MediaRecorder.isTypeSupported?.(mime)) || '';
}

export default function Chatbot() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { t } = useTranslation();
  const { preferredLanguage } = useAuth();
  const endRef = useRef(null);

  // Documents & multi-document selection
  const [documents, setDocuments] = useState([]);
  const [selectedDocIds, setSelectedDocIds] = useState(id ? [id] : []);
  const [showDocPanel, setShowDocPanel] = useState(true);
  const [loadingDocs, setLoadingDocs] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadResults, setUploadResults] = useState([]);

  // Conversation state (persisted in MongoDB)
  const [conversations, setConversations] = useState([]);
  const [convSearch, setConvSearch] = useState('');
  const [showSidebar, setShowSidebar] = useState(true);
  const [conversationId, setConversationId] = useState(null);
  const [language, setLanguage] = useState(preferredLanguage || 'auto');
  const [mode, setMode] = useState('text'); // 'text' | 'voice'
  const [autoSpeak, setAutoSpeak] = useState(true);
  const [question, setQuestion] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const [messages, setMessages] = useState([]);

  // Voice recording state
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [recordSeconds, setRecordSeconds] = useState(0);
  const [transcriptionPreview, setTranscriptionPreview] = useState(false);
  const mediaRecorderRef = useRef(null);
  const audioChunksRef = useRef([]);
  const streamRef = useRef(null);
  const timerRef = useRef(null);

  // Speech playback state
  const [speechState, setSpeechState] = useState(null); // { messageId, status: loading|playing|paused, notice }
  const audioElemRef = useRef(null);
  const audioUrlRef = useRef(null);
  const utteranceRef = useRef(null);

  const stopSpeech = useCallback(() => {
    if (audioElemRef.current) {
      audioElemRef.current.pause();
      audioElemRef.current.currentTime = 0;
      audioElemRef.current = null;
    }
    if (audioUrlRef.current) {
      URL.revokeObjectURL(audioUrlRef.current);
      audioUrlRef.current = null;
    }
    if (typeof window !== 'undefined' && window.speechSynthesis) {
      window.speechSynthesis.cancel();
      utteranceRef.current = null;
    }
    setSpeechState(null);
  }, []);

  const pauseSpeech = useCallback(() => {
    if (audioElemRef.current && !audioElemRef.current.paused) {
      audioElemRef.current.pause();
      setSpeechState((prev) => (prev ? { ...prev, status: 'paused' } : null));
      return;
    }
    if (typeof window !== 'undefined' && window.speechSynthesis?.speaking) {
      window.speechSynthesis.pause();
      setSpeechState((prev) => (prev ? { ...prev, status: 'paused' } : null));
    }
  }, []);

  const resumeSpeech = useCallback(() => {
    if (audioElemRef.current && audioElemRef.current.paused) {
      audioElemRef.current.play().catch(() => {});
      setSpeechState((prev) => (prev ? { ...prev, status: 'playing' } : null));
      return;
    }
    if (typeof window !== 'undefined' && window.speechSynthesis?.paused) {
      window.speechSynthesis.resume();
      setSpeechState((prev) => (prev ? { ...prev, status: 'playing' } : null));
    }
  }, []);

  const playAudioUrl = useCallback(
    (messageId, url, notice = '') => {
      stopSpeech();
      audioUrlRef.current = url;
      const audio = new Audio(url);
      audioElemRef.current = audio;
      setSpeechState({ messageId, status: 'playing', notice });
      audio.onended = () => stopSpeech();
      audio.onerror = () => {
        setSpeechState({
          messageId,
          status: 'paused',
          notice: 'Audio playback failed in this browser.',
        });
      };
      audio.play().catch(() => {
        setSpeechState({
          messageId,
          status: 'paused',
          notice: 'Browser blocked autoplay. Click Resume to listen.',
        });
      });
    },
    [stopSpeech]
  );

  const playWithBrowserSpeech = useCallback(
    (messageId, text, langCode, reason = '') => {
      stopSpeech();
      const { supported, voice, warning } = findBestBrowserVoice(langCode);
      if (!supported) {
        setSpeechState({ messageId, status: 'paused', notice: warning });
        return;
      }
      const notice = [reason, warning].filter(Boolean).join(' ');
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = voice?.lang || langCode || 'en-US';
      if (voice) utterance.voice = voice;
      utteranceRef.current = utterance;
      utterance.onend = () => stopSpeech();
      utterance.onerror = () => stopSpeech();
      setSpeechState({ messageId, status: 'playing', notice });
      window.speechSynthesis.speak(utterance);
    },
    [stopSpeech]
  );

  const handleSpeakMessage = useCallback(
    async (msg) => {
      stopSpeech();
      setSpeechState({ messageId: msg.id, status: 'loading', notice: '' });
      try {
        const res = await requestSpeech(msg.content, msg.language || language);
        if (res.mode === 'audio' && res.url) {
          playAudioUrl(msg.id, res.url);
        } else {
          playWithBrowserSpeech(msg.id, res.text || msg.content, msg.language || language, res.reason);
        }
      } catch (err) {
        playWithBrowserSpeech(
          msg.id,
          msg.content,
          msg.language || language,
          err.message || 'Server TTS unavailable; using browser voice.'
        );
      }
    },
    [language, playAudioUrl, playWithBrowserSpeech, stopSpeech]
  );

  // Load documents and persisted conversations on mount
  const loadConversations = useCallback(async (searchTerm = '') => {
    try {
      const rows = await listConversations(searchTerm);
      setConversations(rows);
      return rows;
    } catch {
      return [];
    }
  }, []);

  const openConversation = useCallback(
    async (convId) => {
      if (!convId) return;
      stopSpeech();
      setError('');
      try {
        const detail = await getConversation(convId);
        if (!detail) return;
        setConversationId(detail.conversation_id);
        if (Array.isArray(detail.document_ids) && detail.document_ids.length > 0) {
          setSelectedDocIds(detail.document_ids);
        }
        if (detail.language) setLanguage(detail.language);
        const mapped = (detail.messages || []).map((m, idx) => ({
          id: m.message_id || `hist-${idx}`,
          role: String(m.role || 'assistant').toLowerCase(),
          content: m.content || '',
          source: m.source || null,
          citations: m.citations || [],
          ragChunks: m.rag_chunks || [],
          language: m.language || detail.language || 'en',
          timestamp: m.created_at
            ? new Date(m.created_at).toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' })
            : '',
        }));
        setMessages(mapped);
        try {
          sessionStorage.setItem('landlordai_active_conv', detail.conversation_id);
        } catch {
          // ignore storage errors
        }
      } catch (err) {
        setError(err.message || 'Unable to load selected conversation.');
      }
    },
    [stopSpeech]
  );

  const loadDocuments = useCallback(async () => {
    setLoadingDocs(true);
    try {
      const [list, convList] = await Promise.all([getChatDocuments(), loadConversations('')]);
      setDocuments(list);
      if (id && list.some((d) => d.document_id === id)) {
        setSelectedDocIds((prev) => (prev.length ? prev : [id]));
      } else if (list.length > 0) {
        const completed = list.find((d) => d.status === 'completed') || list[0];
        setSelectedDocIds((prev) => (prev.length ? prev : [completed.document_id]));
      }
      // Restore active conversation after browser refresh
      let savedConvId = null;
      try {
        savedConvId = sessionStorage.getItem('landlordai_active_conv');
      } catch {
        savedConvId = null;
      }
      if (savedConvId && convList.some((c) => c.conversation_id === savedConvId)) {
        await openConversation(savedConvId);
      }
    } catch (err) {
      setError(err.message || 'Unable to load documents.');
    } finally {
      setLoadingDocs(false);
    }
  }, [id, loadConversations, openConversation]);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  useEffect(() => {
    const t = setTimeout(() => {
      loadConversations(convSearch);
    }, 200);
    return () => clearTimeout(t);
  }, [convSearch, loadConversations]);

  // Welcome message when documents exist and messages empty
  useEffect(() => {
    if (messages.length > 0 || loadingDocs) return;
    if (selectedDocIds.length === 0) return;
    const names = documents
      .filter((d) => selectedDocIds.includes(d.document_id))
      .map((d) => d.filename);
    setMessages([
      {
        id: 'welcome-msg',
        role: 'assistant',
        content:
          names.length > 0
            ? `Hello! I'm ready to answer questions across ${names.length === 1 ? `"${names[0]}"` : `${names.length} selected documents`} using text or voice. Every answer includes document and page/sheet/slide citations.`
            : 'Hello! Upload any PDF, DOCX, TXT, MD, CSV, XLSX, PPTX, or image directly inside this chat to start asking grounded questions.',
        source: null,
        timestamp: nowTime(),
      },
    ]);
  }, [documents, loadingDocs, messages.length, selectedDocIds]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, sending, transcribing]);

  useEffect(() => {
    if (preferredLanguage && language !== preferredLanguage) {
      setLanguage(preferredLanguage);
    }
  }, [preferredLanguage]); // eslint-disable-line react-hooks/exhaustive-deps

  // Cleanup microphone & audio on unmount
  useEffect(() => {
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
      }
      stopSpeech();
    };
  }, [stopSpeech]);

  const handleToggleSelectDoc = (docId) => {
    setSelectedDocIds((prev) => {
      const next = prev.includes(docId) ? prev.filter((x) => x !== docId) : [...prev, docId];
      if (next.length === 1) {
        navigate(`/assistant/${next[0]}`, { replace: true });
      }
      return next;
    });
  };

  const handleSelectAllDocs = () => {
    if (selectedDocIds.length === documents.length) {
      setSelectedDocIds([]);
    } else {
      setSelectedDocIds(documents.map((d) => d.document_id));
    }
  };

  const handleUploadFiles = async (files) => {
    setUploading(true);
    setUploadProgress(0);
    setUploadResults([]);
    setError('');
    try {
      const res = await uploadChatDocuments(files, setUploadProgress, language);
      const uploadedItems = res?.documents || [];
      setUploadResults(uploadedItems);
      const readyIds = uploadedItems
        .filter((item) => item.status === 'ready' && item.document_id)
        .map((item) => item.document_id);

      const freshList = await getChatDocuments();
      setDocuments(freshList);
      if (readyIds.length > 0) {
        setSelectedDocIds((prev) => Array.from(new Set([...prev, ...readyIds])));
      }
    } catch (err) {
      setError(err.message || 'Failed to upload documents into chat.');
    } finally {
      setUploading(false);
    }
  };

  const handleDeleteDocument = async (docId) => {
    setError('');
    try {
      await deleteChatDocument(docId);
      setDocuments((prev) => prev.filter((d) => d.document_id !== docId));
      setSelectedDocIds((prev) => prev.filter((x) => x !== docId));
    } catch (err) {
      setError(err.message || 'Failed to delete document.');
    }
  };

  const handleNewConversation = async () => {
    stopSpeech();
    setError('');
    setTranscriptionPreview(false);
    setConversationId(null);
    setMessages([]);
    try {
      sessionStorage.removeItem('landlordai_active_conv');
    } catch {
      // ignore
    }
  };

  const handleRenameConversation = async (convId, newTitle) => {
    try {
      await renameConversation(convId, newTitle);
      await loadConversations(convSearch);
    } catch (err) {
      setError(err.message || 'Failed to rename conversation.');
    }
  };

  const handleDeleteConversation = async (convId) => {
    try {
      await clearConversationHistory(convId);
      setConversations((prev) => prev.filter((c) => c.conversation_id !== convId));
      if (conversationId === convId) {
        setConversationId(null);
        setMessages([]);
        try {
          sessionStorage.removeItem('landlordai_active_conv');
        } catch {
          // ignore
        }
      }
    } catch (err) {
      setError(err.message || 'Failed to delete conversation.');
    }
  };

  const submitQuestion = async (text, viaVoice = false) => {
    const trimmed = text.trim();
    if (!trimmed || selectedDocIds.length === 0 || sending) return;

    setError('');
    setQuestion('');
    setTranscriptionPreview(false);
    const userMsg = {
      id: `user-${Date.now()}`,
      role: 'user',
      content: trimmed,
      viaVoice,
      timestamp: nowTime(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setSending(true);

    try {
      const response = await askMultiDocumentQuestion(
        selectedDocIds,
        trimmed,
        language,
        conversationId
      );
      if (response?.conversation_id) {
        setConversationId(response.conversation_id);
        try {
          sessionStorage.setItem('landlordai_active_conv', response.conversation_id);
        } catch {
          // ignore
        }
      }
      loadConversations(convSearch);

      const aiMsg = {
        id: `ai-${Date.now()}`,
        role: 'assistant',
        content: response?.answer || 'No answer was returned.',
        source: response?.source || null,
        citations: response?.citations || [],
        ragChunks: response?.rag_chunks || [],
        retrievalMode:
          response?.retrieval_mode ||
          (selectedDocIds.length > 1 ? 'Multi-Document RAG' : 'RAG (Clause-Grounded Retrieval)'),
        language,
        timestamp: nowTime(),
      };
      setMessages((prev) => [...prev, aiMsg]);

      if (autoSpeak && mode === 'voice') {
        handleSpeakMessage(aiMsg);
      }
    } catch (err) {
      setError(err.message || 'Failed to get an answer. Please try again.');
    } finally {
      setSending(false);
    }
  };

  const startRecording = async () => {
    if (recording || transcribing || sending) return;
    stopSpeech();
    setError('');

    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setError('Audio recording is not supported in this browser.');
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const mimeType = getPreferredAudioMime();
      const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
      mediaRecorderRef.current = recorder;
      audioChunksRef.current = [];

      recorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      recorder.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
        if (timerRef.current) {
          clearInterval(timerRef.current);
          timerRef.current = null;
        }
        setRecording(false);
        setRecordSeconds(0);

        const chunks = audioChunksRef.current;
        if (!chunks.length) {
          setError('Recording was empty. Please speak clearly and try again.');
          return;
        }

        const blobType = recorder.mimeType || mimeType || 'audio/webm';
        const ext = blobType.includes('ogg') ? 'ogg' : blobType.includes('mp4') ? 'm4a' : 'webm';
        const blob = new Blob(chunks, { type: blobType });
        if (blob.size < 200) {
          setError('Recording was too short or silent. Please try again.');
          return;
        }

        if (mode === 'voice' && selectedDocIds.length > 0) {
          // Direct voice-to-voice pipeline
          setSending(true);
          try {
            const res = await sendVoiceConversation({
              audioBlob: blob,
              filename: `voice.${ext}`,
              documentIds: selectedDocIds,
              language,
              conversationId,
              enableTts: autoSpeak,
            });
            if (res.conversation_id) setConversationId(res.conversation_id);

            const userMsg = {
              id: `user-${Date.now()}`,
              role: 'user',
              content: res.transcript,
              viaVoice: true,
              timestamp: nowTime(),
            };
            const aiMsg = {
              id: `ai-${Date.now() + 1}`,
              role: 'assistant',
              content: res.answer,
              source: res.source,
              citations: res.citations || [],
              ragChunks: res.rag_chunks || [],
              retrievalMode: `Voice RAG (${res.stt_model || 'Whisper'} + GPT-OSS 120B)`,
              language: res.language || language,
              timestamp: nowTime(),
            };
            setMessages((prev) => [...prev, userMsg, aiMsg]);

            if (autoSpeak) {
              if (res.audio_base64 && !res.fallback_to_browser) {
                const url = base64ToAudioUrl(res.audio_base64, res.audio_mime_type || 'audio/wav');
                playAudioUrl(aiMsg.id, url);
              } else if (res.fallback_to_browser) {
                playWithBrowserSpeech(aiMsg.id, res.answer, res.language || language, res.tts_fallback_reason);
              }
            }
          } catch (err) {
            setError(err.message || 'Voice conversation failed. Please try again.');
          } finally {
            setSending(false);
          }
        } else {
          // Voice-to-text mode: display editable transcription preview before sending
          setTranscribing(true);
          try {
            const stt = await transcribeAudio(blob, `recording.${ext}`, language);
            setQuestion(stt.text || '');
            setTranscriptionPreview(true);
          } catch (err) {
            setError(err.message || 'Unable to transcribe audio. Please try again.');
          } finally {
            setTranscribing(false);
          }
        }
      };

      recorder.start();
      setRecording(true);
      setRecordSeconds(0);
      timerRef.current = setInterval(() => {
        setRecordSeconds((prev) => prev + 1);
      }, 1000);
    } catch (err) {
      if (err?.name === 'NotAllowedError' || err?.name === 'PermissionDeniedError') {
        setError('Microphone permission was denied. Please allow microphone access in your browser.');
      } else {
        setError('Unable to access your microphone. Check device permissions and try again.');
      }
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      mediaRecorderRef.current.stop();
    }
  };

  const handleFormSubmit = (e) => {
    e.preventDefault();
    submitQuestion(question, transcriptionPreview);
  };

  if (loadingDocs) {
    return <LoadingSpinner fullHeight label="Loading AI assistant..." />;
  }

  return (
    <div className="flex flex-col gap-4">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">
            {t('chat.title')}
          </h1>
          <p className="mt-0.5 text-sm text-slate-600">
            {t('chat.subtitle')}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Text / Voice Mode Toggle */}
          <div className="inline-flex rounded-lg border border-slate-300 bg-white p-0.5 shadow-sm">
            <button
              type="button"
              onClick={() => setMode('text')}
              className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-semibold transition-colors ${
                mode === 'text' ? 'bg-navy-900 text-white' : 'text-slate-600 hover:text-navy-900'
              }`}
            >
              <MessageSquare className="h-3.5 w-3.5" />
              <span>Text</span>
            </button>
            <button
              type="button"
              onClick={() => setMode('voice')}
              className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-semibold transition-colors ${
                mode === 'voice' ? 'bg-blue-700 text-white' : 'text-slate-600 hover:text-navy-900'
              }`}
            >
              <AudioLines className="h-3.5 w-3.5" />
              <span>Voice</span>
            </button>
          </div>

          {/* Auto-speak Toggle */}
          <button
            type="button"
            onClick={() => {
              if (autoSpeak) stopSpeech();
              setAutoSpeak((prev) => !prev);
            }}
            title={autoSpeak ? 'Auto-speak enabled' : 'Auto-speak disabled'}
            className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-semibold shadow-sm ${
              autoSpeak
                ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                : 'border-slate-300 bg-white text-slate-500'
            }`}
          >
            {autoSpeak ? <Volume2 className="h-3.5 w-3.5" /> : <VolumeX className="h-3.5 w-3.5" />}
            <span className="hidden md:inline">{autoSpeak ? 'Auto-Speak On' : 'Muted'}</span>
          </button>

          {/* Language Selector */}
          <div className="flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 shadow-sm">
            <Languages className="h-4 w-4 text-blue-700" />
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              aria-label="Select response language"
              className="bg-transparent text-xs font-semibold text-navy-900 focus:outline-none"
            >
              <option value="auto">Auto (Match Question)</option>
              {SUPPORTED_LANGUAGES.map((lang) => (
                <option key={lang.code} value={lang.code}>
                  {lang.name}
                </option>
              ))}
            </select>
          </div>

          {/* New / Clear Conversation */}
          <button
            type="button"
            onClick={handleNewConversation}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">{t('chat.newChat')}</span>
          </button>
        </div>
      </div>

      {/* Disclaimer */}
      <div className="flex items-start gap-2 rounded-xl border border-amber-200/80 bg-amber-50/70 px-4 py-2.5 text-xs text-amber-900">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
        <p>
          <strong>Disclaimer:</strong> Explanations are grounded strictly in uploaded document text
          and are not legal advice. Spoken audio uses Groq TTS when available (English) and browser
          SpeechSynthesis fallback otherwise.
        </p>
      </div>

      {/* Chat Card with Persistent History Sidebar */}
      <div className="card flex h-[calc(100vh-17rem)] min-h-[560px] flex-col overflow-hidden lg:flex-row">
        {showSidebar && (
          <ChatHistorySidebar
            conversations={conversations}
            activeConversationId={conversationId}
            searchQuery={convSearch}
            onSearchChange={setConvSearch}
            onSelectConversation={openConversation}
            onNewConversation={handleNewConversation}
            onRenameConversation={handleRenameConversation}
            onDeleteConversation={handleDeleteConversation}
          />
        )}
        <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        {/* Top Bar */}
        <div className="flex items-center justify-between border-b border-slate-200/80 bg-slate-50/70 px-4 py-2.5 sm:px-6">
          <div className="flex min-w-0 items-center gap-2.5">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-navy-900 text-white">
              <Sparkles className="h-4 w-4" />
            </div>
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold text-navy-900">
                {selectedDocIds.length === 0
                  ? 'No documents selected'
                  : selectedDocIds.length === 1
                    ? documents.find((d) => d.document_id === selectedDocIds[0])?.filename ||
                      selectedDocIds[0]
                    : `${selectedDocIds.length} documents selected`}
              </p>
              <p className="text-[11px] text-slate-500">
                {mode === 'voice'
                  ? 'Voice Mode: Record → Whisper STT → Universal RAG → Speech'
                  : 'Text Mode: Type or record editable speech transcription'}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setShowSidebar((prev) => !prev)}
              className="inline-flex items-center gap-1 rounded-full border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-navy-900 hover:bg-slate-50"
            >
              <MessageSquare className="h-3 w-3" />
              <span className="hidden sm:inline">{showSidebar ? 'Hide History' : 'History'}</span>
            </button>
            <button
              type="button"
              onClick={() => setShowDocPanel((prev) => !prev)}
              className="inline-flex items-center gap-1 rounded-full border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-navy-900 hover:bg-slate-50"
            >
              <Paperclip className="h-3 w-3" />
              <span>Documents ({documents.length})</span>
            </button>
            <span className="hidden items-center gap-1 rounded-full border border-purple-200 bg-purple-50 px-2.5 py-1 text-[11px] font-semibold text-purple-800 sm:inline-flex">
              <Layers className="h-3 w-3" />
              GPT-OSS 120B RAG
            </span>
          </div>
        </div>

        {/* Collapsible Drag-and-Drop Multi-Document Panel */}
        {showDocPanel && (
          <ChatDocumentPanel
            documents={documents}
            selectedDocIds={selectedDocIds}
            onToggleSelect={handleToggleSelectDoc}
            onSelectAll={handleSelectAllDocs}
            onUploadFiles={handleUploadFiles}
            onDeleteDocument={handleDeleteDocument}
            uploading={uploading}
            uploadProgress={uploadProgress}
            uploadResults={uploadResults}
            onClose={() => setShowDocPanel(false)}
          />
        )}

        {/* Messages */}
        <div className="flex-1 space-y-4 overflow-y-auto bg-[#fafbfc] px-4 py-5 sm:px-6">
          {selectedDocIds.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center text-center text-sm text-slate-500">
              Upload or select at least one document above to start asking questions.
            </div>
          ) : (
            messages.map((msg) => (
              <ChatMessage
                key={msg.id}
                message={msg}
                speechState={speechState}
                onSpeak={handleSpeakMessage}
                onPauseSpeech={pauseSpeech}
                onResumeSpeech={resumeSpeech}
                onStopSpeech={stopSpeech}
              />
            ))
          )}

          {transcribing && (
            <div className="flex items-center gap-2 text-xs font-medium text-blue-700">
              <Loader2 className="h-4 w-4 animate-spin" />
              <span>Transcribing your voice with Groq Whisper...</span>
            </div>
          )}

          {sending && (
            <div className="flex items-center gap-2 text-xs font-medium text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin text-blue-600" />
              <span>Searching selected documents for cited answers...</span>
            </div>
          )}

          <div ref={endRef} />
        </div>

        {/* Suggested Prompts */}
        {selectedDocIds.length > 0 && messages.length <= 1 && (
          <div className="border-t border-slate-100 bg-white px-4 pt-2.5 sm:px-6">
            <div className="flex flex-wrap gap-1.5 pb-2.5">
              {SUGGESTED_CHAT_QUESTIONS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  disabled={sending}
                  onClick={() => submitQuestion(prompt)}
                  className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700 hover:border-blue-300 hover:bg-blue-50 hover:text-blue-800 disabled:opacity-50"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Errors */}
        {error && (
          <div
            className="mx-4 mb-2 flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700 sm:mx-6"
            role="alert"
          >
            <AlertCircle className="h-3.5 w-3.5 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* Recording Status Bar */}
        {recording && (
          <div className="mx-4 mb-2 flex items-center justify-between rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-800 sm:mx-6">
            <span className="flex items-center gap-2 font-semibold">
              <span className="h-2.5 w-2.5 animate-pulse rounded-full bg-red-600" />
              Recording ({formatDuration(recordSeconds)}) —{' '}
              {mode === 'voice' ? 'will transcribe, answer & speak' : 'will preview text before sending'}
            </span>
            <button
              type="button"
              onClick={stopRecording}
              className="inline-flex items-center gap-1 rounded-md bg-red-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-red-700"
            >
              <Square className="h-3 w-3" />
              <span>Stop</span>
            </button>
          </div>
        )}

        {/* Editable Transcription Banner */}
        {transcriptionPreview && !recording && (
          <div className="mx-4 mb-2 flex items-center justify-between rounded-lg border border-blue-200 bg-blue-50 px-3 py-1.5 text-[11px] text-blue-800 sm:mx-6">
            <span>Transcribed text loaded below. Edit it if needed before pressing Send.</span>
            <button
              type="button"
              onClick={() => setTranscriptionPreview(false)}
              className="font-semibold underline"
            >
              Dismiss
            </button>
          </div>
        )}

        {/* Composer */}
        <form
          onSubmit={handleFormSubmit}
          className="flex items-center gap-2 border-t border-slate-200 bg-white px-4 py-3 sm:px-6"
        >
          <button
            type="button"
            onClick={() => setShowDocPanel((prev) => !prev)}
            aria-label="Attach documents"
            title="Upload or select documents"
            className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-slate-300 bg-white text-slate-600 hover:bg-slate-50 hover:text-navy-900"
          >
            <Paperclip className="h-4 w-4" />
          </button>

          <button
            type="button"
            disabled={transcribing || sending || (mode === 'voice' && selectedDocIds.length === 0)}
            onClick={recording ? stopRecording : startRecording}
            aria-label={recording ? 'Stop recording' : 'Start voice recording'}
            title={mode === 'voice' ? 'Speak your question' : 'Dictate text question'}
            className={`inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border transition-colors disabled:opacity-50 ${
              recording
                ? 'border-red-500 bg-red-600 text-white hover:bg-red-700'
                : 'border-slate-300 bg-white text-slate-700 hover:border-blue-400 hover:bg-blue-50 hover:text-blue-700'
            }`}
          >
            {recording ? <Square className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
          </button>

          <input
            type="text"
            className="input-field py-2.5"
            placeholder={
              mode === 'voice'
                ? 'Tap the mic to speak, or type a question...'
                : 'Ask across selected documents (clauses, sheets, slides, dates)...'
            }
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            disabled={selectedDocIds.length === 0 || sending || recording}
          />

          {speechState && (
            <button
              type="button"
              onClick={stopSpeech}
              aria-label="Stop audio playback"
              title="Stop speaking"
              className="inline-flex h-10 shrink-0 items-center gap-1 rounded-lg border border-red-200 bg-red-50 px-3 text-xs font-semibold text-red-700 hover:bg-red-100"
            >
              <Square className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Stop</span>
            </button>
          )}

          <button
            type="submit"
            disabled={!question.trim() || selectedDocIds.length === 0 || sending || recording}
            className="btn-primary shrink-0 px-4 py-2.5"
            aria-label="Send question"
          >
            <Send className="h-4 w-4" />
            <span className="hidden sm:inline">Send</span>
          </button>
        </form>
        </div>
      </div>
    </div>
  );
}
