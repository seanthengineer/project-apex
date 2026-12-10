"""Export the version-one JSON schemas and deterministic synthetic HTTP fixtures."""
import json
from pathlib import Path

from apex.trackside import models as m

ROOT = Path(__file__).resolve().parents[1] / "contracts" / "trackside" / "v1"
REVISION = "synthetic-v1"
SESSION = "2026_Synthetic_Grand_Prix"
REFERENCE = "synthetic-reference-v1"
DRAFT = "synthetic-comparison-v1"
PROVENANCE = m.Provenance(data_kind="synthetic", source="Synthetic development data",
                          method_version="fixture-v1", input_fingerprint=REVISION,
                          evidence_scope="synthetic")
GAP = m.Reason(code="telemetry_gaps", message="Synthetic sample gap.")


def write(name, data):
    path = ROOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def fixture():
    summary = m.SessionSummary(session_id=SESSION, season=2026, event="Synthetic Grand Prix",
                               round=1, circuit_id="synthetic", circuit_label="Synthetic Circuit",
                               availability="ready", modes=["official", "free"])
    drivers = [m.Driver(driver_id=f"{SESSION}:{n}", car_number=str(n), code=code,
                        name=name, team=team)
               for n, code, name, team in [(91, "TSA", "Test Driver A", "Fixture Team A"),
                                            (92, "TSB", "Test Driver B", "Fixture Team B")]]
    laps = [m.Lap(
        lap_id=f"{driver.driver_id}:8", driver_id=driver.driver_id, lap_number=8, segment="Q3",
        selectable=True, telemetry="available", analysis_eligibility="candidate",
        timing=m.Timing(
            lap=m.TimingValue(value_ms=lap, source="provider_reported", source_ref=REVISION),
            sectors=tuple(m.TimingValue(value_ms=s, source="provider_reported", source_ref=REVISION)
                          for s in (3_000, 3_000, lap - 6_000))))
        for driver, lap in zip(drivers, [9_600, 11_200], strict=True)]
    classification = m.Classification(verification="provider_reported", ranks={"A": 1, "B": 2},
                                      source_ref=REVISION)
    battle = m.Battle(battle_id=f"{SESSION}:A", code="A", title="Pole", segment="Q3",
                      status="complete", lap_ids={"A": laps[0].lap_id, "B": laps[1].lap_id},
                      classification=classification)
    rejected = m.Battle(battle_id=f"{SESSION}:B", code="B", title="Q3 advancement", segment="Q2",
                        status="rejected", lap_ids={"A": None, "B": None},
                        classification=m.Classification(verification="unavailable",
                                                        ranks={"A": None, "B": None}),
                        reasons=[m.Reason(code="battle_not_comparable",
                                          message="Synthetic unusable qualifying battle.")])
    details = m.SessionDetails(session=summary, drivers=drivers, laps=laps,
                               battles=[battle, rejected], provenance=PROVENANCE)
    channels = [m.ChannelInfo(key=key, label=label, unit=unit, kind=kind, source_ref=REVISION,
                              availability_by_role={"A": a, "B": b})
                for key, label, unit, kind, a, b in [
                    ("speed_kmh", "Speed", "km/h", "continuous", "available", "partial"),
                    ("throttle_pct", "Throttle", "%", "continuous", "available", "partial"),
                    ("brake", "Brake", "boolean", "discrete", "available", "partial"),
                    ("gear", "Gear", "integer", "discrete", "available", "partial"),
                    ("rpm", "RPM", "rpm", "continuous", "available", "partial"),
                    ("drs_code", "DRS", "code", "discrete", "unavailable", "unavailable"),
                ]]
    all_ready = {key: "ready" for key in ("timing", "reference", "distance", "elapsed",
                                         "observations")}
    comp = m.Comparison(comparison_id=DRAFT, session_id=SESSION, mode="official",
                        battle_id=battle.battle_id, status="limited", reasons=[GAP],
                        reference_id=REFERENCE, roles=dict(zip(("A", "B"), laps, strict=True)),
                        timing_delta=m.TimingDelta(lap_ms=-1600, sector_ms=(0, 0, -1600)),
                        classification=classification, channels=channels, elapsed_end_ms=11_200,
                        availability=all_ready, provenance=PROVENANCE)
    free = comp.model_copy(update={"mode": "free", "battle_id": None, "classification": None,
                                  "comparison_id": "synthetic-free-v1"})
    swapped = free.model_copy(update={"comparison_id": "synthetic-swapped-v1",
                                     "roles": {"A": laps[1], "B": laps[0]},
                                     "timing_delta": m.TimingDelta(lap_ms=1600,
                                                                  sector_ms=(0, 0, 1600))})
    reference = m.Reference(
        reference_id=REFERENCE, session_id=SESSION, circuit_id="synthetic", length_m=400,
        rotation_deg=0, markers=[], provenance=PROVENANCE,
        line=[m.ReferencePoint(station_m=s, x_m=x, y_m=y) for s, x, y in
              [(0, 0, 0), (100, 100, 0), (200, 100, 100), (300, 0, 100), (400, 0, 0)]],
        timing_lines=[m.TimingLine(label="Start/finish", station_m=0, basis="reference_boundary")],
        zones=[m.Zone(zone_id=1, label="Zone 1", corner_labels=[], start_m=0, end_m=400,
                      entry_m=85, min_speed_ref_m=113, exit_m=140)])
    obs = m.Observations(
        comparison_id=DRAFT, reference_id=REFERENCE, zone_id=1, downstream=[],
        observations=[
            m.Measurement(quantity="min_speed_kmh", label="Minimum sampled speed", phase="minimum",
                          scope="A", unit="km/h", value=130, evidence_level="measured",
                          provenance=PROVENANCE),
            m.Measurement(quantity="brake_on", label="Braking onset", phase="braking", scope="pair",
                          unit="m", evidence_level="unavailable", missing=[GAP.code],
                          provenance=PROVENANCE),
        ])

    def traces(axis, ready_comparison, role_order):
        roles = {}
        for role, i in zip(("A", "B"), role_order, strict=True):
            duration = laps[i].timing.lap.value_ms
            stop = duration if i == 0 else 10_000
            points, coverage = [], [[]]
            for t in range(0, stop + 1, 400):
                if i and 2_200 < t < 4_000:
                    continue
                broken = i and t == 4_000
                if broken:
                    coverage.append([])
                s = 400 * t / duration
                v = 200 + round(70 * (1 - abs(2 * t / duration - 1)))
                values = {"speed_kmh": v, "throttle_pct": 65, "brake": t % 3000 < 800,
                          "gear": 5, "rpm": 11_200, "drs_code": None}
                points.append(m.Point(station_m=s, elapsed_ms=t if axis == "elapsed" else None,
                                      values=values, break_before=[
                                          "position", *list(values)[:-1]] if broken else []))
                coverage[-1].append(t if axis == "elapsed" else s)
            intervals = [(group[0], group[-1]) for group in coverage]
            roles[role] = m.LapSeries(lap_id=laps[i].lap_id,
                                     coverage={key: [] if key == "drs_code" else intervals
                                               for key in ("position", *values)}, points=points)
        return m.Series(comparison_id=ready_comparison.comparison_id, reference_id=REFERENCE,
                        axis=axis, channels=ready_comparison.channels, roles=roles,
                        provenance=PROVENANCE)

    def envelope(data):
        return m.Envelope[type(data)](revision=REVISION, data=data).model_dump(mode="json")

    endpoints = {
        "/catalog": m.Catalogue(sessions=[summary], seasons=[2026], provenance=PROVENANCE),
        f"/sessions/{SESSION}": details,
        f"/sessions/{SESSION}/comparison?mode=official&battle=A": comp,
        f"/sessions/{SESSION}/comparison?mode=official&battle=B": comp.model_copy(
            update={"comparison_id": "synthetic-rejected-v1", "status": "rejected",
                    "reasons": rejected.reasons, "battle_id": rejected.battle_id,
                    "reference_id": None, "roles": {"A": None, "B": None},
                    "timing_delta": None, "channels": [], "elapsed_end_ms": None,
                    "classification": rejected.classification,
                    "availability": {key: "unavailable" for key in all_ready}}),
        f"/sessions/{SESSION}/comparison?mode=free&lap_a={laps[0].lap_id}&lap_b={laps[1].lap_id}": free,
        f"/sessions/{SESSION}/comparison?mode=free&lap_a={laps[1].lap_id}&lap_b={laps[0].lap_id}": swapped,
        f"/references/{REFERENCE}": reference,
        f"/jobs/{DRAFT}": m.Job(job_id=DRAFT, kind="comparison", session_id=SESSION,
                               comparison_id=DRAFT, state="running", stage="calibrating",
                               message="Preparing the circuit reference.",
                               availability={"timing": "ready", "reference": "pending"},
                               retry_after_ms=750),
    }
    for candidate, order in [(comp, (0, 1)), (free, (0, 1)), (swapped, (1, 0))]:
        path = f"/comparisons/{candidate.comparison_id}"
        if order == (1, 0):
            candidate.channels = [c.model_copy(update={"availability_by_role": {
                "A": c.availability_by_role["B"], "B": c.availability_by_role["A"]}})
                for c in candidate.channels]
        endpoints[f"{path}/zones/1"] = obs.model_copy(
            update={"comparison_id": candidate.comparison_id})
        for axis in ("elapsed", "distance"):
            endpoints[f"{path}/series?axis={axis}"] = traces(axis, candidate, order)
    return {"label": "Synthetic development data",
            "responses": {path: envelope(value) for path, value in endpoints.items()},
            "error": m.Failure(error=m.ErrorDetail(code="provider_unavailable",
                               message="Synthetic temporary provider failure.",
                               retryable=True)).model_dump(mode="json")}


def main():
    for typ in (m.Catalogue, m.SessionDetails, m.Comparison, m.Reference,
                m.Series, m.Observations, m.Job):
        write(f"{typ.__name__}.schema.json", m.Envelope[typ].model_json_schema())
    for typ in (m.Selection, m.Failure):
        write(f"{typ.__name__}.schema.json", typ.model_json_schema())
    write("fixtures/workstation.json", fixture())


if __name__ == "__main__":
    main()
