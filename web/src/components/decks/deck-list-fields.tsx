"use client";

import { toast } from "sonner";
import { Field } from "@/components/ui/form-field";

type DeckTranslator = {
  (key: "list" | "variantName" | "saved" | "notAList" | "saveFailed"): string;
  (key: "totalWarning", values: { count: number; stated: number }): string;
};

/** Checkbox + input pair for naming a custom deck variant. */
export function DeckVariantInput({
  variant,
  onVariantChange,
  name,
  onNameChange,
  label,
}: {
  variant: boolean;
  onVariantChange: (checked: boolean) => void;
  name: string;
  onNameChange: (value: string) => void;
  label: string;
}) {
  return (
    <div className="flex items-center gap-2">
      <input
        type="checkbox"
        className="size-4 shrink-0"
        checked={variant}
        aria-label={label}
        onChange={(event) => onVariantChange(event.target.checked)}
      />
      <input
        value={name}
        onChange={(event) => onNameChange(event.target.value)}
        disabled={!variant}
        placeholder={label}
        aria-label={label}
        className="h-8 min-w-0 flex-1 rounded-lg border border-input bg-transparent px-2.5 text-sm text-foreground disabled:opacity-50"
      />
    </div>
  );
}

/** Monospace textarea for pasting or editing a deck list. */
export function DeckListTextarea({
  label,
  value,
  onChange,
  autoFocus = false,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  autoFocus?: boolean;
}) {
  return (
    <Field label={label}>
      <textarea
        value={value}
        onChange={(event) => onChange(event.target.value)}
        rows={12}
        autoFocus={autoFocus}
        className="rounded-lg border border-input bg-transparent px-2.5 py-2 font-mono text-xs"
      />
    </Field>
  );
}

/** Show save confirmation and optional card-count mismatch warning. */
export function notifyDeckSaved(
  saved: { warning?: string | boolean | null; total: number; stated?: number | null },
  t: DeckTranslator,
) {
  toast.success(t("saved"));
  if (saved.warning) {
    toast.message(t("totalWarning", { count: saved.total, stated: saved.stated ?? 60 }));
  }
}

/** Show localized validation or generic error when saving a deck list fails. */
export function notifyDeckError(error: Error, t: DeckTranslator) {
  toast.error(error.message.startsWith("400") ? t("notAList") : t("saveFailed"));
}
