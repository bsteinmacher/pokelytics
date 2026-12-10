import { cn } from "cn";

const DOT_CLASSES = {
  win: "bg-win",
  loss: "bg-loss",
  empty: "ring-1 ring-foreground/20",
} as const;

const STRIPE_CLASSES = {
  win: "bg-win",
  loss: "bg-loss",
  neutral: "bg-foreground/20",
} as const;

/** Compact circular win/loss/empty indicator dot. */
export function ResultDot({
  result,
  className,
}: {
  result: keyof typeof DOT_CLASSES;
  className?: string;
}) {
  return <span className={cn("size-3 rounded-full", DOT_CLASSES[result], className)} />;
}

/** Vertical left-edge status stripe for match and run cards. */
export function ResultStripe({
  tone,
  className,
}: {
  tone: keyof typeof STRIPE_CLASSES;
  className?: string;
}) {
  return <div className={cn("relative w-1.5 shrink-0", STRIPE_CLASSES[tone], className)} />;
}
