"""Export the version-one JSON schemas and deterministic synthetic HTTP fixtures."""
import json
from pathlib import Path

from apex.trackside import models as m

ROOT = Path(__file__).resolve().parents[1] / "contracts" / "trackside" / "v1"
REVISION = "synthetic-v1"
SESSION = "2026_Synthetic_Grand_Prix"
REFERENCE = "synthetic-reference-v1"
RELAXED = "synthetic-reference-relaxed-v1"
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
    weather_samples = [
        m.LapWeather(air_temp_c=21.4, track_temp_c=34.8, humidity_pct=58.0, pressure_mbar=1012.6,
                     wind_speed_ms=2.4, wind_direction_deg=145, rainfall=False),
        m.LapWeather(air_temp_c=21.1, track_temp_c=34.2, humidity_pct=59.5, pressure_mbar=None,
                     wind_speed_ms=2.9, wind_direction_deg=152, rainfall=False),
    ]
    laps = [m.Lap(
        lap_id=f"{driver.driver_id}:8", driver_id=driver.driver_id, lap_number=8, segment="Q3",
        selectable=True, telemetry="available", analysis_eligibility="candidate",
        timing=m.Timing(
            lap=m.TimingValue(value_ms=lap, source="provider_reported", source_ref=REVISION),
            sectors=tuple(m.TimingValue(value_ms=s, source="provider_reported", source_ref=REVISION)
                          for s in (3_000, 3_000, lap - 6_000))),
        context=m.LapContext(weather=weather))
        for driver, lap, weather in zip(drivers, [9_600, 11_200], weather_samples, strict=True)]
    def extra(driver, number, *, kind="timed", validity="valid", selectable=True,
              telemetry="available", notes=(), time=None, segment="Q3"):
        value = m.TimingValue(value_ms=time, source="provider_reported",
                              source_ref=REVISION) if time else m.TimingValue()
        return m.Lap(
            lap_id=f"{driver.driver_id}:{number}", driver_id=driver.driver_id,
            lap_number=number, segment=segment, kind=kind, validity=validity,
            selectable=selectable, telemetry=telemetry,
            analysis_eligibility="candidate" if kind == "timed" and validity == "valid"
            else "restricted", reasons=[m.Reason(code=code, message=text) for code, text in notes],
            timing=m.Timing(lap=value, sectors=(m.TimingValue(),) * 3))

    # A deleted lap, an out lap, an unverified lap and a lap with neither time nor samples.
    deleted = extra(drivers[0], 6, validity="deleted", time=9_900,
                    notes=[("lap_deleted", "Deleted lap")])
    out_lap = extra(drivers[0], 7, kind="out_lap", notes=[("out_lap", "Out lap")])
    unverified = extra(drivers[1], 6, validity="unverified", time=11_500,
                       notes=[("lap_validity_unverified", "Lap validity unverified")])
    no_time = extra(drivers[1], 1, kind="no_time", selectable=False, telemetry="unavailable",
                    segment="Q1", notes=[("no_lap_time", "No recorded lap time"),
                                         ("no_lap_data", "No lap time or car samples recorded")])
    more = [deleted, out_lap, unverified, no_time]
    classification = m.Classification(verification="provider_reported", ranks={"A": 1, "B": 2},
                                      source_ref=REVISION)
    battle = m.Battle(battle_id=f"{SESSION}:A", code="A", title="Pole", segment="Q3",
                      status="complete", lap_ids={"A": laps[0].lap_id, "B": laps[1].lap_id},
                      classification=classification)
    # An ambiguous battle: one deciding lap cannot be told apart from another.
    rejected = m.Battle(
        battle_id=f"{SESSION}:B", code="B", title="Q3 advancement", segment="Q2",
        status="rejected", lap_ids={"A": laps[0].lap_id, "B": None},
        classification=m.Classification(verification="provider_reported",
                                        ranks={"A": 10, "B": 11}),
        reasons=[m.Reason(code="lap_not_identified",
                          message="Several provider laps match TSB's official Q2 time.")])
    # A battle built from the provider classification when research discovery could not run.
    fallback = m.Battle(
        battle_id=f"{SESSION}:C", code="C", title="Q2 advancement", segment="Q1",
        derivation="provider_fallback", status="limited",
        lap_ids={"A": laps[0].lap_id, "B": laps[1].lap_id},
        classification=m.Classification(verification="provider_reported",
                                        ranks={"A": 15, "B": 16}, source_ref=REVISION),
        reasons=[m.Reason(code="provider_classification",
                          message="Built from provider classification and segment times.")])
    details = m.SessionDetails(session=summary, drivers=drivers, laps=laps + more,
                               battles=[battle, rejected, fallback], provenance=PROVENANCE)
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
                        durations={"A": m.Duration(value_ms=9_600, basis="lap_time"),
                                   "B": m.Duration(value_ms=11_200, basis="lap_time")},
                        alignment={"A": "research", "B": "research"},
                        availability=all_ready, provenance=PROVENANCE)
    free = comp.model_copy(update={"mode": "free", "battle_id": None, "classification": None,
                                  "comparison_id": "synthetic-free-v1"})
    # The provider-fallback battle on a relaxed reference: one role aligned by the research
    # path and one approximately.
    fallback_comp = comp.model_copy(update={
        "comparison_id": "synthetic-fallback-v1", "battle_id": fallback.battle_id,
        "classification": fallback.classification, "reference_id": RELAXED,
        "reasons": [GAP, *fallback.reasons,
                    m.Reason(code="alignment_approximate_B",
                             message="Distance for role B is approximate.")],
        "alignment": {"A": "research", "B": "approximate"}})
    # One lap has no distance axis at all, the other is scaled from speed.
    elapsed_only = comp.model_copy(update={
        "comparison_id": "synthetic-elapsed-v1", "mode": "free", "battle_id": None,
        "classification": None, "roles": {"A": laps[0], "B": unverified},
        "alignment": {"A": "speed_scaled", "B": "unavailable"},
        "reasons": [m.Reason(code="alignment_speed_scaled_A",
                             message="Distance for role A is estimated from speed only."),
                    m.Reason(code="alignment_unavailable_B",
                             message="Distance alignment is unavailable for role B.")]})
    # An out lap replays for the span its car samples cover instead of a lap time.
    coverage = m.Comparison(
        comparison_id="synthetic-coverage-v1", session_id=SESSION, mode="free", status="limited",
        reasons=[m.Reason(code="out_lap", message="Role A: Out lap")],
        roles={"A": out_lap, "B": laps[1]},
        timing_delta=m.TimingDelta(lap_ms=None, sector_ms=(None, None, None)),
        durations={"A": m.Duration(value_ms=9_000, basis="telemetry_coverage"),
                   "B": m.Duration(value_ms=11_200, basis="lap_time")},
        elapsed_end_ms=11_200, provenance=PROVENANCE,
        availability={**{key: "unavailable" for key in all_ready}, "timing": "ready"})
    swapped = free.model_copy(update={"comparison_id": "synthetic-swapped-v1",
                                     "roles": {"A": laps[1], "B": laps[0]},
                                     "durations": {"A": comp.durations["B"],
                                                   "B": comp.durations["A"]},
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
    relaxed = reference.model_copy(update={"reference_id": RELAXED, "tier": "relaxed"})
    obs = m.Observations(
        comparison_id=DRAFT, reference_id=REFERENCE, zone_id=1, downstream=[],
        observations=[
            m.Measurement(quantity="min_speed_kmh", label="Minimum sampled speed", phase="minimum",
                          scope="A", unit="km/h", value=130, evidence_level="measured",
                          provenance=PROVENANCE),
            m.Measurement(quantity="brake_on", label="Braking onset", phase="braking", scope="pair",
                          unit="m", evidence_level="unavailable", missing=[GAP.code],
                          provenance=PROVENANCE),
            # An approximate value is shown with its level and a short note.
            m.Measurement(quantity="min_speed_kmh", label="Minimum sampled speed", phase="minimum",
                          scope="B", unit="km/h", value=126, resolution=2.0,
                          evidence_level="exploratory", limitations=["Approximate."],
                          provenance=PROVENANCE),
            # A direction that differs between alignment methods keeps its range, not a value.
            m.Measurement(quantity="min_speed_kmh", label="Minimum sampled speed", phase="minimum",
                          scope="pair", unit="km/h", range_low=-2, range_high=8,
                          range_kind="envelope", resolution=2.0, evidence_level="exploratory",
                          limitations=["Direction differs between alignment methods."],
                          provenance=PROVENANCE),
            # Zone time is an estimate from aligned positions, never a measured split.
            *[m.Measurement(quantity="corner_time", label="Zone time (approximate)",
                            phase="corner", scope=scope, unit="ms", value=value, resolution=10.0,
                            evidence_level="exploratory", provenance=PROVENANCE,
                            limitations=["Estimated from aligned positions at the zone "
                                         "boundaries; not an official timing split."])
              for scope, value in (("A", 4_000), ("B", 4_600), ("pair", -600))],
        ])

    def swap_observation(record):
        samples = m.Samples(n_a=record.samples.n_b, n_b=record.samples.n_a,
                            spatial_step_m=record.samples.spatial_step_m)
        if record.scope in ("A", "B"):
            return record.model_copy(update={"scope": "B" if record.scope == "A" else "A",
                                             "samples": samples})

        def reverse(value):
            return -value if value is not None else None

        return record.model_copy(update={
            "samples": samples, "value": reverse(record.value),
            "range_low": reverse(record.range_high), "range_high": reverse(record.range_low),
            "per_method": {method: reverse(value) for method, value in record.per_method.items()},
        })

    def traces(axis, ready_comparison, role_order):
        roles = {}
        for role, i in zip(("A", "B"), role_order, strict=True):
            position = ready_comparison.alignment[role] != "unavailable"
            if axis == "distance" and not position:
                roles[role] = None
                continue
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
                broken_keys = (["position"] if position else []) + list(values)[:-1]
                points.append(m.Point(station_m=s if position else None,
                                      elapsed_ms=t if axis == "elapsed" else None,
                                      values=values, break_before=broken_keys if broken else []))
                coverage[-1].append(t if axis == "elapsed" else s)
            intervals = [(group[0], group[-1]) for group in coverage]
            roles[role] = m.LapSeries(lap_id=ready_comparison.roles[role].lap_id,
                                     coverage={key: [] if key == "drs_code" else intervals
                                               for key in values} | {
                                                   "position": intervals if position else []},
                                     points=points)
        return m.Series(comparison_id=ready_comparison.comparison_id,
                        reference_id=ready_comparison.reference_id,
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
                    "durations": {"A": None, "B": None},
                    "alignment": {"A": "unavailable", "B": "unavailable"},
                    "classification": rejected.classification,
                    "availability": {key: "unavailable" for key in all_ready}}),
        f"/sessions/{SESSION}/comparison?mode=official&battle=C": fallback_comp,
        f"/sessions/{SESSION}/comparison?mode=free&lap_a={out_lap.lap_id}&lap_b={laps[1].lap_id}":
            coverage,
        f"/sessions/{SESSION}/comparison?mode=free&lap_a={laps[0].lap_id}&lap_b={laps[1].lap_id}": free,
        f"/sessions/{SESSION}/comparison?mode=free&lap_a={laps[1].lap_id}&lap_b={laps[0].lap_id}": swapped,
        f"/sessions/{SESSION}/comparison?mode=free&lap_a={laps[0].lap_id}&lap_b={unverified.lap_id}":
            elapsed_only,
        f"/references/{REFERENCE}": reference,
        f"/references/{RELAXED}": relaxed,
        f"/jobs/{DRAFT}": m.Job(job_id=DRAFT, kind="comparison", session_id=SESSION,
                               comparison_id=DRAFT, state="running", stage="calibrating",
                               message="Preparing the circuit reference.",
                               availability={"timing": "ready", "reference": "pending"},
                               retry_after_ms=750),
    }
    for candidate, order in [(comp, (0, 1)), (free, (0, 1)), (swapped, (1, 0)),
                             (fallback_comp, (0, 1)), (elapsed_only, (0, 1))]:
        path = f"/comparisons/{candidate.comparison_id}"
        zone_records = obs.observations
        if order == (1, 0):
            candidate.channels = [c.model_copy(update={"availability_by_role": {
                "A": c.availability_by_role["B"], "B": c.availability_by_role["A"]}})
                for c in candidate.channels]
            zone_records = [swap_observation(record) for record in zone_records]
        elif candidate is elapsed_only:
            zone_records = [record for record in zone_records if record.scope == "A"]
        elif candidate is fallback_comp:
            zone_records = [
                record.model_copy(update={
                    "value": None, "evidence_level": "unavailable", "missing": ["mixed_alignment"],
                    "limitations": ["Zone times use different alignment methods."],
                }) if record.quantity == "corner_time" and record.scope == "pair" else record
                for record in zone_records
            ]
        endpoints[f"{path}/zones/1"] = obs.model_copy(
            update={"comparison_id": candidate.comparison_id, "reference_id": candidate.reference_id,
                    "observations": zone_records})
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
