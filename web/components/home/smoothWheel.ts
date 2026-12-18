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
/** Base convergence rate for discrete mouse-wheel notches (1/s). */
const RATE_WHEEL = 10.5;
/** Convergence rate for precision-touchpad / OS-inertial pixel streams (avoids double-inertia). */
const RATE_DIRECT = 28;
/** Convergence rate for programmatic anchor/focus glides. */
const RATE_GLIDE = 8.8;
/** Minimum terminal glide speed (px/s) so residual deceleration lands cleanly without sub-pixel crawl. */
const MIN_SPEED_WHEEL = 56;
const MIN_SPEED_GLIDE = 42;
/** Snap threshold (px) aligned with device-pixel scroll rounding. */
const SNAP = 0.5;
/** Distance per discrete wheel unit. */
const GAIN_WHEEL = 0.92;
/** Pixels between the last written position and the real one that mean another input moved the page. */
const DRIFT = 3;

export type SmoothWheel = {
  /** Glide to a document position (clamped), with controlled damping. */
  glideTo: (y: number) => void;
  /** Remove every listener and stop any glide where it is. */
  destroy: () => void;
};

type GlideMode = "wheel" | "direct" | "glide";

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

export function attachSmoothWheel(onStep?: (y: number) => void): SmoothWheel {
  const doc = document.scrollingElement ?? document.documentElement;
  let target = window.scrollY;
  let current = target;
  let written = target;
  let maxScroll = Math.max(0, doc.scrollHeight - window.innerHeight);
  let mode: GlideMode = "wheel";
  let raf = 0;
  let last = 0;
  let lastWheelAt = 0;
  let lastAbsPx = 0;

  const updateMaxScroll = () => {
    maxScroll = Math.max(0, doc.scrollHeight - window.innerHeight);
    if (target > maxScroll) target = maxScroll;
  };

  const limit = (y: number) => Math.min(maxScroll, Math.max(0, y));

  const frame = (now: number) => {
    // Time based, with a ceiling so a stalled frame does not turn into a jump.
    const dt = last ? Math.min(0.05, (now - last) / 1000) : 1 / 60;
    last = now;

    const rem = target - current;
    const absRem = Math.abs(rem);
    if (absRem <= SNAP) {
      current = target;
    } else {
      const rate =
        mode === "direct"
          ? RATE_DIRECT
          : mode === "glide"
            ? RATE_GLIDE
            : RATE_WHEEL + Math.min(7.5, absRem * 0.007);
      const minSpeed = mode === "glide" ? MIN_SPEED_GLIDE : MIN_SPEED_WHEEL;
      const expStep = absRem * (1 - Math.exp(-rate * dt));
      const step = Math.min(absRem, Math.max(expStep, minSpeed * dt));
      current += Math.sign(rem) * step;
      if (Math.abs(target - current) <= SNAP) current = target;
    }

    written = limit(current);
    window.scrollTo(0, written);
    onStep?.(written);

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
    updateMaxScroll();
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
    const rawPx = e.deltaY * unit;
    if (rawPx === 0) return;

    e.preventDefault();
    if (!raf) startFromHere();

    // Detect precision-touchpad / OS-inertial pixel streams so we don't double-damp OS momentum.
    const now = performance.now();
    const absPx = Math.abs(rawPx);
    const dtWheel = now - lastWheelAt;
    const isFinePixel = e.deltaMode === 0 && (!Number.isInteger(e.deltaY) || absPx < 50);
    const isDecayingStream = e.deltaMode === 0 && dtWheel < 32 && lastAbsPx > 0 && absPx < lastAbsPx * 0.96;
    lastWheelAt = now;
    lastAbsPx = absPx;

    const direct = isFinePixel || isDecayingStream;
    mode = direct ? "direct" : "wheel";
    const delta = rawPx * (direct ? 1 : GAIN_WHEEL);

    // Direction reversal: immediately cancel unconsumed opposing lead so reverse input responds on frame 1.
    if ((delta > 0 && target < current) || (delta < 0 && target > current)) {
      target = current;
    }

    target = limit(target + delta);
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

  const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(updateMaxScroll) : null;
  ro?.observe(document.documentElement);
  if (document.body) ro?.observe(document.body);

  window.addEventListener("wheel", onWheel, { passive: false });
  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("resize", updateMaxScroll, { passive: true });
  window.addEventListener("pointerdown", onPointer, { passive: true });
  window.addEventListener("touchstart", onPointer, { passive: true });
  window.addEventListener("keydown", onKey);

  return {
    glideTo: (y) => {
      if (!raf) startFromHere();
      else updateMaxScroll();
      mode = "glide";
      target = limit(y);
      run();
    },
    destroy: () => {
      if (raf) cancelAnimationFrame(raf);
      raf = 0;
      ro?.disconnect();
      window.removeEventListener("wheel", onWheel);
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", updateMaxScroll);
      window.removeEventListener("pointerdown", onPointer);
      window.removeEventListener("touchstart", onPointer);
      window.removeEventListener("keydown", onKey);
    },
  };
}
