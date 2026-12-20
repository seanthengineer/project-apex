// Tab identity for latest-selection-wins. The browser holds an anonymous, HttpOnly visitor
// cookie and an in-memory tab ID; the backend sees only a keyed digest of the two, so it can
// tell one tab's newer selection from another visitor's, but never learns the cookie. The digest
// key is the server's backend access key under a separate label: no new secret to deploy.

import { createHmac, randomBytes } from "node:crypto";

export const VISITOR_COOKIE = "apex_tsv";
const COOKIE_VALUE = /^[A-Za-z0-9_-]{43}$/;
const TAB = /^[A-Za-z0-9-]{16,64}$/;
const GENERATION = /^[1-9][0-9]{0,14}$/;

/** The request's visitor cookie, or null when it is absent or malformed. */
export function readVisitorCookie(request: Request): string | null {
  const header = request.headers.get("cookie");
  if (!header) return null;
  for (const part of header.split(";")) {
    const [name, ...rest] = part.trim().split("=");
    if (name === VISITOR_COOKIE) {
      const value = rest.join("=");
      return COOKIE_VALUE.test(value) ? value : null;
    }
  }
  return null;
}

/** A new session cookie: 32 random bytes, scoped to the Trackside API only. */
export function newVisitorCookie(secure: boolean): string {
  const value = randomBytes(32).toString("base64url");
  return `${VISITOR_COOKIE}=${value}; Path=/api/trackside; HttpOnly; SameSite=Lax${secure ? "; Secure" : ""}`;
}

export function validTab(value: unknown): value is string {
  return typeof value === "string" && TAB.test(value);
}

/** A positive safe integer of at most 15 digits, as the backend accepts it. */
export function validGeneration(value: unknown): value is string {
  return typeof value === "string" && GENERATION.test(value);
}

export function visitorDigest(key: string, cookie: string, tab: string): string {
  return createHmac("sha256", key).update(`apex-trackside-visitor\0${cookie}\0${tab}`).digest("hex");
}
