/**
 * Damped wheel scrolling for the landing page (M10 visual refinement, owner's
 * corrections of 10 December 2026: "extremely smooth, controlled and premium",
 * "controlled inertia", "preserve user control").
 *
 * The browser's own wheel scrolling moves the page in separate steps, one per
 * wheel notch (measured: 100 px in a single frame, then nothing until the next
 * notch), which over the pinned car scene read as stop-start. Here a wheel
 * event moves a target instead, and the page closes on that target every
 * frame with exponential damping: consecutive notches merge into one
 * continuous glide that settles without a hard stop. It is time based (the
 * same feel at 60 and 120 Hz) and scrolls the document itself, so position:
 * sticky, the fixed header, anchors and scroll restoration are unchanged.
 *
 * Only the wheel is smoothed. Touch keeps the platform's own momentum; the
 * keyboard, the scrollbar, find-in-page and focus keep native scrolling, and
 * any of them interrupts a glide at once. Zoom gestures (ctrl + wheel),
 * horizontal wheels and anything inside its own scroll area (the site menu)
 * pass through untouched. Not attached under reduced motion.
 */

/** Pixels per line when a wheel reports lines (deltaMode 1). */
const LINE = 100 / 6;
/**
 * How fast the page closes on its target, per second: the remaining distance
 * falls to 1/e in 1/RATE s (about 0.19 s), and under 1 % in about 0.85 s. Slower
 * and softer than the browser's own wheel animation, without feeling detached.
 */
const RATE = 5.4;
/** Distance per wheel unit: slightly less than the browser's, for a calmer page. */
const GAIN = 0.9;
/** Pixels between the last written position and the real one that mean another input moved the page. */
const DRIFT = 2;

export type SmoothWheel = {
  /** Glide to a document position (clamped), with the same damping as the wheel. */
  glideTo: (y: number) => void;
  /** Remove every listener and stop any glide where it is. */
  destroy: () => void;
};

const SCROLL_KEYS = new Set(["ArrowUp", "ArrowDown", "PageUp", "PageDown", "Home", "End", " "]);

/** True if an element between `from` and the document can still scroll in the wheel's direction. */
function innerScroller(from: EventTarget | null, dy: number): boolean {
  for (let n = from instanceof Element ? from : null; n && n !== document.body && n !== document.documentElement; n = n.parentElement) {
    if (n.scrollHeight <= n.clientHeight + 1) continue;
    const oy = getComputedStyle(n).overflowY;
    if (oy !== "auto" && oy !== "scroll" && oy !== "overlay") continue;
    if (dy < 0 ? n.scrollTop > 0 : n.scrollTop + n.clientHeight < n.scrollHeight - 1) return true;
  }
  return false;
}

export function attachSmoothWheel(): SmoothWheel {
  const doc = document.scrollingElement ?? document.documentElement;
  let target = window.scrollY;
  let current = target;
  let written = target;
  let raf = 0;
  let last = 0;

  const limit = (y: number) => Math.min(Math.max(0, doc.scrollHeight - window.innerHeight), Math.max(0, y));

  const frame = (now: number) => {
    // Time based, with a ceiling so a stalled frame does not turn into a jump.
    const dt = last ? Math.min(0.05, (now - last) / 1000) : 1 / 60;
    last = now;
    current += (target - current) * (1 - Math.exp(-RATE * dt));
    if (Math.abs(target - current) < 0.25) current = target;
    window.scrollTo(0, current);
    written = window.scrollY;
    if (current === target) {
      raf = 0;
      last = 0;
      return;
    }
    raf = requestAnimationFrame(frame);
  };

  /**
   * A glide starts from where the page is now. `written` must start there too: a scroll event
   * still queued from a native scroll just before (focus, a key, scrollTo) would otherwise be
   * compared with an old position and taken for another input, cancelling the glide at once.
   */
  const startFromHere = () => {
    target = current = written = window.scrollY;
  };

  const run = () => {
    if (raf) return;
    last = 0;
    raf = requestAnimationFrame(frame);
  };

  /** Hand the page back to whatever is moving it now. */
  const release = () => {
    if (raf) cancelAnimationFrame(raf);
    raf = 0;
    last = 0;
    target = current = written = window.scrollY;
  };

  const onWheel = (e: WheelEvent) => {
    if (e.defaultPrevented || e.ctrlKey) return;
    if (Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
    if (document.documentElement.hasAttribute("data-site-menu")) return;
    if (innerScroller(e.target, e.deltaY)) return;
    const unit = e.deltaMode === 1 ? LINE : e.deltaMode === 2 ? window.innerHeight : 1;
    e.preventDefault();
    if (!raf) startFromHere();
    target = limit(target + e.deltaY * unit * GAIN);
    run();
  };

  // Another input moved the page while gliding (scrollbar, keyboard, find-in-page): it wins.
  const onScroll = () => {
    if (raf && Math.abs(window.scrollY - written) > DRIFT) release();
  };
  const onPointer = () => {
    if (raf) release();
  };
  const onKey = (e: KeyboardEvent) => {
    if (raf && SCROLL_KEYS.has(e.key)) release();
  };

  window.addEventListener("wheel", onWheel, { passive: false });
  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("pointerdown", onPointer, { passive: true });
  window.addEventListener("touchstart", onPointer, { passive: true });
  window.addEventListener("keydown", onKey);

  return {
    glideTo: (y) => {
      if (!raf) startFromHere();
      target = limit(y);
      run();
    },
    destroy: () => {
      if (raf) cancelAnimationFrame(raf);
      raf = 0;
      window.removeEventListener("wheel", onWheel);
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("pointerdown", onPointer);
      window.removeEventListener("touchstart", onPointer);
      window.removeEventListener("keydown", onKey);
    },
  };
}
