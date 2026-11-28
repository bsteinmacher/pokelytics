"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api";
import { useFilters } from "@/lib/filters";

export function PrereleasePage() {
  const t = useTranslations("prerelease");
  const { setCode, ready, sets } = useFilters();
  const client = useQueryClient();
  const named = sets.find((item) => item.code === setCode)?.name;
  const query = useQuery({
    queryKey: ["prerelease", setCode],
    queryFn: () => api.prereleaseDecks(setCode),
    enabled: ready && setCode !== "all",
  });
  const [names, setNames] = useState(["", "", "", ""]);

  useEffect(() => {
    if (!query.data) return;
    setNames(query.data.map((item) => item.name));
  }, [query.data]);

  const save = useMutation({
    mutationFn: () => api.savePrereleaseDecks(setCode, names),
    onSuccess: (saved) => {
      client.setQueryData(["prerelease", setCode], saved);
      toast.success(t("saved"));
    },
    onError: () => toast.error(t("saveFailed")),
  });

  return (
    <section className="flex max-w-md flex-col gap-4">
      <header>
        <h1 className="font-heading text-xl font-medium">{t("title")}</h1>
        <p className="text-sm text-muted-foreground">{t("hint")}</p>
      </header>
      {!ready || setCode === "all" ? (
        <p className="text-sm text-muted-foreground">{t("pickSet")}</p>
      ) : (
        <form
          className="flex flex-col gap-3"
          onSubmit={(event) => {
            event.preventDefault();
            save.mutate();
          }}
        >
          <p className="text-sm font-medium">{named ?? setCode}</p>
          {names.map((name, index) => (
            <label key={index} className="grid gap-1 text-xs text-muted-foreground">
              {t("slot", { slot: index + 1 })}
              <Input
                value={name}
                onChange={(event) => {
                  const next = [...names];
                  next[index] = event.target.value;
                  setNames(next);
                }}
              />
            </label>
          ))}
          <Button type="submit" disabled={save.isPending} className="w-fit">
            {t("save")}
          </Button>
        </form>
      )}
    </section>
  );
}
