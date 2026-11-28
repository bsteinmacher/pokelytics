export const locales = ["en", "pt-BR", "es"] as const;

export type Locale = (typeof locales)[number];

export const defaultLocale: Locale = "en";

export const localeCookie = "locale";

export const localeLabels: Record<Locale, string> = {
  en: "English",
  "pt-BR": "Português",
  es: "Español",
};

export function hasLocale(value: string): value is Locale {
  return (locales as readonly string[]).includes(value);
}
