"use client";

import { useQuery } from "@tanstack/react-query";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { createContext, useContext, useEffect, useState } from "react";
import { api } from "@/lib/api";

const QueryContext = createContext<{ query: string; setQuery: (value: string) => void }>({
  query: "",
  setQuery: () => {},
});

export function FilterQueryProvider({ children }: { children: React.ReactNode }) {
  const [query, setQuery] = useState("");
  return <QueryContext.Provider value={{ query, setQuery }}>{children}</QueryContext.Provider>;
}

export function FilterSync() {
  const params = useSearchParams();
  const { setQuery } = useContext(QueryContext);
  useEffect(() => {
    setQuery(params.toString());
  }, [params, setQuery]);
  return null;
}

export function useQueryString() {
  return useContext(QueryContext).query;
}

export function useFilters() {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const setsQuery = useQuery({ queryKey: ["sets"], queryFn: () => api.sets() });
  const sets = setsQuery.data ?? [];
  const setCode = params.get("set") ?? "";
  const mode = params.get("mode") ?? "";

  useEffect(() => {
    if (!sets.length || (setCode && mode)) return;
    const next = new URLSearchParams(params.toString());
    if (!setCode) next.set("set", sets[0].code);
    if (!mode) next.set("mode", "ranked");
    router.replace(`${pathname}?${next.toString()}`);
  }, [sets, setCode, mode, params, pathname, router]);

  function setFilter(key: "set" | "mode", value: string) {
    const next = new URLSearchParams(params.toString());
    next.set(key, value);
    router.replace(`${pathname}?${next.toString()}`);
  }

  return {
    sets,
    setCode,
    mode,
    ready: Boolean(setCode && mode),
    query: params.toString(),
    setFilter,
  };
}

export function hrefWithQuery(path: string, query: string) {
  return query ? `${path}?${query}` : path;
}
