import { describe, expect, it } from "vitest";

import {
  decimalsFor,
  displayUnit,
  lapTime,
  measurement,
  sectorTime,
  signedMeasurement,
  signedMs,
  signedNumber,
} from "./format";

const MINUS = "−";

describe("lapTime", () => {
  it("formats minutes, seconds and milliseconds", () => {
    expect(lapTime(71365)).toBe("1:11.365");
    expect(lapTime(65007)).toBe("1:05.007");
    expect(lapTime(120000)).toBe("2:00.000");
  });
  it("omits the minute below one minute", () => {
    expect(lapTime(59123)).toBe("59.123");
    expect(lapTime(5123)).toBe("5.123");
  });
  it("is Unavailable for null or invalid input", () => {
    expect(lapTime(null)).toBe("Unavailable");
    expect(lapTime(Number.NaN)).toBe("Unavailable");
    expect(lapTime(-5)).toBe("Unavailable");
  });
});

describe("sectorTime", () => {
  it("formats seconds with milliseconds", () => {
    expect(sectorTime(21407)).toBe("21.407");
    expect(sectorTime(9005)).toBe("9.005");
  });
  it("is Unavailable for null", () => {
    expect(sectorTime(null)).toBe("Unavailable");
  });
});

describe("signedMs", () => {
  it("uses U+2212 for negatives and a plus for positives", () => {
    expect(signedMs(-160)).toBe(`${MINUS}0.160`);
    expect(signedMs(-160)).not.toContain("-");
    expect(signedMs(45)).toBe("+0.045");
    expect(signedMs(-1600)).toBe(`${MINUS}1.600`);
    expect(signedMs(12)).toBe("+0.012");
  });
  it("shows zero without a sign and null as Unavailable", () => {
    expect(signedMs(0)).toBe("0.000");
    expect(signedMs(null)).toBe("Unavailable");
  });
});

describe("decimalsFor", () => {
  it("takes decimals from the resolution", () => {
    expect(decimalsFor(2)).toBe(0);
    expect(decimalsFor(1)).toBe(0);
    expect(decimalsFor(0.5)).toBe(1);
    expect(decimalsFor(0.1)).toBe(1);
    expect(decimalsFor(0.01)).toBe(2);
    expect(decimalsFor(0.001)).toBe(3);
  });
  it("is null where the resolution is unknown", () => {
    expect(decimalsFor(null)).toBeNull();
    expect(decimalsFor(0)).toBeNull();
    expect(decimalsFor(-1)).toBeNull();
  });
});

describe("displayUnit", () => {
  it("maps wire units to display text", () => {
    expect(displayUnit("km/h")).toBe("km/h");
    expect(displayUnit("m/s2")).toBe("m/s²");
    expect(displayUnit("m")).toBe("m");
    expect(displayUnit("g")).toBe("g");
    expect(displayUnit("ms")).toBe("ms");
    expect(displayUnit("gear")).toBe("");
  });
});

describe("measurement", () => {
  it("uses the resolution for decimals and appends the unit", () => {
    expect(measurement(212.46, "km/h", 0.1)).toBe("212.5 km/h");
    expect(measurement(212.46, "km/h", 2)).toBe("212 km/h");
    expect(measurement(1.234, "g", 0.01)).toBe("1.23 g");
    expect(measurement(3.14159, "m/s2", 0.01)).toBe("3.14 m/s²");
    expect(measurement(112.6, "m", 1)).toBe("113 m");
  });
  it("prints gear as an integer with no unit text", () => {
    expect(measurement(5, "gear", null)).toBe("5");
    expect(measurement(5.2, "gear", 0.1)).toBe("5");
  });
  it("uses U+2212 for negatives", () => {
    expect(measurement(-3.4, "km/h", 0.1)).toBe(`${MINUS}3.4 km/h`);
  });
  it("never shows a negative zero", () => {
    expect(measurement(-0.04, "km/h", 0.1)).toBe("0.0 km/h");
    expect(measurement(-0.2, "km/h", 2)).toBe("0 km/h");
  });
  it("is Unavailable for null and non-finite values, never zero", () => {
    expect(measurement(null, "km/h", 0.1)).toBe("Unavailable");
    expect(measurement(Number.NaN, "km/h", 0.1)).toBe("Unavailable");
    expect(measurement(null, "gear", null)).toBe("Unavailable");
  });
  it("falls back to one decimal when the resolution is unknown, except metres and gear", () => {
    expect(measurement(130, "km/h", null)).toBe("130.0 km/h");
    expect(measurement(1.234, "g", 0)).toBe("1.2 g");
    expect(measurement(3.14, "m/s2", null)).toBe("3.1 m/s²");
  });
  it("prints stations in whole metres when the resolution is null or 0", () => {
    expect(measurement(113.04, "m", 0)).toBe("113 m");
    expect(measurement(113.6, "m", null)).toBe("114 m");
    expect(signedMeasurement(5, "m", 0)).toBe("+5 m");
    expect(signedMeasurement(-4.6, "m", null)).toBe(`${MINUS}5 m`);
    expect(signedNumber(5, "m", null)).toBe("+5");
    expect(measurement(113.04, "m", 0.1)).toBe("113.0 m");
    expect(measurement(4, "gear", 0)).toBe("4");
    expect(signedMeasurement(1, "gear", null)).toBe("+1");
  });
});
