"""M09.5 prospective panel: acquisition, analysis and hypothesis evaluation.

The panel, its order and its fallbacks are fixed in docs/research/m09/dataset-ledger.md and
frozen (panel.sha256) before the first panel session is requested. This script implements
exactly that record (a test checks the two agree).

    python scripts/m09_panel.py --stage acquire      # in ledger order, with the fallbacks
    python scripts/m09_panel.py --stage analyse      # run_corner_analysis on each session
    python scripts/m09_panel.py --stage hypotheses   # H1-H3 (protocol A + M09-A1) and claims

Acquisition goes only through the M07 adapter (validation firewall first, FastF1's own
authentication). Scratch data: outputs/generated/m09/panel/ (git-ignored). Tracked results:
docs/research/m09/results/.
"""

from __future__ import annotations

import argparse
import json
import pickle
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "outputs" / "generated" / "m09" / "panel"
RES = ROOT / "docs" / "research" / "m09" / "results"
WET_SHARE = 0.5                 # M06 rule: more than half of timed laps on INTER / WET
WET = ("INTERMEDIATE", "WET")

# slot, (year, event, expected location), fallback or None -- as in the frozen ledger
PANEL = (
    ("P1", (2020, "Tuscan Grand Prix", "Mugello"), None),
    ("P2", (2024, "Bahrain Grand Prix", "Sakhir"), (2023, "Bahrain Grand Prix", "Sakhir")),
    ("P3", (2026, "Spanish Grand Prix", "Madrid"), None),
    ("P4", (2024, "Singapore Grand Prix", "Marina Bay"),
     (2023, "Singapore Grand Prix", "Marina Bay")),
    ("P5", (2021, "Saudi Arabian Grand Prix", "Jeddah"),
     (2022, "Saudi Arabian Grand Prix", "Jeddah")),
    ("P6", (2019, "Mexican Grand Prix", "Mexico City"),
     (2021, "Mexico City Grand Prix", "Mexico City")),
)


def now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def commit() -> str:
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                          text=True).stdout.strip()


def state_path() -> Path:
    return GEN / "state.json"


def load_state() -> dict:
    p = state_path()
    return json.loads(p.read_text()) if p.exists() else {"slots": {}}


def save_state(s: dict) -> None:
    GEN.mkdir(parents=True, exist_ok=True)
    state_path().write_text(json.dumps(s, indent=2, default=str))


def ps_path(sid: str) -> Path:
    return GEN / sid / "prepared.pkl"


# ------------------------------------------------------------------ acquisition
def attempt(year: int, event: str, location: str) -> dict:
    """Prepare one session online through the M07 adapter. Never raises."""
    from apex.corner_analysis.session import prepare_session, session_id
    sid = session_id(year, event)
    rec = dict(year=year, event=event, expected_location=location, session=sid,
               attempted_utc=now())
    if ps_path(sid).exists():
        return rec | dict(outcome="acquired", detail="prepared session already stored")
    t0 = time.time()
    try:
        ps = prepare_session(year, event, offline=False, output_dir=GEN / "m07",
                             log=lambda *_: None)
    except Exception as e:  # noqa: BLE001 - every failure is recorded
        return rec | dict(outcome="failed", detail=f"{type(e).__name__}: {e}"[:400])
    info = ps.result.session
    loc = str(info.get("location", ""))
    a = ps.discovery.audit
    timed = a[a.lap_time_ms.notna()]
    wet = float(timed.compound.astype(str).str.upper().isin(WET).mean()) if len(timed) else 0.0
    rec |= dict(location=loc, role="development", laps=int(len(a)), timed_laps=int(len(timed)),
                drivers=int(a.driver.nunique()), wet_share=round(wet, 3),
                battles={b.battle: b.status for b in ps.result.battles},
                prepare_s=round(time.time() - t0, 1))
    if location.lower() not in loc.lower():
        return rec | dict(outcome="identity_mismatch", detail=f"location {loc!r}")
    if wet > WET_SHARE:
        return rec | dict(outcome="wet", detail=f"{wet:.0%} of timed laps on INTER/WET")
    ps.result.context["session"] = None          # FastF1 object not needed downstream
    ps.result.context["log"] = None
    ps_path(sid).parent.mkdir(parents=True, exist_ok=True)
    ps_path(sid).write_bytes(pickle.dumps(ps))
    return rec | dict(outcome="acquired", detail="")


def stage_acquire() -> None:
    st = load_state()
    for slot, primary, fallback in PANEL:
        if st["slots"].get(slot, {}).get("final") in ("acquired", "failed"):
            continue
        tries = [primary] + ([fallback] if fallback else [])
        log = st["slots"].get(slot, {}).get("attempts", [])
        final = "failed"
        for cand in tries:
            r = attempt(*cand)
            log.append(r)
            print(slot, r["session"], r["outcome"], r.get("detail", ""), flush=True)
            if r["outcome"] == "acquired":
                final = "acquired"
                break
            if r["outcome"] == "failed" and "Auth" in r.get("detail", ""):
                st["slots"][slot] = dict(attempts=log, final="paused")
                save_state(st)
                raise SystemExit("authentication problem: paused (owner must renew)")
        st["slots"][slot] = dict(attempts=log, final=final,
                                 session=log[-1]["session"] if final == "acquired" else None)
        save_state(st)
    rows = [dict(slot=s, **{k: v for k, v in a.items() if k != "battles"},
                 battles=json.dumps(a.get("battles", {})))
            for s, d in st["slots"].items() for a in d["attempts"]]
    RES.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(RES / "acquisition.csv", index=False)


# ------------------------------------------------------------------ analysis
EXPORT = ("phase_laps", "phase_pair", "downstream_laps", "downstream_pair", "cohort_verdicts",
          "cohort_exclusions", "cohort_variability", "downstream_cohort_verdicts",
          "downstream_cohort_profiles", "downstream_cohort_coverage")


def stage_analyse() -> None:
    from apex.corner_analysis.hypotheses import h1_items, h3_items
    from apex.corner_analysis.pipeline import run_corner_analysis, write_outputs
    st = load_state()
    for slot, _, _ in PANEL:
        sid = st["slots"].get(slot, {}).get("session")
        if not sid:
            continue
        t0 = time.time()
        ps = pickle.loads(ps_path(sid).read_bytes())
        res = run_corner_analysis(ps.year, ps.event, prepared=ps, log=lambda *_: None)
        out = write_outputs(res, GEN / sid / "tables")
        dst = RES / "sessions" / sid
        dst.mkdir(parents=True, exist_ok=True)
        h1, h3, recs = [], [], []
        for b, r in res.battles.items():
            for name in EXPORT:
                f = out / b / f"{name}.csv"
                if f.exists():
                    (dst / b).mkdir(exist_ok=True)
                    (dst / b / f"{name}.csv").write_bytes(f.read_bytes())
            if len(r.laps):
                recs.append(r.laps.assign(battle=b, source="deciding"))
            if r.cohort is not None and len(r.cohort.lap_records):
                recs.append(r.cohort.lap_records.assign(battle=b, source="cohort"))
                h1.append(h1_items(sid, b, r.pair, r.laps, r.cohort, r.keys))
            dv = r.downstream_cohort.get("verdicts")
            if dv is not None and len(dv):
                h3.append(h3_items(sid, b, dv))
        summary = json.loads((out / "summary.json").read_text())
        summary |= dict(slot=slot, protocol="M09 protocol v1.0 + M09-A1", code_commit=commit(),
                        analysed_utc=now(), runtime_s=round(time.time() - t0, 1))
        (dst / "summary.json").write_text(json.dumps(summary, indent=2, default=str))
        allrec = pd.concat(recs, ignore_index=True) if recs else pd.DataFrame()
        allrec.to_csv(GEN / sid / "records.csv", index=False)
        for name, parts in (("h1_items", h1), ("h3_items", h3)):
            (pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()).to_csv(
                GEN / sid / f"{name}.csv", index=False)
        ps_path(sid).write_bytes(pickle.dumps(ps))     # keep the registrations for figures
        print(slot, sid, f"{time.time() - t0:.0f} s",
              {b: r.status for b, r in res.battles.items()}, flush=True)


# ------------------------------------------------------------------ hypotheses, evidence
def evidence_summary(rec: pd.DataFrame) -> pd.DataFrame:
    r = rec[rec.observation.isin(["measured", "unsupported", "derived", "absent"])].copy()
    r["use"] = r.use.fillna("").replace("", "derived (no evidence use)")
    r["eligibility"] = r.eligibility.fillna("").replace("", "not applicable")
    g = r.groupby(["session", "source", "use"])
    out = g.eligibility.value_counts().unstack(fill_value=0).reset_index()
    out["not_assessed"] = g.measurement_status.apply(lambda s: int((s == "not_assessed").sum())
                                                     ).to_numpy()
    out["unsupported_observation"] = g.observation.apply(
        lambda s: int((s == "unsupported").sum())).to_numpy()
    top = g.material.agg(lambda s: s.dropna().value_counts().index[0]
                         if s.dropna().size else "")
    out["principal_restriction"] = top.to_numpy()
    return out


def stage_hypotheses() -> None:
    from apex.corner_analysis.hypotheses import evaluate, h2_items
    st = load_state()
    sids = [d["session"] for d in st["slots"].values() if d.get("session")]
    rec = pd.concat([pd.read_csv(GEN / s / "records.csv") for s in sids], ignore_index=True)
    rec["session"] = rec["session"].fillna("")

    def cat(name):
        parts = [pd.read_csv(GEN / s / f"{name}.csv") for s in sids
                 if (GEN / s / f"{name}.csv").stat().st_size > 2]
        return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(
            columns=["session", "battle", "cls", "outcome"])

    items = {"H1": cat("h1_items"), "H2": h2_items(rec), "H3": cat("h3_items")}
    out = {k: evaluate(k, v).to_dict() for k, v in items.items()}
    RES.mkdir(parents=True, exist_ok=True)
    for k, v in items.items():
        v.to_csv(RES / f"{k.lower()}_items.csv", index=False)
    meta = dict(protocol="M09 protocol v1.0 + M09-A1", sessions=sids, code_commit=commit(),
                evaluated_utc=now(), results=out)
    (RES / "hypotheses.json").write_text(json.dumps(meta, indent=2, default=str))
    evidence_summary(rec).to_csv(RES / "evidence_summary.csv", index=False)
    for k, v in out.items():
        print(k, v["verdict"], v["estimate"], v["low"], v["high"], v["reason"])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="M09.5 panel")
    ap.add_argument("--stage", choices=("acquire", "analyse", "hypotheses"), required=True)
    a = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT / "src"))
    {"acquire": stage_acquire, "analyse": stage_analyse, "hypotheses": stage_hypotheses}[
        a.stage]()
    return 0


if __name__ == "__main__":
    sys.exit(main())
