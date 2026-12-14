import { useTrackside } from "@/lib/trackside/store";
import { takeaway } from "@/lib/trackside/takeaway";
import { PaneState } from "./PaneState";
import type { PairView } from "./pair";
import { useTracksideStore } from "./TracksideContext";
import styles from "./Observations.module.css";

export function KeyTakeaway({ pair, detailOpen, onDetail }: { pair: PairView; detailOpen: boolean; onDetail: () => void }) {
  const store = useTracksideStore();
  const pane = useTrackside(store, (s) => s.comparison);
  const zone = useTrackside(store, (s) => s.zone);
  const label = useTrackside(store, (s) => s.reference.data?.zones.find((z) => z.zone_id === s.zoneId)?.label ?? null);
  const data = pane.data;
  const summary = data && takeaway(data, {
    A: { code: pair.A?.identity.code ?? "Role A", name: pair.A?.identity.name ?? "Role A" },
    B: { code: pair.B?.identity.code ?? "Role B", name: pair.B?.identity.name ?? "Role B" },
  }, zone.data, label);

  return (
    <PaneState pane={pane} title="Key takeaway" idleText="Choose laps to compare their recorded times." onRetry={() => void store.retry("comparison")}>
      {summary && (
        <div className={styles.takeaway}>
          <p className={styles.headline} data-testid="takeaway-headline">{summary.headline}.</p>
          {summary.body.slice(0, 2).map((text) => <p key={text}>{text.replace(/ \(Measured\)\.$/, ".")}</p>)}
          {summary.body.length === 0 && (
            <p>{zone.status === "loading" ? "Loading corner observations." : label ? "No clear differences to highlight here." : "Select a corner to compare the two laps."}</p>
          )}
          <button className={styles.action} type="button" aria-expanded={detailOpen} aria-controls={detailOpen ? "trackside-investigation" : undefined} onClick={onDetail}>
            Find Out More <span aria-hidden="true">→</span>
          </button>
        </div>
      )}
    </PaneState>
  );
}
