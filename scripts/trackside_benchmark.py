"""Exercise the private API with authentic sessions and report observed timings."""
import argparse
import json
import logging
import os
from time import perf_counter, sleep

from fastapi.testclient import TestClient

from apex.trackside.api import create_app
from apex.trackside.service import ROOT
from apex.trackside.storage import digest


def terminal(response, client, start):
    phases = {}
    if response.status_code == 202:
        ident = response.json()["data"]["job_id"]
        previous = None
        while True:
            status = client.get(f"{ROOT}/jobs/{ident}").json()["data"]
            if status["stage"] != previous:
                phases[status["stage"]] = round(perf_counter() - start, 3)
                print(json.dumps({"job_stage": status["stage"], "session": status["session_id"],
                                  "state": status["state"], "t_s": phases[status["stage"]]}),
                      flush=True)
                previous = status["stage"]
            if status["state"] == "succeeded":
                return client.get(status["result_url"]), phases
            if status["state"] in ("failed", "cancelled"):
                raise RuntimeError(status)
            sleep(0.12)
    return response, phases


def checked(response):
    if response.status_code != 200:
        raise RuntimeError(f"HTTP {response.status_code}: {response.text[:700]}")
    return response.json()["data"]


def case(client, sid, selection):
    path = f"{ROOT}/sessions/{sid}/comparison"
    started = perf_counter()
    submitted = client.post(path, json=selection)
    response, phases = terminal(submitted, client, started)
    result = checked(response)
    computed = round(perf_counter() - started, 3)
    started = perf_counter()
    again = client.post(path, json=selection)
    assert checked(again)["comparison_id"] == result["comparison_id"]
    assert digest(again.json()) == digest(response.json())
    warm = round(perf_counter() - started, 5)
    parts = {}
    for axis in ["elapsed", "distance"]:
        if result["availability"][axis] == "ready":
            start_transfer = perf_counter()
            res = client.get(f"{ROOT}/comparisons/{result['comparison_id']}/series", params={
                "axis": axis}, headers={"accept-encoding": "gzip"})
            data = checked(res)
            assert data["comparison_id"] == result["comparison_id"]
            parts[axis] = {"time_s": round(perf_counter() - start_transfer, 4),
                           "json_bytes": len(res.content),
                           "wire_bytes": int(res.headers.get("content-length", 0))}
    zone_count = None
    if result["reference_id"]:
        ref = checked(client.get(f"{ROOT}/references/{result['reference_id']}"))
        zone_count = len(ref["zones"])
        assert ref["line"][0]["station_m"] == 0
        assert ref["line"][-1]["station_m"] == ref["length_m"]
        if result["availability"]["observations"] == "ready" and zone_count:
            zone = checked(client.get(
                f"{ROOT}/comparisons/{result['comparison_id']}/zones/{ref['zones'][0]['zone_id']}"))
            withheld = [r for r in zone["observations"] if r["quantity"] == "corner_time"]
            assert withheld and all(r["value"] is None for r in withheld)
    out = {"session_id": sid, "selection": selection["mode"], "status": result["status"],
           "initial_http": submitted.status_code, "total_s": computed, "warm_s": warm,
           "stage_first_seen_s": phases, "availability": result["availability"], "parts": parts,
           "zone_count": zone_count, "reasons": sorted({r["code"] for r in result["reasons"]})}
    print(json.dumps(out), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("sessions", nargs="+")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--free", action="store_true")
    args = parser.parse_args()
    key = os.environ["TRACKSIDE_ACCESS_KEY"]
    app = create_app()
    with TestClient(app, headers={"x-trackside-key": key}) as client:
        start = perf_counter()
        catalogue = checked(client.get(f"{ROOT}/catalog"))
        print(json.dumps({"catalogue_s": round(perf_counter() - start, 4),
                          "sessions": len(catalogue["sessions"]),
                          "uncovered_seasons": catalogue["uncovered_seasons"]}), flush=True)
        if args.refresh:
            start = perf_counter()
            catalogue, phases = terminal(client.post(f"{ROOT}/catalog/refresh"), client, start)
            catalogue = checked(catalogue)
            print(json.dumps({"refresh_s": round(perf_counter() - start, 3),
                              "sessions": len(catalogue["sessions"]), "phases": phases}), flush=True)
        for sid in args.sessions:
            original = case(client, sid, {"mode": "official", "battle": "A"})
            if not args.free or sid != args.sessions[0]:
                continue
            details = checked(client.get(f"{ROOT}/sessions/{sid}"))
            original_ids = {lap["lap_id"] for lap in original["roles"].values() if lap}
            chosen = {}
            for lap in details["laps"]:
                if lap["selectable"] and lap["telemetry"] == "available" and (
                        lap["lap_id"] not in original_ids):
                    chosen.setdefault(lap["driver_id"], lap["lap_id"])
            a, b = list(chosen.values())[:2]
            first = case(client, sid, {"mode": "free", "lap_a": a, "lap_b": b})
            second = case(client, sid, {"mode": "free", "lap_a": b, "lap_b": a})
            assert first["comparison_id"] != second["comparison_id"]
            assert first["timing_delta"]["lap_ms"] == -second["timing_delta"]["lap_ms"]


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    logging.getLogger("apex.trackside").setLevel(logging.INFO)
    main()
