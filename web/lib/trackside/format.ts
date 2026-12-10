// Number and time formatting for the Trackside workstation.
// Negative values use U+2212. A missing value is the word "Unavailable", never zero.

export const UNAVAILABLE = "Unavailable";
export const MINUS = "−";

/** Decimals used when a measurement carries no usable resolution. */
const FALLBACK_DECIMALS = 1;

function isFiniteNumber(ms: number | null): ms is number {
  return ms !== null && Number.isFinite(ms);
}

/** Milliseconds as `m:ss.mmm`, or `s.mmm` below one minute. */
export function lapTime(ms: number | null): string {
  if (!isFiniteNumber(ms) || ms < 0) return UNAVAILABLE;
  const total = Math.round(ms);
  const minutes = Math.floor(total / 60_000);
  const seconds = Math.floor((total % 60_000) / 1000);
  const millis = total % 1000;
  const mmm = String(millis).padStart(3, "0");
  if (minutes === 0) return `${seconds}.${mmm}`;
  return `${minutes}:${String(seconds).padStart(2, "0")}.${mmm}`;
}

/** A sector time in seconds with milliseconds. */
export function sectorTime(ms: number | null): string {
  if (!isFiniteNumber(ms) || ms < 0) return UNAVAILABLE;
  const total = Math.round(ms);
  return `${Math.floor(total / 1000)}.${String(total % 1000).padStart(3, "0")}`;
}

/** A signed time difference in seconds: `−0.160`, `+0.045`, `0.000`. */
export function signedMs(ms: number | null): string {
  if (!isFiniteNumber(ms)) return UNAVAILABLE;
  const total = Math.round(ms);
  if (total === 0) return "0.000";
  const abs = Math.abs(total);
  const body = `${Math.floor(abs / 1000)}.${String(abs % 1000).padStart(3, "0")}`;
  return `${total < 0 ? MINUS : "+"}${body}`;
}

/** Decimals implied by a resolution: max(0, ceil(-log10(resolution))). Null when unknown. */
export function decimalsFor(resolution: number | null): number | null {
  if (resolution === null || !Number.isFinite(resolution) || resolution <= 0) return null;
  // Round away floating-point noise so 0.001 gives 3, not 4.
  const exact = Math.round(-Math.log10(resolution) * 1e9) / 1e9;
  return Math.min(6, Math.max(0, Math.ceil(exact)));
}

/** Display text for a wire unit. Gear carries no unit text. */
export function displayUnit(unit: string): string {
  if (unit === "m/s2") return "m/s²";
  if (unit === "gear") return "";
  return unit;
}

/** The digits of a magnitude at the right precision, and whether it rounds to zero. */
export function magnitude(abs: number, unit: string, resolution: number | null): { text: string; zero: boolean } {
  // Gear is an integer. Event stations (metres) with no recorded resolution print whole metres:
  // a decimal would imply a precision the data lacks.
  const unknownDecimals = unit === "m" ? 0 : FALLBACK_DECIMALS;
  const decimals = unit === "gear" ? 0 : (decimalsFor(resolution) ?? unknownDecimals);
  const text = abs.toFixed(decimals);
  return { text, zero: Number(text) === 0 };
}

function withUnit(text: string, unit: string): string {
  const u = displayUnit(unit);
  return u ? `${text} ${u}` : text;
}

/**
 * A single measured value with its unit, rounded to the measurement's recorded resolution.
 * Negative values use U+2212. Null reads "Unavailable".
 */
export function measurement(v: number | null, unit: string, resolution: number | null): string {
  if (!isFiniteNumber(v)) return UNAVAILABLE;
  const { text, zero } = magnitude(Math.abs(v), unit, resolution);
  const signed = v < 0 && !zero ? `${MINUS}${text}` : text;
  return withUnit(signed, unit);
}

/** A signed number at the measurement's precision without unit text: `+1`, `−3.4`. */
export function signedNumber(v: number | null, unit: string, resolution: number | null): string {
  if (!isFiniteNumber(v)) return UNAVAILABLE;
  const { text, zero } = magnitude(Math.abs(v), unit, resolution);
  return zero ? text : `${v < 0 ? MINUS : "+"}${text}`;
}

/** Like `measurement`, with an explicit plus sign on positive values (for differences and ranges). */
export function signedMeasurement(v: number | null, unit: string, resolution: number | null): string {
  if (!isFiniteNumber(v)) return UNAVAILABLE;
  return withUnit(signedNumber(v, unit, resolution), unit);
}
