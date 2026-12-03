import { getRequestConfig } from "next-intl/server";
import { cookies } from "next/headers";
import { defaultLocale, hasLocale, localeCookie, type Locale } from "@/i18n/locales";

async function loadMessages(locale: Locale) {
  switch (locale) {
    case "pt-BR":
      return {
        common: (await import("../../messages/pt-BR/common.json")).default,
        nav: (await import("../../messages/pt-BR/nav.json")).default,
        history: (await import("../../messages/pt-BR/history.json")).default,
        stats: (await import("../../messages/pt-BR/stats.json")).default,
        match: (await import("../../messages/pt-BR/match.json")).default,
        prerelease: (await import("../../messages/pt-BR/prerelease.json")).default,
        home: (await import("../../messages/pt-BR/home.json")).default,
        mydecks: (await import("../../messages/pt-BR/mydecks.json")).default,
      };
    case "es":
      return {
        common: (await import("../../messages/es/common.json")).default,
        nav: (await import("../../messages/es/nav.json")).default,
        history: (await import("../../messages/es/history.json")).default,
        stats: (await import("../../messages/es/stats.json")).default,
        match: (await import("../../messages/es/match.json")).default,
        prerelease: (await import("../../messages/es/prerelease.json")).default,
        home: (await import("../../messages/es/home.json")).default,
        mydecks: (await import("../../messages/es/mydecks.json")).default,
      };
    default:
      return {
        common: (await import("../../messages/en/common.json")).default,
        nav: (await import("../../messages/en/nav.json")).default,
        history: (await import("../../messages/en/history.json")).default,
        stats: (await import("../../messages/en/stats.json")).default,
        match: (await import("../../messages/en/match.json")).default,
        prerelease: (await import("../../messages/en/prerelease.json")).default,
        home: (await import("../../messages/en/home.json")).default,
        mydecks: (await import("../../messages/en/mydecks.json")).default,
      };
  }
}

export default getRequestConfig(async () => {
  const store = await cookies();
  const requested = store.get(localeCookie)?.value;
  const locale = requested && hasLocale(requested) ? requested : defaultLocale;
  return {
    locale,
    messages: await loadMessages(locale),
    timeZone: "America/Sao_Paulo",
  };
});
