import AsyncStorage from '@react-native-async-storage/async-storage';
import { changeLanguage, use as registerPlugin } from 'i18next';
import { initReactI18next } from 'react-i18next';
import en from './en.json';
import fr from './fr.json';

const LANGUAGE_KEY = 'area.language';
type Language = 'fr' | 'en';

void registerPlugin(initReactI18next).init({
  resources: {
    fr: { translation: fr },
    en: { translation: en },
  },
  lng: 'fr',
  fallbackLng: 'fr',
  supportedLngs: ['fr', 'en'],
  initAsync: false,
  interpolation: { escapeValue: false },
});

// Init stays synchronous so the first render has text: the saved choice replaces it right after
AsyncStorage.getItem(LANGUAGE_KEY)
  .then((saved) => {
    if (saved === 'fr' || saved === 'en') void changeLanguage(saved);
  })
  .catch((error) => console.warn('Could not load language', error));

export function setLanguage(language: Language) {
  void changeLanguage(language);
  AsyncStorage.setItem(LANGUAGE_KEY, language)
    .catch((error) => console.warn('Could not save language', error));
}
