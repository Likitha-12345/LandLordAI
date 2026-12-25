import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';

import en from './locales/en.json';
import te from './locales/te.json';
import hi from './locales/hi.json';
import ta from './locales/ta.json';
import kn from './locales/kn.json';
import ml from './locales/ml.json';

export const APP_LANGUAGES = [
  { code: 'en', name: 'English', nativeName: 'English' },
  { code: 'te', name: 'Telugu', nativeName: 'తెలుగు' },
  { code: 'hi', name: 'Hindi', nativeName: 'हिन्दी' },
  { code: 'ta', name: 'Tamil', nativeName: 'தமிழ்' },
  { code: 'kn', name: 'Kannada', nativeName: 'ಕನ್ನಡ' },
  { code: 'ml', name: 'Malayalam', nativeName: 'മലയാളം' },
];

const SUPPORTED_CODES = new Set(APP_LANGUAGES.map((l) => l.code));

export function normalizeAppLanguage(raw) {
  const base = String(raw || 'en').trim().toLowerCase().split(/[-_]/)[0];
  return SUPPORTED_CODES.has(base) ? base : 'en';
}

function getInitialLanguage() {
  try {
    const saved = localStorage.getItem('landlordai_lang');
    if (saved && SUPPORTED_CODES.has(saved)) return saved;
  } catch {
    // ignore storage errors
  }
  return 'en';
}

i18n.use(initReactI18next).init({
  resources: {
    en: { translation: en },
    te: { translation: te },
    hi: { translation: hi },
    ta: { translation: ta },
    kn: { translation: kn },
    ml: { translation: ml },
  },
  lng: getInitialLanguage(),
  fallbackLng: 'en',
  interpolation: {
    escapeValue: false,
  },
});

export function setAppLanguage(langCode) {
  const code = normalizeAppLanguage(langCode);
  try {
    localStorage.setItem('landlordai_lang', code);
  } catch {
    // ignore storage errors
  }
  if (i18n.language !== code) {
    i18n.changeLanguage(code);
  }
  return code;
}

export default i18n;
