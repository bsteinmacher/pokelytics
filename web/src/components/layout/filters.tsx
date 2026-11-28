"use client";

import { useTranslations } from "next-intl";
import { useFilters } from "@/lib/filters";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

const MODES = ["ranked", "prerelease", "casual", "all"] as const;

export function Filters() {
  const t = useTranslations("common");
  const { sets, setCode, mode, ready, setFilter } = useFilters();
  if (!ready) return null;

  return (
    <div className="mb-6 flex flex-wrap items-end gap-3">
      <FilterSelect
        label={t("set")}
        value={setCode}
        onChange={(value) => setFilter("set", value)}
        options={[
          { value: "all", label: t("allSets") },
          ...sets.map((item) => ({ value: item.code, label: item.name })),
        ]}
      />
      <FilterSelect
        label={t("mode")}
        value={mode}
        onChange={(value) => setFilter("mode", value)}
        options={MODES.map((item) => ({
          value: item,
          label: item === "all" ? t("allModes") : t(`modes.${item}`),
        }))}
      />
    </div>
  );
}

function FilterSelect({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: { value: string; label: string }[];
}) {
  const labels = new Map(options.map((item) => [item.value, item.label]));
  return (
    <label className="grid gap-1 text-xs text-muted-foreground">
      {label}
      <Select
        value={value}
        onValueChange={(next) => {
          if (next) onChange(next);
        }}
      >
        <SelectTrigger className="min-w-44">
          <SelectValue>{(current: string | null) => labels.get(current ?? "") ?? current}</SelectValue>
        </SelectTrigger>
        <SelectContent>
          {options.map((item) => (
            <SelectItem key={item.value} value={item.value}>
              {item.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </label>
  );
}
