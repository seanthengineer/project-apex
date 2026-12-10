import { NextResponse, type NextRequest } from "next/server";

/**
 * Canonicalise research chapter URLs to lower case before rendering.
 *
 * Chapter slugs are lower case ("m08a"). Rendering a different-case URL
 * such as /research/M04 writes a fallback cache entry; on a case-insensitive
 * file system (Windows, default macOS) that entry overwrites the
 * prerendered m04 page, which then serves the not-found page after a
 * restart. Redirecting first means the variant is never rendered, and
 * readers who type "M04" still land on the chapter.
 */
export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const lower = pathname.toLowerCase();
  if (pathname === lower) return NextResponse.next();

  const url = request.nextUrl.clone();
  url.pathname = lower;
  return NextResponse.redirect(url, 308);
}

export const config = {
  matcher: "/research/:path*",
};
