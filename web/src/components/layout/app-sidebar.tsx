"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import {
  History,
  Languages,
  Layers,
  Moon,
  Package,
  RefreshCw,
  Sun,
  Swords,
  Users,
} from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useTheme } from "next-themes";
import { useState } from "react";
import { toast } from "sonner";
import { setLocale } from "@/i18n/actions";
import { localeLabels, locales } from "@/i18n/locales";
import { api } from "@/lib/api";
import { hrefWithQuery, useQueryString } from "@/lib/filters";
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarRail,
  SidebarSeparator,
} from "@/components/ui/sidebar";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

export function AppSidebar() {
  const nav = useTranslations("nav");
  const common = useTranslations("common");
  const pathname = usePathname();
  const query = useQueryString();
  const active = (href: string) => pathname === href || (href === "/" && pathname.startsWith("/matches"));

  const items = [
    { group: "matches" as const, href: "/", icon: History, label: nav("history") },
    { group: "stats" as const, href: "/decks", icon: Layers, label: nav("decks") },
    { group: "stats" as const, href: "/matchups", icon: Swords, label: nav("matchups") },
    { group: "stats" as const, href: "/opponents", icon: Users, label: nav("opponents") },
    { group: "settings" as const, href: "/prerelease", icon: Package, label: nav("prerelease") },
  ];

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader>
        <div className="flex h-12 items-center gap-2 overflow-hidden px-2 group-data-[collapsible=icon]:justify-center">
          <Layers className="size-4 shrink-0" aria-hidden="true" />
          <span className="font-heading font-medium group-data-[collapsible=icon]:hidden">
            Pokelytics
          </span>
        </div>
      </SidebarHeader>
      <SidebarContent>
        {(["matches", "stats", "settings"] as const).map((group, index) => (
          <div key={group}>
            {index > 0 ? <SidebarSeparator /> : null}
            <SidebarGroup>
              <SidebarGroupLabel>{nav(group)}</SidebarGroupLabel>
              <SidebarGroupContent>
                <SidebarMenu>
                  {items
                    .filter((item) => item.group === group)
                    .map((item) => (
                      <SidebarMenuItem key={item.href}>
                        <SidebarMenuButton
                          isActive={active(item.href)}
                          render={<Link href={hrefWithQuery(item.href, query)} />}
                        >
                          <item.icon />
                          <span>{item.label}</span>
                        </SidebarMenuButton>
                      </SidebarMenuItem>
                    ))}
                </SidebarMenu>
              </SidebarGroupContent>
            </SidebarGroup>
          </div>
        ))}
      </SidebarContent>
      <SidebarFooter>
        <LanguageMenu />
        <ThemeMenu />
        <ImportButton label={common("import")} busyLabel={common("importing")} />
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  );
}

function LanguageMenu() {
  const t = useTranslations("common");
  const locale = useLocale();
  const router = useRouter();
  const [pending, setPending] = useState(false);

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        className="flex h-8 w-full items-center gap-2 rounded-lg px-2 text-sm hover:bg-muted hover:text-foreground"
        disabled={pending}
      >
        <Languages className="size-4 shrink-0" />
        <span className="group-data-[collapsible=icon]:hidden">{t("language")}</span>
      </DropdownMenuTrigger>
      <DropdownMenuContent>
        {locales.map((code) => (
          <DropdownMenuItem
            key={code}
            onClick={() => {
              setPending(true);
              void setLocale(code).then(() => {
                router.refresh();
                setPending(false);
              });
            }}
          >
            {localeLabels[code]}
            {code === locale ? " ·" : ""}
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

function ThemeMenu() {
  const t = useTranslations("common");
  const { setTheme } = useTheme();

  return (
    <DropdownMenu>
      <DropdownMenuTrigger className="flex h-8 w-full items-center gap-2 rounded-lg px-2 text-sm hover:bg-muted hover:text-foreground">
        <Sun className="size-4 shrink-0 dark:hidden" />
        <Moon className="hidden size-4 shrink-0 dark:block" />
        <span className="group-data-[collapsible=icon]:hidden">{t("theme")}</span>
      </DropdownMenuTrigger>
      <DropdownMenuContent>
        {(["light", "dark", "system"] as const).map((choice) => (
          <DropdownMenuItem key={choice} onClick={() => setTheme(choice)}>
            {t(`themes.${choice}`)}
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

function ImportButton({ label, busyLabel }: { label: string; busyLabel: string }) {
  const t = useTranslations("common");
  const queryClient = useQueryClient();
  const [pending, setPending] = useState(false);

  return (
    <SidebarMenu>
      <SidebarMenuItem>
        <SidebarMenuButton
          disabled={pending}
          onClick={() => {
            setPending(true);
            void api
              .importLogs()
              .then((result) => {
                toast.success(t("imported", { count: result.imported }));
                return queryClient.invalidateQueries();
              })
              .catch(() => toast.error(t("importFailed")))
              .finally(() => setPending(false));
          }}
        >
          <RefreshCw className={pending ? "animate-spin" : undefined} />
          <span>{pending ? busyLabel : label}</span>
        </SidebarMenuButton>
      </SidebarMenuItem>
    </SidebarMenu>
  );
}
