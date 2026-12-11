"use client";

import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { zoom as d3zoom, zoomIdentity, zoomTransform } from "d3-zoom";
import type { D3ZoomEvent, ZoomBehavior } from "d3-zoom";
import { select } from "d3-selection";
import type { Selection } from "d3-selection";
import { useCallback, useId, useImperativeHandle, useMemo, useRef, useState } from "react";
import type { KeyboardEvent as ReactKeyboardEvent, PointerEvent as ReactPointerEvent, Ref, RefObject } from "react";

import type { ClockSnapshot } from "@/lib/trackside/clock";
import type { Reference, Role, Zone } from "@/lib/trackside/contract";
import { INSTRUMENT_WELL } from "@/lib/trackside/identity/resolve";
import type { RoleStyle } from "@/lib/trackside/identity/resolve";
import { VIEW, buildMapGeometry, frameAt, nearestStation, outwardNormal, zoneAt, zoneMid, zonePath } from "@/lib/trackside/mapgeom";
import type { MapGeometry } from "@/lib/trackside/mapgeom";
import { roleReplay } from "@/lib/trackside/replay";
import { useTrackside } from "@/lib/trackside/store";

import styles from "./CircuitMap.module.css";
import { usePair } from "./pair";
import { useClock, useClockSubscription, useTracksideStore } from "./TracksideContext";

gsap.registerPlugin(useGSAP);

export type MapHandle = {
  /** Zoom in on a station and centre it (instant; the view never animates across the map). */
  centreOnStation(stationM: number): void;
};

type Props = {
  reference: Reference;
  expanded: boolean;
  onToggleExpand: () => void;
  expandRef: RefObject<HTMLButtonElement | null>;
  /** Stroke-reveal the track once, now. Latched at mount. */
  drawIn: boolean;
  onDrawn: () => void;
  handleRef: Ref<MapHandle>;
};

const ROLES: Role[] = ["A", "B"];
const MIN_ZOOM = 1;
const MAX_ZOOM = 8;
const ZOOM_STEP = 1.6;
const HOVER_RADIUS_PX = 22;
const HALO = "rgb(245 241 235 / 0.85)";

/** Position a group at a map point while keeping its contents at a constant screen size. */
const place = (x: number, y: number) =>
  `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) scale(calc(1 / (var(--k, 1) * var(--s, 1))))`;

/** Text placement beside a point, along a direction: anchor and offsets in screen pixels. */
function beside(dx: number, dy: number, distance: number) {
  const anchor = dx > 0.45 ? "start" : dx < -0.45 ? "end" : "middle";
  return { x: dx * distance, y: dy * distance, anchor } as const;
}

function reducedMotion() {
  return typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function IconPlus() {
  return (
    <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false">
      <path d="M8 3v10M3 8h10" fill="none" stroke="currentColor" strokeWidth="1.5" />
    </svg>
  );
}
function IconMinus() {
  return (
    <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false">
      <path d="M3 8h10" fill="none" stroke="currentColor" strokeWidth="1.5" />
    </svg>
  );
}
function IconReset() {
  return (
    <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false">
      <path d="M2.5 6V2.5H6M13.5 6V2.5H10M2.5 10v3.5H6M13.5 10v3.5H10" fill="none" stroke="currentColor" strokeWidth="1.5" />
    </svg>
  );
}
function IconExpand({ open }: { open: boolean }) {
  return (
    <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false">
      {open ? (
        <path d="M3 3l10 10M13 3L3 13" fill="none" stroke="currentColor" strokeWidth="1.5" />
      ) : (
        <path d="M9.5 2.5h4v4M6.5 13.5h-4v-4M13.5 2.5L9 7M2.5 13.5L7 9" fill="none" stroke="currentColor" strokeWidth="1.5" />
      )}
    </svg>
  );
}

type ZoneView = { zone: Zone; d: string; labelX: number; labelY: number; inX: number; inY: number };

export function CircuitMap({ reference, expanded, onToggleExpand, expandRef, drawIn, onDrawn, handleRef }: Props) {
  const store = useTracksideStore();
  const clock = useClock();
  const pair = usePair(store);
  const zoneId = useTrackside(store, (s) => s.zoneId);
  const elapsed = useTrackside(store, (s) => s.elapsed.data);
  const distance = useTrackside(store, (s) => s.distance.data);

  const geometry = useMemo<MapGeometry | null>(() => buildMapGeometry(reference), [reference]);
  const maskId = useId();

  const wellRef = useRef<HTMLDivElement>(null);
  const svgRef = useRef<SVGSVGElement>(null);
  const worldRef = useRef<SVGGElement>(null);
  const trackRef = useRef<SVGGElement>(null);
  const labelsRef = useRef<SVGGElement>(null);
  const maskPathRef = useRef<SVGPathElement>(null);
  const cursorRef = useRef<SVGGElement>(null);
  const markerRefs = useRef<Record<Role, SVGGElement | null>>({ A: null, B: null });
  const zoneRefs = useRef(new Map<number, SVGGElement>());
  const [zoomed, setZoomed] = useState(false);
  const [maxed, setMaxed] = useState(false);
  const controller = useRef<{ sel: Selection<SVGSVGElement, unknown, null, undefined>; zoom: ZoomBehavior<SVGSVGElement, unknown> } | null>(null);
  const hoveredZone = useRef<number | null>(null);
  const observer = useRef<ResizeObserver | null>(null);

  const [revealing, setRevealing] = useState(() => drawIn && !reducedMotion());
  const [focusedZone, setFocusedZone] = useState<number | null>(null);

  const zones = useMemo<ZoneView[]>(() => {
    if (!geometry) return [];
    const out: ZoneView[] = [];
    for (const zone of reference.zones) {
      const mid = frameAt(geometry, reference, zoneMid(zone, geometry.lengthM));
      if (!mid) continue;
      const outward = outwardNormal(geometry, mid);
      out.push({ zone, d: zonePath(geometry, reference, zone), labelX: mid.x, labelY: mid.y, inX: -outward.x, inY: -outward.y });
    }
    return out;
  }, [geometry, reference]);

  const markers = useMemo(() => {
    if (!geometry) return [];
    return reference.markers.flatMap((m) => {
      const f = frameAt(geometry, reference, m.station_m);
      if (!f) return [];
      const [x, y] = geometry.projector.toScreen(m.x_m, m.y_m);
      const out = outwardNormal(geometry, f);
      return [{ marker: m, x, y, ox: out.x, oy: out.y }];
    });
  }, [geometry, reference]);

  const timing = useMemo(() => {
    if (!geometry) return [];
    return reference.timing_lines.flatMap((t) => {
      if (t.station_m === null) return [];
      const f = frameAt(geometry, reference, t.station_m);
      if (!f) return [];
      // Labelled on the inside of the loop, where the well's edge never clips them.
      const out = outwardNormal(geometry, f);
      return [{ line: t, f, ox: -out.x, oy: -out.y }];
    });
  }, [geometry, reference]);

  // ---------------------------------------------------------------- per-frame drawing

  const roleStyles: Record<Role, RoleStyle | null> = { A: pair.A?.style ?? null, B: pair.B?.style ?? null };
  const styleA = roleStyles.A;
  const styleB = roleStyles.B;

  const draw = useCallback(
    (snap: ClockSnapshot) => {
      if (!geometry) return;
      const L = geometry.lengthM;

      // Pointer cursor: a thin tick across the track at the shared hover station.
      const cursor = cursorRef.current;
      if (cursor) {
        const f = snap.hoverM !== null ? frameAt(geometry, reference, snap.hoverM) : null;
        if (f) {
          cursor.style.transform = `${place(f.x, f.y)} rotate(${Math.atan2(f.ty, f.tx).toFixed(4)}rad)`;
          cursor.style.visibility = "visible";
        } else {
          cursor.style.visibility = "hidden";
        }
      }

      // The zone under the shared hover station is emphasised, wherever the hover came from.
      const hz = snap.hoverM !== null ? (zoneAt(reference.zones, snap.hoverM, L)?.zone_id ?? null) : null;
      if (hz !== hoveredZone.current) {
        if (hoveredZone.current !== null) zoneRefs.current.get(hoveredZone.current)?.removeAttribute("data-hover");
        if (hz !== null) zoneRefs.current.get(hz)?.setAttribute("data-hover", "true");
        hoveredZone.current = hz;
      }

      // Driver markers.
      const styleOf: Record<Role, RoleStyle | null> = { A: styleA, B: styleB };
      for (const role of ROLES) {
        const g = markerRefs.current[role];
        if (!g) continue;
        const state = roleReplay(elapsed?.roles[role] ?? null, distance?.roles[role] ?? null, snap, L);
        const style = styleOf[role];
        const f = state.stationM !== null && style ? frameAt(geometry, reference, state.stationM) : null;
        g.dataset.state = state.status;
        if (!f || state.stationM === null) {
          g.style.visibility = "hidden";
          g.removeAttribute("data-station");
          continue;
        }
        // In distance mode the two markers share a station: separate them across the track.
        const side = snap.mode === "distance" ? (role === "A" ? 1 : -1) : 0;
        const ox = f.nx * side * 7;
        const oy = f.ny * side * 7;
        g.style.transform = `${place(f.x, f.y)} translate(${ox.toFixed(1)}px, ${oy.toFixed(1)}px)`;
        g.style.visibility = "visible";
        g.dataset.station = state.stationM.toFixed(1);
        const label = g.querySelector("text");
        if (label) {
          // Apart in elapsed mode so two close markers do not overprint their codes.
          const dir = side === 0 ? (role === "A" ? { dx: 0.7, dy: -0.7 } : { dx: -0.7, dy: 0.7 }) : { dx: f.nx * side, dy: f.ny * side };
          const b = beside(dir.dx, dir.dy, 12);
          label.setAttribute("x", b.x.toFixed(1));
          label.setAttribute("y", b.y.toFixed(1));
          label.setAttribute("text-anchor", b.anchor);
        }
      }
    },
    [geometry, reference, elapsed, distance, styleA, styleB],
  );
  useClockSubscription(draw);

  // ---------------------------------------------------------------- draw-in

  useGSAP(
    () => {
      if (!drawIn) return;
      onDrawn();
      const mask = maskPathRef.current;
      if (!revealing || !mask) return;
      const tl = gsap.timeline({ onComplete: () => setRevealing(false) });
      tl.fromTo(mask, { strokeDashoffset: 1 }, { strokeDashoffset: 0, duration: 0.7, ease: "power2.inOut" }, 0);
      if (labelsRef.current) {
        tl.fromTo(labelsRef.current, { opacity: 0 }, { opacity: 1, duration: 0.25, ease: "power1.out", clearProps: "opacity" }, 0.55);
      }
    },
    { scope: wellRef, dependencies: [geometry] },
  );

  // ---------------------------------------------------------------- zoom and pan

  const applyZoom = useCallback((k: number, x: number, y: number) => {
    const svg = svgRef.current;
    const world = worldRef.current;
    if (!svg || !world) return;
    world.setAttribute("transform", `translate(${x} ${y}) scale(${k})`);
    world.style.setProperty("--k", String(k));
    svg.dataset.zoom = k.toFixed(2);
    // One finger scrolls the page until the map is zoomed in; then it pans the map.
    svg.style.touchAction = k > MIN_ZOOM + 1e-6 ? "none" : "pan-y";
    // Booleans only: a wheel gesture re-renders just when a limit is crossed.
    setZoomed(k > MIN_ZOOM + 1e-6);
    setMaxed(k >= MAX_ZOOM - 1e-6);
  }, []);

  const setSvg = useCallback(
    (node: SVGSVGElement | null) => {
      svgRef.current = node;
      if (!node) {
        controller.current?.sel.on(".zoom", null);
        controller.current = null;
        observer.current?.disconnect();
        observer.current = null;
        return;
      }
      // Screen pixels per map unit (the viewBox fit): overlays divide it out to keep their pixel size.
      const measure = () => {
        const s = node.getScreenCTM()?.a;
        if (s && Number.isFinite(s) && s > 0) node.style.setProperty("--s", s.toFixed(4));
      };
      measure();
      if (typeof ResizeObserver !== "undefined") {
        observer.current = new ResizeObserver(measure);
        observer.current.observe(node);
      }
      const sel = select<SVGSVGElement, unknown>(node);
      const behaviour = d3zoom<SVGSVGElement, unknown>()
        .scaleExtent([MIN_ZOOM, MAX_ZOOM])
        .extent([
          [0, 0],
          [VIEW.w, VIEW.h],
        ])
        .translateExtent([
          [0, 0],
          [VIEW.w, VIEW.h],
        ])
        .filter((event: Event) => {
          if (event.type === "wheel") {
            const e = event as WheelEvent;
            // The page keeps its scroll unless the map is engaged (focus inside it) or a zoom
            // gesture (ctrl, command, trackpad pinch) is made.
            return e.ctrlKey || e.metaKey || (wellRef.current?.contains(document.activeElement) ?? false);
          }
          if (event.type.startsWith("touch")) {
            const zoomed = zoomTransform(node).k > MIN_ZOOM + 1e-6;
            return zoomed || ((event as TouchEvent).touches?.length ?? 0) > 1;
          }
          const e = event as MouseEvent;
          return !e.button && !e.ctrlKey;
        })
        .on("zoom", (event: D3ZoomEvent<SVGSVGElement, unknown>) => applyZoom(event.transform.k, event.transform.x, event.transform.y));
      sel.call(behaviour).on("dblclick.zoom", null);
      controller.current = { sel, zoom: behaviour };
      const t = zoomTransform(node);
      applyZoom(t.k, t.x, t.y);
    },
    [applyZoom],
  );

  const zoomBy = useCallback((factor: number) => {
    const c = controller.current;
    if (c) c.sel.call(c.zoom.scaleBy, factor);
  }, []);
  const resetView = useCallback(() => {
    const c = controller.current;
    if (c) c.sel.call(c.zoom.transform, zoomIdentity);
  }, []);

  useImperativeHandle(
    handleRef,
    () => ({
      centreOnStation(stationM: number) {
        const c = controller.current;
        const svg = svgRef.current;
        if (!c || !svg || !geometry) return;
        const f = frameAt(geometry, reference, stationM);
        if (!f) return;
        const k = Math.max(zoomTransform(svg).k, 2.5);
        c.sel.call(c.zoom.scaleTo, k);
        c.sel.call(c.zoom.translateTo, f.x, f.y);
      },
    }),
    [geometry, reference],
  );

  // ---------------------------------------------------------------- pointer and keyboard

  const toMapPoint = (clientX: number, clientY: number) => {
    const svg = svgRef.current;
    const ctm = svg?.getScreenCTM();
    if (!svg || !ctm) return null;
    const p = new DOMPoint(clientX, clientY).matrixTransform(ctm.inverse());
    const t = zoomTransform(svg);
    const [x, y] = t.invert([p.x, p.y]);
    return { x, y, userPerPx: 1 / (ctm.a * t.k) };
  };

  const onPointerMove = (event: ReactPointerEvent<SVGSVGElement>) => {
    if (!geometry || event.pointerType === "touch") return;
    const p = toMapPoint(event.clientX, event.clientY);
    const hit = p ? nearestStation(geometry, p.x, p.y) : null;
    clock.hover(p && hit && hit.distance <= HOVER_RADIUS_PX * p.userPerPx ? hit.stationM : null);
  };

  const focusZone = (id: number) => {
    setFocusedZone(id);
    zoneRefs.current.get(id)?.focus();
  };

  const onZoneKey = (event: ReactKeyboardEvent<SVGGElement>, index: number) => {
    const n = zones.length;
    let next = -1;
    switch (event.key) {
      case "ArrowRight":
      case "ArrowDown":
        next = (index + 1) % n;
        break;
      case "ArrowLeft":
      case "ArrowUp":
        next = (index - 1 + n) % n;
        break;
      case "Home":
        next = 0;
        break;
      case "End":
        next = n - 1;
        break;
      case "Enter":
      case " ":
        event.preventDefault();
        setFocusedZone(zones[index].zone.zone_id);
        void store.selectZone(zones[index].zone.zone_id);
        return;
      default:
        return;
    }
    event.preventDefault();
    focusZone(zones[next].zone.zone_id);
  };

  const onMapKey = (event: ReactKeyboardEvent<HTMLDivElement>) => {
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    if (event.key === "+" || event.key === "=") zoomBy(ZOOM_STEP);
    else if (event.key === "-" || event.key === "_") zoomBy(1 / ZOOM_STEP);
    else if (event.key === "0") resetView();
    else return;
    event.preventDefault();
  };

  // The roving tab stop: the last zone focused, else the selected zone, else the first.
  const known = (id: number | null) => (id !== null && zones.some((z) => z.zone.zone_id === id) ? id : null);
  const tabStop = known(focusedZone) ?? known(zoneId) ?? zones[0]?.zone.zone_id ?? null;

  // The integration seam used by tests and by the charts: inspect a station on the line.
  const wellCallback = useCallback(
    (node: HTMLDivElement | null) => {
      wellRef.current = node;
      if (!node) return;
      const onScrub = (event: Event) => {
        const stationM = (event as CustomEvent<{ stationM: number }>).detail?.stationM;
        if (typeof stationM === "number") clock.scrubDistance(stationM);
      };
      node.addEventListener("trackside:scrub-distance", onScrub);
      return () => node.removeEventListener("trackside:scrub-distance", onScrub);
    },
    [clock],
  );

  if (!geometry) {
    return (
      <div className={styles.stage} data-variant={expanded ? "expanded" : "inline"}>
        <p className={styles.empty}>The reference line has too few points to draw.</p>
      </div>
    );
  }

  const noMarkers = reference.markers.length === 0;
  const summary = `Circuit map with ${zones.length} ${zones.length === 1 ? "zone" : "zones"}. Plus and minus zoom, zero resets the view.`;

  return (
    <div className={styles.stage} data-variant={expanded ? "expanded" : "inline"}>
      <div className={styles.well} ref={wellCallback} onKeyDown={onMapKey} data-testid="circuit-well">
        <svg
          ref={setSvg}
          className={styles.svg}
          viewBox={`0 0 ${VIEW.w} ${VIEW.h}`}
          preserveAspectRatio="xMidYMid meet"
          role="group"
          aria-label={summary}
          data-testid="circuit-svg"
          onPointerMove={onPointerMove}
          onPointerLeave={() => clock.hover(null)}
        >
          <defs>
            <mask id={maskId} maskUnits="userSpaceOnUse" x="0" y="0" width={VIEW.w} height={VIEW.h}>
              <path
                ref={maskPathRef}
                d={geometry.d}
                pathLength={1}
                fill="none"
                stroke="#fff"
                strokeWidth={48}
                strokeDasharray="1 1"
                strokeDashoffset={revealing ? 1 : 0}
              />
            </mask>
          </defs>
          <g ref={worldRef} className={styles.world}>
            <g ref={trackRef} mask={revealing ? `url(#${maskId})` : undefined}>
              <path className={styles.track} d={geometry.d} data-testid="circuit-track" />
              {zones.map((z, i) => {
                const selected = zoneId === z.zone.zone_id;
                const corners = z.zone.corner_labels.length > 0 ? `, corners ${z.zone.corner_labels.join(", ")}` : "";
                return (
                  <g
                    key={z.zone.zone_id}
                    ref={(node) => {
                      if (node) zoneRefs.current.set(z.zone.zone_id, node);
                      else zoneRefs.current.delete(z.zone.zone_id);
                    }}
                    className={styles.zone}
                    role="button"
                    tabIndex={tabStop === z.zone.zone_id ? 0 : -1}
                    aria-pressed={selected}
                    aria-label={`${z.zone.label}${corners}`}
                    data-zone={z.zone.zone_id}
                    data-selected={selected ? "true" : undefined}
                    onClick={() => {
                      setFocusedZone(z.zone.zone_id);
                      void store.selectZone(z.zone.zone_id);
                    }}
                    onFocus={() => setFocusedZone(z.zone.zone_id)}
                    onKeyDown={(e) => onZoneKey(e, i)}
                  >
                    <path className={styles.casingOuter} d={z.d} />
                    <path className={styles.casingInner} d={z.d} />
                    <path className={styles.seg} d={z.d} />
                    <path className={styles.hit} d={z.d} />
                  </g>
                );
              })}
            </g>

            <g ref={labelsRef} className={styles.labels} aria-hidden="true">
              {timing.map(({ line, f, ox, oy }) => {
                const b = beside(ox, oy, 17);
                return (
                  <g key={line.label} className={styles.timing} style={{ transform: place(f.x, f.y) }} data-testid="circuit-timing-line">
                    <line x1={-f.nx * 10} y1={-f.ny * 10} x2={f.nx * 10} y2={f.ny * 10} />
                    <text x={b.x} y={b.y} textAnchor={b.anchor} dominantBaseline="central">
                      {line.label}
                    </text>
                  </g>
                );
              })}
              {markers.map(({ marker, x, y, ox, oy }) => (
                <g key={`${marker.label}-${marker.station_m}`} className={styles.marker} style={{ transform: place(x, y) }} data-testid="circuit-marker">
                  <line x1={0} y1={0} x2={ox * 10} y2={oy * 10} />
                  <circle cx={ox * 18} cy={oy * 18} r={8.5} />
                  <text x={ox * 18} y={oy * 18} textAnchor="middle" dominantBaseline="central">
                    {marker.label}
                  </text>
                </g>
              ))}
              {zones.map((z) => {
                const b = beside(z.inX, z.inY, 22);
                const corners = z.zone.corner_labels.join(" ");
                return (
                  <g
                    key={z.zone.zone_id}
                    className={styles.zoneLabel}
                    style={{ transform: place(z.labelX, z.labelY) }}
                    data-selected={zoneId === z.zone.zone_id ? "true" : undefined}
                    data-testid="circuit-zone-label"
                  >
                    <text x={b.x} y={b.y} textAnchor={b.anchor} dominantBaseline="central">
                      {z.zone.label}
                    </text>
                    {corners && (
                      <text className={styles.corners} x={b.x} y={b.y + 13} textAnchor={b.anchor} dominantBaseline="central">
                        {corners}
                      </text>
                    )}
                  </g>
                );
              })}
            </g>

            <g ref={cursorRef} className={styles.cursor} aria-hidden="true" data-testid="circuit-cursor" style={{ visibility: "hidden" }}>
              <line x1={0} y1={-12} x2={0} y2={12} />
            </g>

            {ROLES.map((role) => {
              const style = roleStyles[role];
              const code = pair[role]?.driver.code ?? role;
              if (!style) return null;
              const body =
                style.marker === "circle" ? (
                  <>
                    {style.outline && <circle r={8.75} fill={HALO} />}
                    <circle r={7} fill={style.colour} stroke={style.outline ? "none" : INSTRUMENT_WELL} strokeWidth={2} />
                  </>
                ) : (
                  <>
                    {style.outline && <rect x={-8} y={-8} width={16} height={16} fill={HALO} />}
                    <rect x={-6} y={-6} width={12} height={12} fill={style.colour} stroke={style.outline ? "none" : INSTRUMENT_WELL} strokeWidth={2} />
                  </>
                );
              return (
                <g
                  key={role}
                  ref={(node) => {
                    markerRefs.current[role] = node;
                  }}
                  className={styles.driver}
                  style={{ visibility: "hidden" }}
                  aria-hidden="true"
                  data-role={role}
                  data-testid={`circuit-driver-${role}`}
                >
                  {body}
                  <text dominantBaseline="central">{code}</text>
                </g>
              );
            })}
          </g>
        </svg>

        <div className={styles.toolbar} role="toolbar" aria-label="Map view" aria-orientation="vertical">
          <button type="button" className={styles.tool} aria-label="Zoom in" title="Zoom in (+)" onClick={() => zoomBy(ZOOM_STEP)} disabled={maxed}>
            <IconPlus />
          </button>
          <button type="button" className={styles.tool} aria-label="Zoom out" title="Zoom out (−)" onClick={() => zoomBy(1 / ZOOM_STEP)} disabled={!zoomed}>
            <IconMinus />
          </button>
          <button type="button" className={styles.tool} aria-label="Reset view" title="Reset view (0)" onClick={resetView} disabled={!zoomed}>
            <IconReset />
          </button>
          <button
            type="button"
            ref={expandRef}
            className={styles.tool}
            aria-label={expanded ? "Close expanded map" : "Expand map"}
            title={expanded ? "Close expanded map" : "Expand map"}
            onClick={onToggleExpand}
          >
            <IconExpand open={expanded} />
          </button>
        </div>
        {noMarkers && <p className={`${styles.note}`}>Corner numbers unavailable for this session</p>}
      </div>

      <div className={styles.caption}>
        <p className={styles.copy}>Positions follow one registered reference line. Lateral racing lines are not measured.</p>
      </div>
    </div>
  );
}
