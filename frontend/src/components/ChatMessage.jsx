import React, { useState } from 'react';
import {
  ShieldCheck,
  User,
  BookOpen,
  ChevronDown,
  ChevronUp,
  Layers,
  Volume2,
  Pause,
  Play,
  Square,
  Loader2,
  Mic,
} from 'lucide-react';

export default function ChatMessage({
  message,
  speechState = null,
  onSpeak,
  onPauseSpeech,
  onResumeSpeech,
  onStopSpeech,
}) {
  const [showChunks, setShowChunks] = useState(false);
  const isUser = message.role === 'user';

  if (isUser) {
    return (
      <div className="flex items-start justify-end gap-3">
        <div className="max-w-[85%] rounded-2xl rounded-tr-sm bg-navy-900 px-4 py-3 text-sm leading-relaxed text-white shadow-sm sm:max-w-[75%]">
          {message.viaVoice && (
            <div className="mb-1 inline-flex items-center gap-1 rounded-full bg-white/15 px-2 py-0.5 text-[10px] font-medium text-blue-100">
              <Mic className="h-2.5 w-2.5" />
              <span>Voice</span>
            </div>
          )}
          <p className="whitespace-pre-line">{message.content}</p>
          {message.timestamp && (
            <p className="mt-1.5 text-right text-[10px] text-slate-300">
              {message.timestamp}
            </p>
          )}
        </div>
        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-200 text-slate-700">
          <User className="h-4 w-4" />
        </div>
      </div>
    );
  }

  const hasChunks = Array.isArray(message.ragChunks) && message.ragChunks.length > 0;
  const hasCitations = Array.isArray(message.citations) && message.citations.length > 0;
  const isActiveSpeech = speechState?.messageId === message.id;
  const isLoadingSpeech = isActiveSpeech && speechState?.status === 'loading';
  const isPlayingSpeech = isActiveSpeech && speechState?.status === 'playing';
  const isPausedSpeech = isActiveSpeech && speechState?.status === 'paused';

  return (
    <div className="flex items-start gap-3">
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-blue-50 text-blue-700 ring-1 ring-blue-200/70">
        <ShieldCheck className="h-4 w-4" />
      </div>
      <div className="max-w-[88%] rounded-2xl rounded-tl-sm border border-slate-200 bg-white px-4 py-3.5 text-sm leading-relaxed text-slate-700 shadow-card sm:max-w-[80%]">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          {message.retrievalMode && (
            <div className="inline-flex items-center gap-1 rounded-full bg-purple-50 px-2 py-0.5 text-[10px] font-semibold text-purple-800 ring-1 ring-purple-200/70">
              <Layers className="h-3 w-3" />
              <span>{message.retrievalMode}</span>
            </div>
          )}

          {/* TTS Playback Controls */}
          {onSpeak && message.content && (
            <div className="flex items-center gap-1">
              {!isActiveSpeech && (
                <button
                  type="button"
                  onClick={() => onSpeak(message)}
                  aria-label="Read answer aloud"
                  className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-medium text-slate-600 transition-colors hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700"
                >
                  <Volume2 className="h-3 w-3" />
                  <span>Speak</span>
                </button>
              )}

              {isLoadingSpeech && (
                <span className="inline-flex items-center gap-1 rounded-md bg-blue-50 px-2 py-0.5 text-[11px] font-medium text-blue-700">
                  <Loader2 className="h-3 w-3 animate-spin" />
                  <span>Generating audio...</span>
                </span>
              )}

              {isPlayingSpeech && (
                <>
                  <button
                    type="button"
                    onClick={onPauseSpeech}
                    aria-label="Pause audio"
                    className="inline-flex items-center gap-1 rounded-md border border-blue-200 bg-blue-50 px-2 py-0.5 text-[11px] font-medium text-blue-700 hover:bg-blue-100"
                  >
                    <Pause className="h-3 w-3" />
                    <span>Pause</span>
                  </button>
                  <button
                    type="button"
                    onClick={onStopSpeech}
                    aria-label="Stop audio"
                    className="inline-flex items-center gap-1 rounded-md border border-red-200 bg-red-50 px-2 py-0.5 text-[11px] font-medium text-red-700 hover:bg-red-100"
                  >
                    <Square className="h-3 w-3" />
                    <span>Stop</span>
                  </button>
                </>
              )}

              {isPausedSpeech && (
                <>
                  <button
                    type="button"
                    onClick={onResumeSpeech}
                    aria-label="Resume audio"
                    className="inline-flex items-center gap-1 rounded-md border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700 hover:bg-emerald-100"
                  >
                    <Play className="h-3 w-3" />
                    <span>Resume</span>
                  </button>
                  <button
                    type="button"
                    onClick={onStopSpeech}
                    aria-label="Stop audio"
                    className="inline-flex items-center gap-1 rounded-md border border-red-200 bg-red-50 px-2 py-0.5 text-[11px] font-medium text-red-700 hover:bg-red-100"
                  >
                    <Square className="h-3 w-3" />
                    <span>Stop</span>
                  </button>
                </>
              )}
            </div>
          )}
        </div>

        <p className="whitespace-pre-line">{message.content}</p>

        {isActiveSpeech && speechState?.notice && (
          <p className="mt-2 rounded-md border border-amber-200 bg-amber-50 px-2.5 py-1 text-[11px] text-amber-800">
            {speechState.notice}
          </p>
        )}

        {/* Multi-document Citation Badges */}
        {hasCitations && (
          <div className="mt-3 flex flex-wrap gap-1.5">
            {message.citations.map((cite, idx) => (
              <span
                key={`${cite.document_id || 'doc'}-${idx}`}
                className="inline-flex items-center gap-1 rounded-md border border-emerald-200 bg-emerald-50/70 px-2 py-0.5 text-[11px] font-medium text-emerald-800"
              >
                <BookOpen className="h-3 w-3 shrink-0" />
                <span>{cite.location || cite.filename || `Source ${idx + 1}`}</span>
              </span>
            ))}
          </div>
        )}

        <div className="mt-3 flex flex-wrap items-center gap-2">
          {!hasCitations && message.source && (
            <div className="inline-flex items-center gap-1.5 rounded-md border border-blue-100 bg-blue-50/70 px-2.5 py-1 text-xs font-medium text-blue-800">
              <BookOpen className="h-3.5 w-3.5 shrink-0" />
              <span>Source: {message.source}</span>
            </div>
          )}

          {hasChunks && (
            <button
              type="button"
              onClick={() => setShowChunks((prev) => !prev)}
              className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-600 transition-colors hover:bg-slate-100 hover:text-navy-900"
            >
              <span>
                {showChunks ? 'Hide' : 'View'} {message.ragChunks.length} Retrieved{' '}
                {message.ragChunks.length === 1 ? 'Excerpt' : 'Excerpts'}
              </span>
              {showChunks ? (
                <ChevronUp className="h-3.5 w-3.5" />
              ) : (
                <ChevronDown className="h-3.5 w-3.5" />
              )}
            </button>
          )}
        </div>

        {hasChunks && showChunks && (
          <div className="mt-3 space-y-2 border-t border-slate-100 pt-3">
            {message.ragChunks.map((chunk, idx) => {
              const score =
                typeof chunk.relevance === 'number'
                  ? chunk.relevance
                  : typeof chunk.score === 'number'
                    ? chunk.score
                    : null;
              return (
                <div
                  key={idx}
                  className="rounded-lg border border-slate-200/80 bg-slate-50/70 p-2.5 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-navy-900">
                      {chunk.clause ||
                        `${chunk.filename || 'Document'}${chunk.page ? ` - Page ${chunk.page}` : ''}`}
                    </span>
                    {score !== null && (
                      <span className="shrink-0 rounded bg-blue-100/70 px-1.5 py-0.5 text-[10px] font-semibold text-blue-800">
                        {Math.round(score * 100)}% match
                      </span>
                    )}
                  </div>
                  <p className="mt-1 leading-relaxed text-slate-600">
                    {chunk.excerpt || chunk.text}
                  </p>
                </div>
              );
            })}
          </div>
        )}

        {message.timestamp && (
          <p className="mt-2 text-[10px] text-slate-400">{message.timestamp}</p>
        )}
      </div>
    </div>
  );
}
