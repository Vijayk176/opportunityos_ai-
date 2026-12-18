"use client";

import { useEffect } from "react";

/**
 * Keeps the page at 100 % zoom, as requested for the app UI:
 * - Ctrl/Cmd + "+", "-", "=", "0" and Ctrl/Cmd + mouse wheel or trackpad pinch on desktop;
 * - multi-finger pinch and Safari's gesture events on touch screens (iOS ignores user-scalable=no).
 * The viewport meta tag in app/layout.tsx covers mobile browsers that respect it.
 * Note: zoom chosen from the browser's own menu cannot be blocked by any web page.
 */
export function ZoomLock() {
  useEffect(() => {
    const onWheel = (e: WheelEvent) => {
      if (e.ctrlKey || e.metaKey) e.preventDefault();
    };
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && ["+", "-", "=", "_", "0"].includes(e.key)) e.preventDefault();
    };
    const onTouchMove = (e: TouchEvent) => {
      if (e.touches.length > 1) e.preventDefault();
    };
    const onGesture = (e: Event) => e.preventDefault();

    window.addEventListener("wheel", onWheel, { passive: false });
    window.addEventListener("keydown", onKey);
    document.addEventListener("touchmove", onTouchMove, { passive: false });
    document.addEventListener("gesturestart", onGesture);
    document.addEventListener("gesturechange", onGesture);
    return () => {
      window.removeEventListener("wheel", onWheel);
      window.removeEventListener("keydown", onKey);
      document.removeEventListener("touchmove", onTouchMove);
      document.removeEventListener("gesturestart", onGesture);
      document.removeEventListener("gesturechange", onGesture);
    };
  }, []);
  return null;
}
