"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";

export function useArchetypeNames(setCode: string, enabled: boolean) {
  const code = !setCode || setCode === "all" ? "" : setCode;
  const query = useQuery({
    queryKey: ["archetypes", code],
    queryFn: () => api.archetypes(code),
    enabled,
  });
  return new Map((query.data ?? []).map((item) => [item.slug, item.name]));
}
