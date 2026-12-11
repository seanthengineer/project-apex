"""Private diagnostic: which spatial tiers does Trackside reach on cached qualifying sessions?

Runs OFFLINE. Acquisition is disabled, so a session that is not already cached fails instead of
being downloaded. For each session it processes the first usable Official Battle and one Free
Comparison (the third and fourth quickest valid timed laps of different drivers), then prints
the reference tier, each role's alignment tier, the notes and the component availability.

    python scripts/trackside_tiers.py 2023_British_Grand_Prix 2018_United_States_Grand_Prix \
        --storage outputs/generated/trackside-tiers
"""
import argparse
import json
import logging
from dataclasses import replace
from pathlib import Path
from time import perf_counter

from apex.trackside import models as m
from apex.trackside.config import Config
from apex.trackside.service import Service


def free_pair(details):
    timed = [lap for lap in details.laps if lap.kind == "timed" and lap.validity == "valid"
             and lap.selectable and lap.timing.lap.value_ms]
    timed.sort(key=lambda lap: lap.timing.lap.value_ms)
    chosen, seen = [], set()
    for lap in timed:
        if lap.driver_id not in seen:
            seen.add(lap.driver_id)
            chosen.append(lap)
    if len(chosen) < 4:
        return None
    return m.Selection(mode="free", lap_a=chosen[2].lap_id, lap_b=chosen[3].lap_id)


def selections(details):
    for battle in details.battles:
        if battle.status != "rejected":
            yield f"official {battle.code}", m.Selection(mode="official", battle=battle.code)
            break
    pair = free_pair(details)
    if pair is not None:
        yield "free", pair


def run(service, sid):
    started = perf_counter()
    prepared = service._prepare(sid, lambda *a, **k: None)
    rows = []
    for label, selection in selections(prepared.details):
        comp = prepared.comparison(selection)
        began = perf_counter()
        service._process(prepared, comp, lambda *a, **k: None, "/diagnostic")
        reference = (service.store.read("reference", comp.reference_id, m.Reference)
                     if comp.reference_id else None)
        battle = next((b for b in prepared.details.battles if b.battle_id == comp.battle_id), None)
        zones = []
        if reference is not None and comp.availability["observations"] == "ready":
            zones = [service.store.read("observations", f"{comp.comparison_id}:{z.zone_id}",
                                        m.Observations) for z in reference.zones]
        items = [i for z in zones if z for i in z.observations]
        rows.append({
            "session": sid, "selection": label, "battle": None if battle is None else {
                "code": battle.code, "derivation": battle.derivation, "status": battle.status},
            "roles": {role: lap.lap_id.split(":", 1)[1] if lap else None
                      for role, lap in comp.roles.items()},
            "reference_tier": None if reference is None else reference.tier,
            "alignment": comp.alignment, "availability": comp.availability,
            "reasons": [r.code for r in comp.reasons],
            "zones": len(zones),
            "levels": {level: sum(1 for i in items if i.evidence_level == level)
                       for level in ("measured", "exploratory", "unavailable")},
            "zone_times": sum(1 for i in items if i.quantity == "corner_time"
                              and i.scope == "pair" and i.value is not None),
            "seconds": round(perf_counter() - began, 1)})
    return {"session": sid, "prepare_seconds": round(perf_counter() - started, 1), "runs": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("sessions", nargs="+", help="session ids such as 2023_British_Grand_Prix")
    parser.add_argument("--storage", type=Path, default=Path("outputs/generated/trackside-tiers"))
    parser.add_argument("--input-cache", type=Path, default=Path("data/cache"))
    parser.add_argument("--acquisition-cache", type=Path,
                        default=Path("outputs/tmp/trackside/fastf1/cache"))
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    base = Config.from_env()
    config = replace(base, storage=args.storage.resolve(), input_cache=args.input_cache.resolve(),
                     acquisition_cache=args.acquisition_cache.resolve(), allow_acquisition=False)
    service = Service(config)
    results = []
    for sid in args.sessions:
        try:
            results.append(run(service, sid))
        except Exception as error:  # noqa: BLE001 - report per session and carry on
            results.append({"session": sid, "error": f"{type(error).__name__}: {error}"})
        print(json.dumps(results[-1], indent=1, default=str), flush=True)
    args.storage.mkdir(parents=True, exist_ok=True)
    (args.storage / "summary.json").write_text(json.dumps(results, indent=1, default=str),
                                               encoding="utf8")


if __name__ == "__main__":
    main()
