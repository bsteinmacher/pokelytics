"use client";

import { usePathname } from "next/navigation";
import { useTranslations } from "next-intl";
import { ImportDeckButton } from "@/components/decks/my-decks";
import { Field, SelectChoice } from "@/components/ui/form-field";
import { useFilters } from "@/lib/filters";
import { FILTER_MODES } from "@/lib/format";

export function Filters() {
  const t = useTranslations("common");
  const pathname = usePathname();
  const { sets, setCode, mode, ready, setFilter } = useFilters();
  if (!ready) return null;

  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div className="flex flex-wrap items-end gap-3">
        <Field label={t("set")}>
          <SelectChoice
            value={setCode}
            onChange={(value) => setFilter("set", value)}
            triggerClassName="min-w-44"
            fallbackValue={null}
            options={[
              { value: "all", label: t("allSets") },
              ...sets.map((item) => ({ value: item.code, label: item.name })),
            ]}
          />
        </Field>
        <Field label={t("mode")}>
          <SelectChoice
            value={mode}
            onChange={(value) => setFilter("mode", value)}
            triggerClassName="min-w-44"
            fallbackValue={null}
            options={FILTER_MODES.map((item) => ({
              value: item,
              label: item === "all" ? t("allModes") : t(`modes.${item}`),
            }))}
          />
        </Field>
      </div>
      {pathname === "/decks" ? <ImportDeckButton /> : null}
    </div>
  );
}
