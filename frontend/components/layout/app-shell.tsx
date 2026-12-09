"use client";

import { Menu, X } from "lucide-react";
import { type ReactNode, Suspense, useState } from "react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

import { SidebarNav, SidebarNavFallback } from "./sidebar-nav";

function Brand() {
  return (
    <div className="flex items-center gap-2 px-3">
      <div className="bg-primary text-primary-foreground grid size-7 place-items-center rounded-md text-xs font-bold">
        SH
      </div>
      <span className="text-sm font-semibold tracking-tight">Survey Hub</span>
    </div>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);

  return (
    <div className="flex min-h-dvh">
      {/* Mobile overlay */}
      {open && (
        <button
          type="button"
          aria-label="Close menu"
          className="fixed inset-0 z-30 bg-black/60 md:hidden"
          onClick={() => setOpen(false)}
        />
      )}

      <aside
        id="sidebar"
        className={cn(
          "border-border bg-sidebar fixed inset-y-0 left-0 z-40 flex w-60 flex-col gap-6 border-r py-4 transition-transform md:sticky md:top-0 md:h-dvh md:translate-x-0",
          open ? "translate-x-0" : "-translate-x-full",
        )}
      >
        <div className="flex items-center justify-between pr-2">
          <Brand />
          <Button
            variant="ghost"
            size="icon"
            className="md:hidden"
            aria-label="Close menu"
            onClick={() => setOpen(false)}
          >
            <X className="size-4" />
          </Button>
        </div>
        <div className="px-2">
          <Suspense fallback={<SidebarNavFallback />}>
            <SidebarNav onNavigate={() => setOpen(false)} />
          </Suspense>
        </div>
        <p className="text-muted-foreground mt-auto px-5 text-xs">Local-first · v0.1.0</p>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="border-border bg-background/80 sticky top-0 z-20 flex h-14 items-center gap-3 border-b px-4 backdrop-blur md:hidden">
          <Button
            variant="ghost"
            size="icon"
            aria-label="Open menu"
            aria-controls="sidebar"
            aria-expanded={open}
            onClick={() => setOpen(true)}
          >
            <Menu className="size-4" />
          </Button>
          <Brand />
        </header>
        <main className="flex-1 px-4 py-6 md:px-8 md:py-8">{children}</main>
      </div>
    </div>
  );
}
