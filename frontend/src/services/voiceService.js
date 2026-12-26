import api, { USE_MOCK_API } from './api';

/**
 * Send recorded audio to FastAPI -> Groq Whisper STT.
 * Returns { text, language, detected_language, model, provider }.
 */
export async function transcribeAudio(audioBlob, filename = 'recording.webm', language = 'auto') {
  if (USE_MOCK_API) {
    throw {
      isNormalized: true,
      status: 503,
      message: 'Voice transcription requires the live FastAPI backend (VITE_USE_MOCK_API=false).',
    };
  }

  const formData = new FormData();
  formData.append('audio', audioBlob, filename);
  formData.append('language', language || 'auto');

  const response = await api.post('/speech/transcribe', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 60000,
  });
  return response.data;
}

/**
 * Request spoken audio from FastAPI -> Groq Orpheus TTS.
 * Returns either:
 *   { mode: 'audio', url, mimeType, provider, model }
 * or:
 *   { mode: 'browser', reason, text, language }
 */
export async function requestSpeech(text, language = 'en', voice = '') {
  if (USE_MOCK_API) {
    return {
      mode: 'browser',
      reason: 'Preview mode uses browser SpeechSynthesis.',
      text,
      language,
    };
  }

  const payload = { text, language: language || 'en' };
  if (voice) payload.voice = voice;

  const response = await api.post('/voice/speak', payload, {
    responseType: 'blob',
    timeout: 45000,
  });

  const contentType = String(response.headers?.['content-type'] || '').toLowerCase();
  if (contentType.includes('application/json')) {
    const rawText = await response.data.text();
    const parsed = JSON.parse(rawText);
    return {
      mode: 'browser',
      reason: parsed.reason || 'Using browser SpeechSynthesis for playback.',
      text: parsed.text || text,
      language: parsed.language || language,
    };
  }

  const audioUrl = URL.createObjectURL(response.data);
  return {
    mode: 'audio',
    url: audioUrl,
    mimeType: contentType || 'audio/wav',
    provider: response.headers?.['x-tts-provider'] || 'groq',
    model: response.headers?.['x-tts-model'] || '',
  };
}

/**
 * End-to-end voice-to-voice request:
 * Audio -> Groq Whisper STT -> Universal RAG (GPT-OSS 120B) -> TTS.
 */
export async function sendVoiceConversation({
  audioBlob,
  filename = 'recording.webm',
  documentIds = [],
  language = 'en',
  conversationId = null,
  enableTts = true,
}) {
  if (USE_MOCK_API) {
    throw {
      isNormalized: true,
      status: 503,
      message: 'Voice conversation requires the live FastAPI backend (VITE_USE_MOCK_API=false).',
    };
  }

  const formData = new FormData();
  formData.append('audio', audioBlob, filename);
  formData.append('document_ids', JSON.stringify(documentIds));
  formData.append('language', language || 'en');
  if (conversationId) formData.append('conversation_id', conversationId);
  formData.append('enable_tts', String(Boolean(enableTts)));

  const response = await api.post('/voice/conversation', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 90000,
  });
  return response.data;
}

/**
 * Inspect available browser SpeechSynthesis voices and pick the closest language match.
 */
export function findBestBrowserVoice(language = 'en') {
  if (typeof window === 'undefined' || !window.speechSynthesis) {
    return { supported: false, voice: null, warning: 'Browser speech synthesis is not supported in this browser.' };
  }
  const voices = window.speechSynthesis.getVoices() || [];
  const target = String(language || 'en').toLowerCase();
  const base = target.split('-')[0];

  const exact = voices.find((v) => v.lang?.toLowerCase() === target);
  if (exact) return { supported: true, voice: exact, warning: '' };

  const prefix = voices.find((v) => v.lang?.toLowerCase().startsWith(`${base}-`) || v.lang?.toLowerCase() === base);
  if (prefix) return { supported: true, voice: prefix, warning: '' };

  if (voices.length > 0) {
    return {
      supported: true,
      voice: voices[0],
      warning: `No dedicated '${language}' voice is installed in your browser; using default voice (${voices[0].name}).`,
    };
  }

  return {
    supported: true,
    voice: null,
    warning: `No voices are currently available in your browser for '${language}'.`,
  };
}

/**
 * Convert base64 audio payload returned by /api/voice/conversation into an object URL.
 */
export function base64ToAudioUrl(base64Data, mimeType = 'audio/wav') {
  const binary = atob(base64Data);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) {
    bytes[i] = binary.charCodeAt(i);
  }
  const blob = new Blob([bytes], { type: mimeType });
  return URL.createObjectURL(blob);
}
