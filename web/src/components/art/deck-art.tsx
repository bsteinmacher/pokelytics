"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { api, type CardPrint } from "@/lib/api";
import { cn } from "cn";

export function artSrc(key: string | null | undefined, revision = 0) {
  if (!key || key === "unknown") return null;
  return `/api/art/${encodeURIComponent(key)}?v=${revision}`;
}

export function useArtRevision(key: string | null | undefined) {
  const query = useQuery({
    queryKey: ["art-revision", key],
    queryFn: () => 0,
    enabled: false,
    initialData: 0,
  });
  return query.data ?? 0;
}

function useArtImage(artKey: string | null | undefined) {
  const revision = useArtRevision(artKey);
  const [failed, setFailed] = useState(false);
  useEffect(() => setFailed(false), [artKey, revision]);
  const src = artSrc(artKey, revision);
  return {
    src: src && !failed ? src : null,
    onError: () => setFailed(true),
  };
}

export function ArtImage({
  artKey,
  className,
}: {
  artKey: string | null | undefined;
  className?: string;
}) {
  const { src, onError } = useArtImage(artKey);
  if (!src) return null;
  return (
    <img
      src={src}
      alt=""
      className={cn("pointer-events-none object-cover object-top", className)}
      onError={onError}
    />
  );
}

export function ArtWash({
  artKey,
  align = "right",
  bottom = false,
}: {
  artKey: string | null | undefined;
  align?: "left" | "right";
  bottom?: boolean;
}) {
  const { src, onError } = useArtImage(artKey);
  if (!src) return null;
  const side =
    align === "right"
      ? "linear-gradient(to left, black 30%, transparent)"
      : "linear-gradient(to right, black 30%, transparent)";
  return (
    <img
      src={src}
      alt=""
      className={cn("pointer-events-none absolute inset-y-0 w-2/5 object-cover object-top", align === "right" ? "right-0" : "left-0")}
      style={{
        maskImage: bottom ? `${side}, linear-gradient(to bottom, black 55%, transparent)` : side,
        maskSize: "100% 100%",
        maskRepeat: "no-repeat",
        maskComposite: bottom ? "intersect" : "add",
        WebkitMaskComposite: bottom ? "source-in" : "source-over",
      }}
      onError={onError}
    />
  );
}

export function ArtThumb({ artKey }: { artKey: string | null | undefined }) {
  return (
    <span className="relative inline-block size-7 shrink-0 overflow-hidden rounded-md bg-muted align-middle">
      <ArtImage artKey={artKey} className="absolute inset-0 h-full w-full" />
    </span>
  );
}

export function ArtPicker({
  artKey,
  open,
  onOpenChange,
}: {
  artKey: string | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const t = useTranslations("stats");
  const client = useQueryClient();
  const prints = useQuery({
    queryKey: ["art-prints", artKey],
    queryFn: () => api.artPrints(artKey || ""),
    enabled: open && Boolean(artKey),
  });
  const save = useMutation({
    mutationFn: (item: CardPrint) => api.chooseArt(artKey || "", item),
    onSuccess: () => {
      client.setQueryData(["art-revision", artKey], Date.now());
      toast.success(t("artSaved"));
      onOpenChange(false);
    },
    onError: () => toast.error(t("artFailed")),
  });

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{t("chooseArt")}</DialogTitle>
          <DialogDescription>{t("artHint")}</DialogDescription>
        </DialogHeader>
        {prints.isLoading ? (
          <p className="text-sm text-muted-foreground">{t("artLoading")}</p>
        ) : (prints.data ?? []).length === 0 ? (
          <p className="text-sm text-muted-foreground">{t("noPrints")}</p>
        ) : (
          <div className="grid max-h-96 grid-cols-3 gap-2 overflow-y-auto">
            {prints.data?.map((item) => (
              <Button
                key={`${item.set_code}-${item.number}`}
                variant="outline"
                className="h-auto flex-col gap-1 px-2 py-2"
                disabled={save.isPending}
                onClick={() => save.mutate(item)}
              >
                <img src={artPreview(item)} alt="" className="h-24 w-full rounded-md object-cover object-top" />
                <span className="text-xs">{item.name}</span>
                <span className="text-[11px] text-muted-foreground">
                  {item.set_code} {item.number}
                  {item.rarity ? ` · ${item.rarity}` : ""}
                </span>
              </Button>
            ))}
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}

function artPreview(item: CardPrint) {
  const number = item.number.padStart(3, "0");
  return `https://limitlesstcg.nyc3.cdn.digitaloceanspaces.com/tpci/${item.set_code}/${item.set_code}_${number}_R_EN_SM.png`;
}
