"use client";

import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

/**
 * Renders its children everywhere except the homepage. The homepage has no
 * navigation bar (Stage 2e: the settled APEX mark is the brand anchor) and its
 * footer is the attribution line alone (Stage 2f); the other routes keep the
 * site header and the full footer.
 */
export function NotOnHome({ children }: { children: ReactNode }) {
  return usePathname() === "/" ? null : children;
}
