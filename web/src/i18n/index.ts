import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import en from "./en.json";
import es from "./es.json";
import ptBR from "./pt-BR.json";

const stored = localStorage.getItem("pokelytics-lang");
const initial = stored === "pt-BR" || stored === "es" || stored === "en" ? stored : "en";

void i18n.use(initReactI18next).init({
  resources: {
    en: { translation: en },
    "pt-BR": { translation: ptBR },
    es: { translation: es },
  },
  lng: initial,
  fallbackLng: "en",
  interpolation: { escapeValue: false },
});

export const languages = ["en", "pt-BR", "es"] as const;

export function setLanguage(language: string) {
  localStorage.setItem("pokelytics-lang", language);
  void i18n.changeLanguage(language);
  document.documentElement.lang = language;
}

document.documentElement.lang = initial;

export default i18n;
