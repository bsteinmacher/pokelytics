"use client";

import { Suspense, type ReactNode } from "react";
import { usePathname } from "next/navigation";
import { useTranslations } from "next-intl";
import { AppSidebar } from "@/components/layout/app-sidebar";
import { Filters } from "@/components/layout/filters";
import { FilterQueryProvider, FilterSync } from "@/lib/filters";
import { SidebarInset, SidebarTrigger } from "@/components/ui/sidebar";
import { Separator } from "@/components/ui/separator";

export function AppShell({ children }: { children: ReactNode }) {
  const t = useTranslations("common");
  const pathname = usePathname();

  return (
    <FilterQueryProvider>
      <a
        href="#conteudo"
        className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:m-3 focus:rounded-lg focus:bg-background focus:px-3 focus:py-2 focus:ring-3 focus:ring-ring/50"
      >
        {t("skipToContent")}
      </a>
      <AppSidebar />
      <SidebarInset className="h-svh max-h-svh overflow-hidden">
        <header className="flex h-12 shrink-0 items-center gap-2 border-b px-3">
          <SidebarTrigger />
          <Separator orientation="vertical" className="h-4" />
          <span className="text-sm text-muted-foreground">Pokelytics</span>
        </header>
        <main id="conteudo" className="flex min-w-0 flex-1 flex-col overflow-y-auto p-6">
          <Suspense fallback={null}>
            <FilterSync />
            {pathname === "/" ? null : <Filters />}
          </Suspense>
          {children}
        </main>
      </SidebarInset>
    </FilterQueryProvider>
  );
}
