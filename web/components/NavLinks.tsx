"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { NAV_ITEMS } from "@/lib/navigation";

interface NavLinksProps {
  listClass: string;
  linkClass: string;
}

/** Primary links with aria-current for the active section. */
export function NavLinks({ listClass, linkClass }: NavLinksProps) {
  const pathname = usePathname();
  return (
    <ul className={listClass}>
      {NAV_ITEMS.map((item) => {
        const exact = pathname === item.href;
        const within = pathname.startsWith(`${item.href}/`);
        return (
          <li key={item.href}>
            <Link
              className={linkClass}
              data-tone={item.tone}
              href={item.href}
              aria-current={exact ? "page" : within ? "location" : undefined}
            >
              {item.label}
            </Link>
          </li>
        );
      })}
    </ul>
  );
}
