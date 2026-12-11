"use client";

import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";

/**
 * The body of a slot that may scroll inside a bounded row. It becomes a keyboard-reachable,
 * labelled region only while its content actually overflows, so it never adds a tab stop that
 * does nothing.
 */
export function ScrollBody({ className, label, children }: { className: string; label: string; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const [overflowing, setOverflowing] = useState(false);

  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    const measure = () => setOverflowing(node.scrollHeight > node.clientHeight + 1);
    measure();
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(measure);
    observer.observe(node);
    for (const child of Array.from(node.children)) observer.observe(child);
    // Content swaps (loading to ready) change the children; watch for them too.
    const mutations = new MutationObserver(() => {
      observer.disconnect();
      observer.observe(node);
      for (const child of Array.from(node.children)) observer.observe(child);
      measure();
    });
    mutations.observe(node, { childList: true });
    return () => {
      observer.disconnect();
      mutations.disconnect();
    };
  }, []);

  return (
    <div
      ref={ref}
      className={className}
      {...(overflowing ? { role: "region", "aria-label": label, tabIndex: 0 } : {})}
    >
      {children}
    </div>
  );
}
