"use client";

import { useEffect, useId, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { usePathname } from "next/navigation";
import { Menu, X } from "lucide-react";

import { Button } from "@/components/ui/button";

/**
 * Menu button for small screens (hidden from lg up). The links themselves are rendered on the server and
 * passed in as children, so the same session-aware links appear here as in the desktop header.
 * The panel closes on navigation, on Escape and when a link inside it is clicked.
 */
export function MobileMenu({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const pathname = usePathname();
  const panelId = useId();

  // Close after navigation: compare with the path the menu was opened on (no setState inside an effect).
  const [openedOn, setOpenedOn] = useState(pathname);
  if (openedOn !== pathname) {
    setOpenedOn(pathname);
    if (open) setOpen(false);
  }

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <div className="lg:hidden">
      <Button
        variant="ghost"
        size="sm"
        aria-expanded={open}
        aria-controls={panelId}
        aria-label={open ? "Close menu" : "Open menu"}
        onClick={() => setOpen((v) => !v)}
      >
        {open ? <X aria-hidden /> : <Menu aria-hidden />}
      </Button>
      {open &&
        createPortal(
        <div
          id={panelId}
          className="fixed inset-x-0 top-16 bottom-0 z-50 overflow-y-auto border-t bg-background"
          onClick={(e) => {
            if ((e.target as HTMLElement).closest("a")) setOpen(false);
          }}
        >
          <div className="mx-auto flex max-w-6xl flex-col gap-1 px-4 py-4 sm:px-6 [&_a]:w-full [&_a]:justify-start [&_button]:w-full [&_button]:justify-start">
            {children}
          </div>
        </div>,
        // Rendered in <body>: the header's backdrop blur would otherwise trap a fixed panel inside it.
        document.body,
      )}
    </div>
  );
}
