// Latest selection wins. Each page load is one tab with an in-memory ID, and every selection
// the workstation starts gets the next generation of that tab. Requests made for a selection
// state both, so the backend can stop work a tab has moved on from (after a short grace, and
// never work another visitor still wants). Generations are counted for the page, not the
// store, so a remounted workstation never reuses a released one.

const API_ROOT = "/api/trackside/v1/";

let tab: string | null = null;
let counter = 0;
const generations = new WeakMap<AbortSignal, number>();

function newTab(): string {
  const source = globalThis.crypto;
  if (typeof source?.randomUUID === "function") return source.randomUUID();
  const bytes = new Uint8Array(16);
  source.getRandomValues(bytes);
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

function tabId(): string {
  tab ??= newTab();
  return tab;
}

/** The generation for a new selection: strictly above every earlier one on this page. */
export function nextGeneration(): number {
  counter += 1;
  return counter;
}

export function latestGeneration(): number {
  return counter;
}

/** Ties a selection's abort signal to its generation; its requests then state it. */
export function bindGeneration(signal: AbortSignal, generation: number): void {
  generations.set(signal, generation);
}

export function generationOf(signal: AbortSignal | undefined): number | undefined {
  return signal ? generations.get(signal) : undefined;
}

/** Headers for a request made with `signal`; none for a request outside any selection. */
export function intentHeaders(signal: AbortSignal | undefined): Record<string, string> {
  const generation = generationOf(signal);
  if (generation === undefined) return {};
  return { "X-Apex-Tab": tabId(), "X-Apex-Generation": String(generation) };
}

/** Best effort: the tab's work up to `generation` is no longer wanted. */
export function releaseTab(generation: number): void {
  if (generation <= 0 || process.env.NEXT_PUBLIC_TRACKSIDE_FIXTURE === "1") return;
  try {
    // keepalive lets the request outlive the page; JSON keeps the proxy's body rule unchanged.
    void fetch(`${API_ROOT}visitor/release`, {
      method: "POST",
      keepalive: true,
      cache: "no-store",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tab: tabId(), generation }),
    }).catch(() => undefined);
  } catch {
    // Nothing to do: an unreleased lease lapses on its own.
  }
}

/**
 * Release the tab's work when the page is discarded. A page entering the back-forward cache
 * keeps it: its polling resumes if it is restored, and an unrenewed lease lapses if it is not.
 */
export function watchPageExit(): () => void {
  const onPageHide = (event: Event) => {
    if (!(event as PageTransitionEvent).persisted) releaseTab(latestGeneration());
  };
  window.addEventListener("pagehide", onPageHide);
  return () => window.removeEventListener("pagehide", onPageHide);
}
