"use client";

import type { ReactNode } from "react";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

export type SelectOption = { value: string; label: string };

/** Labeled form field wrapper with consistent vertical spacing. */
export function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="grid gap-1 text-xs text-muted-foreground">
      {label}
      {children}
    </label>
  );
}

/** Controlled select dropdown backed by value/label option pairs. */
export function SelectChoice({
  value,
  onChange,
  options,
  triggerClassName = "w-full",
  fallbackValue,
}: {
  value: string;
  onChange: (value: string) => void;
  options: SelectOption[];
  triggerClassName?: string;
  fallbackValue?: string | null;
}) {
  const labels = new Map(options.map((item) => [item.value, item.label]));
  const current =
    options.some((item) => item.value === value) || fallbackValue === null
      ? value
      : (fallbackValue ?? options[0]?.value ?? "");
  return (
    <Select
      value={current}
      onValueChange={(next) => {
        if (next) onChange(next);
      }}
    >
      <SelectTrigger className={triggerClassName}>
        <SelectValue>{(selected: string | null) => labels.get(selected ?? "") ?? selected}</SelectValue>
      </SelectTrigger>
      <SelectContent>
        {options.map((item) => (
          <SelectItem key={item.value} value={item.value}>
            {item.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}
