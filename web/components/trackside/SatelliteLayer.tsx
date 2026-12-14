"use client";

import { useEffect, useLayoutEffect, useMemo, useState, useSyncExternalStore } from "react";

import type { Reference } from "@/lib/trackside/contract";
import type { Projector } from "@/lib/trackside/geometry";
import { makeSatellitePlan, type SatellitePlan } from "@/lib/trackside/satellite";

const LOAD_TIMEOUT_MS = 10_000;
const subscribe = () => () => {};
const clientReady = () => true;
const serverReady = () => false;
export type SatelliteAttribution = { text: string; href: string };

type Props = {
  reference: Reference | null;
  projector: Projector | null;
  onAttribution?: (attribution: SatelliteAttribution | null) => void;
};

/** Load the whole registered tile group before replacing the graphite background. */
export function SatelliteLayer({ reference, projector, onAttribution }: Props) {
  // Cached SVG images can load before hydration attaches their handlers.
  const hydrated = useSyncExternalStore(subscribe, clientReady, serverReady);
  const apiKey = process.env.NEXT_PUBLIC_TRACKSIDE_ESRI_KEY;
  const referenceId = hydrated && reference?.provenance.data_kind === "provider"
    ? reference.reference_id : null;
  const [registration, setRegistration] = useState<{ referenceId: string; json: string } | null>(null);

  useEffect(() => {
    if (!referenceId) return;
    const controller = new AbortController();
    void fetch(`/trackside/imagery/${encodeURIComponent(referenceId)}`, { signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) return;
        const json = await response.text();
        if (!controller.signal.aborted) setRegistration({ referenceId, json });
      })
      .catch(() => undefined); // The circuit keeps its graphite surface.
    return () => controller.abort();
  }, [referenceId]);

  const plan = useMemo(() => hydrated && reference && projector ? makeSatellitePlan(
    reference,
    projector,
    apiKey,
    registration?.referenceId === referenceId ? registration?.json : undefined,
  ) : null, [hydrated, reference, projector, apiKey, referenceId, registration]);

  if (!plan || !reference) return null;
  // The tile path distinguishes an archival release from the current imagery at the same XYZ.
  const tileKey = plan.tiles.map(({ href }) => href.split("?", 1)[0]).join(",");
  return <SatelliteTiles key={`${reference.session_id}/${reference.reference_id}:${tileKey}`} plan={plan} onAttribution={onAttribution} />;
}

function SatelliteTiles({ plan, onAttribution }: { plan: SatellitePlan; onAttribution?: Props["onAttribution"] }) {
  const [loaded, setLoaded] = useState(new Set<string>());
  const [failed, setFailed] = useState(false);
  const ready = !failed && loaded.size === plan.tiles.length;

  useEffect(() => {
    if (ready || failed) return;
    const timeout = window.setTimeout(() => setFailed(true), LOAD_TIMEOUT_MS);
    return () => window.clearTimeout(timeout);
  }, [failed, ready]);

  useLayoutEffect(() => {
    if (!ready || !onAttribution) return;
    onAttribution({ text: plan.attribution, href: plan.attributionHref });
    return () => onAttribution(null);
  }, [onAttribution, plan.attribution, plan.attributionHref, ready]);

  if (failed) return null;
  return (
    <g
      aria-hidden="true"
      pointerEvents="none"
      transform={`matrix(${plan.matrix.join(" ")})`}
      opacity={ready ? 0.78 : 0}
      style={{ filter: "grayscale(65%) brightness(45%)" }}
    >
      {plan.tiles.map(({ href, row, column }) => {
        const id = `${row}/${column}`;
        return (
          <image
            key={id}
            href={href}
            x={column - plan.origin[0]}
            y={row - plan.origin[1]}
            width={1}
            height={1}
            preserveAspectRatio="none"
            onLoad={() => setLoaded((prev) => prev.has(id) ? prev : new Set(prev).add(id))}
            onError={() => setFailed(true)}
          />
        );
      })}
    </g>
  );
}
